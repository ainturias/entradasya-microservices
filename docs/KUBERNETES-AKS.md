# EntradasYa en Azure Kubernetes Service (AKS)

Despliegue del proyecto final del Módulo 3: la aplicación corre en un clúster AKS. **Todos los servicios son internos (ClusterIP) y el único expuesto a Internet es el frontend (`client`, Service `LoadBalancer`, puerto 80).**

## Arquitectura en el clúster

```
                    Internet
                       │  http://<EXTERNAL-IP>
               ┌───────▼────────┐  Service LoadBalancer :80 → 5173
               │     client      │  (React + Vite preview: proxy /api/*)
               └───────┬────────┘
        ┌──────────┬───┴──────┬──────────┐        Services ClusterIP (solo red interna)
     auth:8001  events:8002  orders:8003  tickets:8005  checkin:8007
                              │   │   │
                 payments:8004  notifications:8006 ──► mailpit:1025
                              │
              postgres:5432 (StatefulSet + disco Azure, 6 bases: una por servicio)
```

| Recurso | Tipo | Exposición |
|---|---|---|
| client | Deployment + Service **LoadBalancer** | IP pública, puerto 80 |
| auth, events, orders, payments, tickets, notifications, checkin | Deployment + Service ClusterIP | interna |
| postgres | **StatefulSet** + `volumeClaimTemplates` (managed-csi 2 Gi) + Service ClusterIP | interna |
| mailpit | Deployment + Service ClusterIP | interna (se ve con `port-forward`) |
| tickets-data | PersistentVolumeClaim (managed-csi 1 Gi) | PDF de las entradas |
| `*-config`, `postgres-credentials` | Secrets | generados al azar, nunca en git |

Todos los contenedores tienen las tres sondas de salud, además de `requests` y `limits`:

| Sonda | Qué hace | Configuración |
|---|---|---|
| `startupProbe` | Da hasta 150 s para arrancar; mientras tanto no corren las otras dos | `/health` (o `pg_isready` en PostgreSQL), cada 5 s, 30 intentos |
| `readinessProbe` | Si falla, el pod deja de recibir tráfico del Service | `/health`, cada 10 s |
| `livenessProbe` | Si falla varias veces, Kubernetes reinicia el contenedor | `/health`, cada 10 s, 6 intentos |

Diagrama interactivo generado con [Archify](https://github.com/tt-a1i/archify) a partir del código: [arquitectura/entradasya-aks.html](arquitectura/entradasya-aks.html) (abrir en el navegador).

![Arquitectura de EntradasYa en AKS](arquitectura/entradasya-aks.png)

## Archivos

- `k8s/`: manifiestos base (los mismos que se usan en local con kind).
- `deploy/aks/kustomization.yaml`: variante para AKS. Cambia solo tres cosas:
  - las imágenes del ACR;
  - `client` pasa a LoadBalancer en el puerto 80;
  - los `hostPath` pasan a PVC.
- `scripts/k8s-aks.py`:
  - `push`: construye y publica las 8 imágenes en el ACR.
  - `deploy`: crea el namespace y los Secrets, aplica los manifiestos, espera a que todo esté listo y configura la URL pública.
  - `status`: muestra pods, servicios y PVC.

## Paso a paso

Requisitos: Azure CLI, kubectl, Docker y Python 3.

```bash
# 1. Sesión en Azure
az login

# 2. Grupo de recursos, registry y clúster (Free Trial: máx. 4 vCPU por región)
az group create -n rg-entradasya-aks -l eastus2
az acr create -g rg-entradasya-aks -n <acr> --sku Basic
az aks create -g rg-entradasya-aks -n aks-entradasya --tier free \
  --node-count 2 --node-vm-size <tamaño-2vCPU> --attach-acr <acr> --generate-ssh-keys

# 3. Conectar kubectl al clúster (lo mismo que el botón "Connect" del portal)
az aks get-credentials -g rg-entradasya-aks -n aks-entradasya
kubectl get nodes

# 4. Publicar las imágenes y desplegar
python scripts/k8s-aks.py push   --acr <acr>
python scripts/k8s-aks.py deploy --acr <acr>

# 5. Verificar
kubectl get pods -n entradasya
kubectl get svc  -n entradasya     # solo client tiene EXTERNAL-IP
```

Abrir `http://<EXTERNAL-IP>`. Flujo de prueba:
1. registrarse;
2. el organizador crea y publica un evento;
3. el cliente compra con la tarjeta `4242 4242 4242 4242` (con `0000` se rechaza);
4. se genera el ticket PDF con QR;
5. el portero hace check-in, y un segundo intento se rechaza.

Correos (Mailpit, sin exponerlo a Internet):

```bash
kubectl port-forward -n entradasya svc/mailpit 8025:8025   # http://localhost:8025
```

## Comandos útiles para la demo

```bash
kubectl get all -n entradasya
kubectl describe svc client -n entradasya
kubectl logs -n entradasya deploy/orders
kubectl delete pod -n entradasya -l app=entradasya-events   # Kubernetes lo recrea solo
kubectl scale deploy/events -n entradasya --replicas=2
```

## Apagar todo (evita costos)

```bash
az group delete -n rg-entradasya-aks --yes --no-wait
```
