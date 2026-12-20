# EntradasYa

Aplicación local para descubrir eventos, comprar entradas con pago simulado, descargar PDF con QR y controlar el ingreso una sola vez. Interfaz en español, responsive, con la paleta lima acordada.

Repositorio: [Jorgito-cc/entradasya-microservices](https://github.com/Jorgito-cc/entradasya-microservices).

## Abrir y ejecutar

En Windows con Docker Desktop, sigue la [guía Docker local](docs/DOCKER-LOCAL.md).
Los ocho componentes se construyen con sus propios Dockerfile y comparten una red de Docker.
Las seis bases se mantienen en PostgreSQL local.

Para la práctica de Kubernetes en un clúster local con kind, sigue la [guía Kubernetes local](docs/KUBERNETES-LOCAL.md) y el [estado y los pasos pendientes](docs/ESTADO-Y-PASOS-KUBERNETES.md). Ese entorno usa una base PostgreSQL propia dentro del clúster y publica únicamente la web en `127.0.0.1:5173`.

**Proyecto final (Módulo 3): despliegue en Azure Kubernetes Service.** Guía en [docs/KUBERNETES-AKS.md](docs/KUBERNETES-AKS.md), diagrama de arquitectura en [docs/arquitectura/](docs/arquitectura/entradasya-aks.png) y guiones del video: [infraestructura](docs/GUION-VIDEO.md), [código de la app](docs/GUION-VIDEO-CODIGO.md), [DevOps](docs/GUION-VIDEO-DEVOPS.md) y [DevOps explicado fácil](docs/GUION-VIDEO-DEVOPS-FACIL.md). CI/CD automático a AKS en cada push: [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml).

La [consigna del ingeniero](docs/LO_QUE_EL_INGENIERO_PIDE.md) y la [lista detallada de lo hecho y lo pendiente](docs/diegoestofalta.md) explican la diferencia entre la preparación local y la entrega final en la nube.

En esta computadora las dependencias y las seis bases ya están instaladas. Desde la raíz del proyecto:

```bash
cd /home/jorge/Proyectos/mod3
./iniciar.sh
```

- Web: http://127.0.0.1:5173
- Correos de prueba: http://127.0.0.1:8025
- Estado: `python3 scripts/local.py status`
- Detener aplicaciones: `./detener.sh`
- Reiniciar solo un servicio: `python3 scripts/local.py restart orders`
- Logs: `python3 scripts/local.py logs orders`

`iniciar.sh` inicia las siete APIs y la web en segundo plano, conserva los PID del proyecto y comprueba su salud. Los logs y el estado se guardan en `.local/`, excluida de Git. No termina procesos ajenos. `detener.sh` conserva PostgreSQL y Mailpit; Mailpit funciona como servicio del usuario.

Abrí `EntradasYa.code-workspace` en Antigravity para trabajar con `client` y `server` juntos. También podés abrir las carpetas por separado.

## Cuentas locales de demostración

| Rol | Correo | Contraseña de demostración |
| --- | --- | --- |
| Cliente | cliente@entradasya.test | Cliente123! |
| Organizador | organizador@entradasya.test | Organizador123! |
| Portero | portero@entradasya.test | Portero123! |

El registro público crea clientes. Los otros roles se provisionan con el seed local; el formulario de registro no concede permisos de organizador o portero. Los eventos de ejemplo están fechados en 2027, son editables por el organizador y no se reinician al arrancar.

Pago de prueba: ingresar solo los cuatro últimos dígitos. `4242` aprueba; `0000` rechaza y libera los cupos. No se cobra dinero ni se envían correos al exterior.

## Arquitectura y tecnologías

| Carpeta | Tecnología | Puerto | Datos propios |
| --- | --- | --- | --- |
| client | React + TypeScript + Vite + Tailwind CSS + Motion | 5173 | Ninguna BD |
| server/auth | Node.js + TypeScript + Express | 8001 | auth_db |
| server/events | Python + FastAPI | 8002 | events_db |
| server/orders | .NET 10 / ASP.NET Core | 8003 | orders_db |
| server/payments | Go | 8004 | payments_db |
| server/tickets | Python + FastAPI + ReportLab + QR | 8005 | tickets_db + archivos PDF |
| server/notifications | Node.js + TypeScript + SMTP | 8006 | Ninguna BD |
| server/checkin | Go | 8007 | checkin_db |

El frontend organiza cada funcionalidad en `domain`, `application`, `infrastructure` y `presentation`. Cada backend tiene dominio, casos de uso con puertos y adaptadores de entrada/salida independientes. Ningún servicio consulta una base ajena.

```mermaid
flowchart LR
  Web[React / Vite] --> Auth[auth · Node]
  Web --> Events[events · FastAPI]
  Web --> Orders[orders · .NET 10]
  Web --> Tickets[tickets · FastAPI]
  Web --> Checkin[checkin · Go]
  Orders -->|Reserva / libera| Events
  Orders --> Payments[payments · Go]
  Orders --> Tickets
  Orders --> Notifications[notifications · Node]
  Notifications --> Mailpit[Mailpit local]
  Checkin -->|Valida QR| Tickets
```

La web usa el proxy de Vite, incluso en Docker local. Expone las rutas `/api/auth`, `/api/events`, `/api/orders`, `/api/tickets` y `/api/checkin`. Payments, notifications y todas las rutas `/internal` requieren una clave de servicio y quedan fuera del proxy.

Seis bases PostgreSQL, seis usuarios exclusivos sin superusuario y credenciales distintas. Los JWT incluyen rol, emisor, audiencia y vencimiento, y cada API los valida localmente. `.env` y los PDF generados están excluidos de Git.

Contrato REST completo: [docs/api-contract.md](docs/api-contract.md). Cada servicio contiene su README y `.env.example`.

## Instalar en otro entorno local

Requisitos: Node 24, Python 3.14 con venv, SDK .NET 10, Go 1.27, PostgreSQL y Mailpit. Versiones verificadas e incidencias en [docs/BITACORA.md](docs/BITACORA.md).

Clonar el repositorio con una cuenta que tenga acceso:

```bash
git clone https://github.com/Jorgito-cc/entradasya-microservices.git
cd entradasya-microservices
```

Los `.env`, las bases de datos, las entradas PDF, las dependencias y los archivos compilados se crean localmente; no se descargan del repositorio. Antes de arrancar, configurar Mailpit como servicio de usuario `mailpit.service` y revisar `DOTNET_ROOT` en `scripts/local.py` si el SDK no está en `~/.dotnet`.

```bash
# Pide la contraseña del administrador postgres sin guardarla.
python3 scripts/setup-local.py --provision
# Instala paquetes del proyecto y construye todas las aplicaciones.
python3 scripts/install.py
./iniciar.sh
```

El setup no cambia contraseñas de roles existentes ni modifica bases con otro propietario. Los secretos compartidos y las contraseñas de cada servicio se generan aleatoriamente. Al cambiar puertos o URLs, actualizar los `.env` de servicios, web y orquestación según `.env.example`.

Para desarrollo con recarga: `npm run dev` desde `client`, `npm run dev` desde auth/notifications, `dotnet watch --no-launch-profile` desde orders, y `uvicorn ... --reload` usando el `.venv` de cada servicio Python. Detener previamente el servicio gestionado para no ocupar el mismo puerto.

## Pruebas

```bash
# Comprueba salud y flujo real, concurrencia y recuperación ante caídas.
python3 scripts/test-flow.py
# Builds y pruebas unitarias/de integración por servicio.
python3 scripts/check.py
# Pruebas de interfaz, con las APIs ya iniciadas.
cd client && npm run test:e2e
```

Las pruebas de flujo crean usuarios y eventos propios y cancelan esos eventos al terminar. Reinician brevemente events, payments, tickets y notifications para comprobar recuperación, por lo que deben ejecutarse durante desarrollo, fuera de una demostración. No borran datos ajenos. El informe queda en `.local/test-flow-report.json`.

Las pruebas de navegador verifican filtros, registro, pago aprobado/rechazado, PDF, QR, creación/edición/publicación/cancelación, ventas, ingreso manual, duplicados, lector de cámara con video sintético, sesión vencida y fallo de red. Conservan capturas en `.local/qa`. Si no hay Chromium de Playwright instalado, ejecutar `cd client && npx playwright install chromium` antes de probar. Resultado final y límites de la verificación en [docs/VALIDACION.md](docs/VALIDACION.md).

La entrada tiene un QR auténtico que se puede leer con la cámara o escribir manualmente. La cámara depende del permiso del navegador; localhost es un contexto seguro. Un fallo de conexión se muestra como error y no permite el ingreso. La validación y la descarga verifican el usuario correspondiente.

## Alcance local

Se implementa la v1 con .NET 10 LTS en lugar de la sugerencia original .NET 8, según lo acordado. El pago es simulado y el correo se captura en Mailpit. No hay reembolsos, asientos numerados ni funcionamiento offline. Cancelar un evento impide nuevas reservas; no crea un reembolso de compras previas.

La automatización reproducible de validación/arranque local está en `scripts/pipeline.py`. El código se versiona en GitHub; el despliegue automático requiere configurar un runner Ubuntu y un destino de despliegue, que todavía no están conectados. Ver [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md).
