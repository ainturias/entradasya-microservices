#!/usr/bin/env python3
"""Despliega EntradasYa en Azure Kubernetes Service (AKS) usando deploy/aks.

Requisitos previos (ver docs/KUBERNETES-AKS.md):
  az aks get-credentials ...   (kubectl apuntando al clúster AKS)
  imágenes publicadas en ACR   (python scripts/k8s-aks.py push --acr <nombre>)

Los secretos se generan al azar a partir de los .env.example, se guardan solo en
.local/aks/ (ignorado por git) y se envían a Kubernetes por stdin como Secrets.
"""

import argparse
import json
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.local' / 'aks'
NAMESPACE = 'entradasya'
TAG = '1.0'
PORTS = {'auth': 8001, 'events': 8002, 'orders': 8003, 'payments': 8004,
         'tickets': 8005, 'notifications': 8006, 'checkin': 8007, 'client': 5173}
DATABASES = ('auth', 'events', 'orders', 'payments', 'tickets', 'checkin')
DEPENDENCIES = {'client': ('auth', 'events', 'orders', 'tickets', 'checkin'),
                'orders': ('events', 'payments', 'tickets', 'notifications'),
                'checkin': ('tickets',)}
SECRET_KEYS = ('JWT_SECRET', 'SERVICE_KEY')


def run(*command, input_data=None, capture=False):
    return subprocess.run(command, input=input_data, text=True, check=True,
                          stdout=subprocess.PIPE if capture else None)


def tool(name):
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f'Falta {name} en PATH.')
    return path


def kubectl(*args, input_data=None, capture=False):
    return run(tool('kubectl'), *args, input_data=input_data, capture=capture)


def folder(component):
    return ROOT / ('client' if component == 'client' else f'server/{component}')


def read_env(path):
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        key, sep, value = line.partition('=')
        if sep:
            result[key.strip()] = value.strip().strip('"').strip("'")
    return result


def generated_secrets():
    """Genera (una sola vez) las claves compartidas y las contraseñas de las bases."""
    STATE.mkdir(parents=True, exist_ok=True)
    path = STATE / 'secrets.json'
    if path.exists():
        return json.loads(path.read_text())
    values = {'JWT_SECRET': secrets.token_urlsafe(48),
              'SERVICE_KEY': secrets.token_urlsafe(32),
              'POSTGRES_PASSWORD': secrets.token_urlsafe(32)}
    for component in DATABASES:
        values[f'DB_PASSWORD_{component.upper()}'] = secrets.token_urlsafe(24)
    path.write_text(json.dumps(values, indent=2))
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return values


def build_configs(web_url):
    values = generated_secrets()
    configs = {}
    for component in PORTS:
        env = read_env(folder(component) / '.env.example')
        if component == 'client':
            env.update(DEV_HOST='0.0.0.0', DEV_PORT=str(PORTS['client']), VITE_API_BASE_URL='')
        else:
            env.update(HOST='0.0.0.0', PORT=str(PORTS[component]))
        for dependency in DEPENDENCIES.get(component, ()):
            env[f'{dependency.upper()}_URL'] = f'http://{dependency}:{PORTS[dependency]}'
        for key in SECRET_KEYS:
            if key in env:
                env[key] = values[key]
        if component in DATABASES:
            password = values[f'DB_PASSWORD_{component.upper()}']
            env['DATABASE_URL'] = (f'postgresql://entradasya_{component}:{password}'
                                   f'@postgres:5432/{component}_db')
        if component == 'notifications':
            env.update(SMTP_HOST='mailpit', SMTP_PORT='1025', SMTP_SECURE='false',
                       SMTP_USER='', SMTP_PASS='')
        if component == 'tickets':
            env['TICKETS_DIR'] = '/data/tickets'
        if 'WEB_URL' in env:
            env['WEB_URL'] = web_url
        configs[component] = env
    postgres = {'POSTGRES_USER': 'postgres', 'POSTGRES_DB': 'postgres',
                'POSTGRES_PASSWORD': values['POSTGRES_PASSWORD']}
    postgres.update({k: v for k, v in values.items() if k.startswith('DB_PASSWORD_')})
    return configs, postgres


def apply_secret(name, data):
    # stringData por stdin: las contraseñas no quedan en argv, en el repo ni en logs.
    resource = {'apiVersion': 'v1', 'kind': 'Secret',
                'metadata': {'name': name, 'namespace': NAMESPACE},
                'type': 'Opaque', 'stringData': data}
    kubectl('apply', '-f', '-', input_data=json.dumps(resource))


def setup_secrets(web_url):
    namespace = {'apiVersion': 'v1', 'kind': 'Namespace', 'metadata': {'name': NAMESPACE}}
    kubectl('apply', '-f', '-', input_data=json.dumps(namespace))
    configs, postgres = build_configs(web_url)
    apply_secret('postgres-credentials', postgres)
    for name, env in configs.items():
        apply_secret(f'{name}-config', env)


def login_server(acr):
    return f'{acr}.azurecr.io'


def push(acr):
    run(tool('az'), 'acr', 'login', '--name', acr)
    for name in PORTS:
        local = f'entradasya/{name}:{TAG}'
        remote = f'{login_server(acr)}/entradasya/{name}:{TAG}'
        print(f'Construyendo y publicando {remote}...', flush=True)
        run(tool('docker'), 'build', '-t', local, str(folder(name)))
        run(tool('docker'), 'tag', local, remote)
        run(tool('docker'), 'push', remote)


def public_ip():
    result = kubectl('-n', NAMESPACE, 'get', 'service', 'client', '-o',
                     'jsonpath={.status.loadBalancer.ingress[0].ip}', capture=True)
    return result.stdout.strip()


def deploy(acr, web_url):
    setup_secrets(web_url or 'http://localhost')
    manifest = kubectl('kustomize', str(ROOT / 'deploy' / 'aks'), capture=True).stdout
    manifest = manifest.replace('ACR_LOGIN_SERVER', login_server(acr))
    kubectl('apply', '-f', '-', input_data=manifest)
    kubectl('-n', NAMESPACE, 'rollout', 'status', 'statefulset/postgres', '--timeout=10m')
    for name in ['mailpit', *PORTS]:
        kubectl('-n', NAMESPACE, 'rollout', 'status', f'deployment/{name}', '--timeout=10m')
    ip = public_ip()
    if ip and not web_url:
        # Los enlaces de los correos y de los tickets deben apuntar a la IP pública.
        setup_secrets(f'http://{ip}')
        kubectl('-n', NAMESPACE, 'rollout', 'restart', 'deployment/orders',
                'deployment/notifications')
        for name in ('orders', 'notifications'):
            kubectl('-n', NAMESPACE, 'rollout', 'status', f'deployment/{name}', '--timeout=5m')
    status()
    print(f'Web pública: http://{ip}' if ip else
          'La IP pública aún no está lista: python scripts/k8s-aks.py status', flush=True)


def status():
    kubectl('-n', NAMESPACE, 'get', 'pods,services,pvc', '-o', 'wide')


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('push', 'deploy', 'status'))
    parser.add_argument('--acr', help='Nombre del Azure Container Registry (sin .azurecr.io)')
    parser.add_argument('--web-url', help='URL pública fija (por defecto, la IP del LoadBalancer)')
    args = parser.parse_args()
    try:
        if args.action in ('push', 'deploy') and not args.acr:
            raise RuntimeError('Indica --acr <nombre>.')
        if args.action == 'push':
            push(args.acr)
        elif args.action == 'deploy':
            deploy(args.acr, args.web_url)
        else:
            status()
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
