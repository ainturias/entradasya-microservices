# Guion C del video: solo código DevOps (Docker, pipelines, escáneres, Kubernetes)

> **Actualización 20-12:** el repo [DESPLEGADO] ya tiene su propio pipeline en verde: `.github/workflows/ci-cd.yml`. Hace gitleaks → hadolint → build → trivy → SBOM → push al ACR → deploy en AKS, y corre en cada push. En las partes 2-4 conviene mostrar **ese** workflow y su pestaña Actions en verde, en lugar del repo [EQUIPO]. Ya no aplica la advertencia de que "nunca se ejecutó". Las 8 imágenes desplegadas tienen 0 vulnerabilidades HIGH/CRITICAL con parche.

Es una alternativa a los guiones [A](GUION-VIDEO.md) (infraestructura) y [B](GUION-VIDEO-CODIGO.md) (código de la app). Aquí cada integrante explica **archivos de DevOps**: Dockerfiles, workflows de CI/CD, configuración de escáneres y manifiestos de Kubernetes. Cada uno termina con un comando en vivo.

## Antes de leer: el código está en dos repos

| Abreviatura | Repo | Qué tiene |
|---|---|---|
| **[DESPLEGADO]** | `ainturias/entradasya-microservices` (fork del repo de Jorge) | La app que corre en AKS: Dockerfiles en 5 lenguajes, `k8s/`, `deploy/aks/` y `scripts/k8s-aks.py` |
| **[EQUIPO]** | `ainturias/dcid-entradas-ya`, rama `docker/optimizar-imagenes` | Lo de los prácticos: los pipelines de la clase 4, la optimización de imágenes de la clase 8 y el pipeline con escáneres de la clase 9 |

Hay que decir esto en el video sin esconderlo: *"Los pipelines y escáneres los construimos en los prácticos sobre la versión Node del proyecto. Para el despliegue final usamos la versión políglota."* Es la verdad, y muestra el recorrido del módulo.

**⚠️ Dos cosas a resolver antes de grabar:**
1. **El pipeline de escáneres (`docker-images.yml`) nunca se ejecutó en GitHub Actions.** El repo no tiene ninguna ejecución, porque el workflow solo existe en una rama. Los escáneres sí se probaron en local. En el video, se muestra el YAML y se ejecutan los escáneres en local, en vivo (partes 3 y 4). No hay que decir que "el pipeline pasó en verde".
2. **trivy encuentra 10 vulnerabilidades HIGH/CRITICAL en la imagen desplegada de payments**: 9 HIGH y 1 CRITICAL. Lo probé el 20-12. Todas están en la base `debian:bookworm-slim`. El binario de Go tiene **0** y ninguna tiene parche publicado todavía. Esto se explica en la parte 4 como hallazgo real. Es mejor mostrarlo que ocultarlo.

| # | Parte | Archivos | Comando en vivo |
|---|---|---|---|
| 1 | Dockerfiles multi-stage | `payments/Dockerfile`, `orders/Dockerfile`, `.dockerignore`, `Dockerfile.antes` | `docker images` (1,64 GB → 138 MB) |
| 2 | Pipelines de CI/CD | `_deploy-service.yml`, `deploy-auth.yml` | Pestaña Actions o el YAML |
| 3 | Escáneres de código y Dockerfile | `docker-images.yml` (etapas 1-2) y `.gitleaks.toml` | `hadolint` en vivo |
| 4 | Escáneres de imagen y publicación | `docker-images.yml` (etapa 3) | `trivy` en vivo sobre la imagen desplegada |
| 5 | Manifiestos de Kubernetes | `k8s/orders.yaml`, `k8s/postgres.yaml`, `deploy/aks/kustomization.yaml` | `kubectl get all` |
| 6 | Despliegue y operación | `scripts/k8s-aks.py` | `kubectl delete pod` y `scale`, y la app |

**Preparar en la PC que comparte pantalla:**
- los 2 repos abiertos en VS Code;
- Docker Desktop encendido;
- las imágenes `hadolint/hadolint` y `aquasec/trivy` ya descargadas, para que la demo no espere la descarga;
- `kubectl` conectado al clúster.

---

## Parte 1: Dockerfiles multi-stage (~3 min)

**Archivos:**
- [EQUIPO] `docs/Dockerfile.antes`, líneas 1-4: así empezamos.
- [DESPLEGADO] `server/payments/Dockerfile` (Go), líneas 1-20.
- [DESPLEGADO] `server/orders/Dockerfile` (.NET), líneas 2, 15 y 20.
- [DESPLEGADO] `server/payments/.dockerignore`.

**En vivo:**
```
docker images | findstr payments
```
Muestra `antes` 1,64 GB, `node-alpine` 247 MB, `optimizada` 120 MB y `1.0` 138 MB.

**Qué decir:**

> Buenas noches, ingeniero. Somos Capa 8. En este video cada uno explica una parte del código DevOps de **EntradasYa**: Docker, pipelines, escáneres y Kubernetes.
>
> *(Dockerfile.antes.)* Así empezamos: `FROM node:22`, `COPY . .`, `npm install`. Funciona, pero la imagen pesaba **1,64 GB**. Traía compiladores, herramientas y las dependencias de desarrollo.
>
> *(payments/Dockerfile.)* Esta es la versión final de payments, en Go. Es un **multi-stage build** con dos etapas:
> - La primera, `golang:1.27-bookworm AS build`, compila. *(Líneas 6-7.)* Copiamos primero `go.mod` y `go.sum` y descargamos dependencias. Docker guarda esa capa en **caché**: si solo cambia el código, no vuelve a descargar nada.
> - *(Línea 10.)* `CGO_ENABLED=0` genera un binario **estático**, que no depende de librerías del sistema.
> - *(Línea 13.)* La segunda etapa parte de `debian:bookworm-slim` y *(línea 15)* solo copia el binario. **El compilador de Go no llega a producción.**
>
> *(Línea 19.)* `USER 10001:10001`: el contenedor **no corre como root**. Si alguien encuentra una vulnerabilidad, no tiene permisos de administrador.
>
> *(orders/Dockerfile.)* El de .NET sigue el mismo patrón: compila con el **SDK** *(línea 2)* y corre con el **runtime** `aspnet` *(línea 15)*, que es mucho más liviano, con el usuario sin privilegios de Microsoft *(línea 20)*.
>
> *(.dockerignore.)* Y el `.dockerignore` evita que los `.env` con contraseñas, `node_modules` o `bin` entren a la imagen.
>
> *(Terminal.)* El resultado: de **1,64 GB a 138 MB**.
>
> Construir imágenes a mano no escala. Mi compañero explica cómo lo automatizamos con pipelines.

---

## Parte 2: Pipelines de CI/CD (~3 min)

**Archivos:**
- [EQUIPO] `.github/workflows/deploy-auth.yml`, líneas 1-15.
- [EQUIPO] `.github/workflows/_deploy-service.yml`, líneas 1-40.
- [EQUIPO] `templates/workflows/deploy-SERVICIO.yml`: la plantilla.

**En vivo:** abrir en GitHub la pestaña **Actions** del repo, o bien la carpeta `.github/workflows/` en VS Code con los 11 archivos.

**Qué decir:**

> En la clase 4 armamos **un pipeline por microservicio**, con GitHub Actions.
>
> *(deploy-auth.yml.)* Este es el de auth. *(Líneas 4-7.)* Se dispara con un `push` a `main`, **pero solo si cambió algo dentro de `services/auth/`**: eso es el filtro `paths`. Si modifico payments, el pipeline de auth no corre. Así, cada servicio se despliega de forma independiente, que es la idea de los microservicios. *(Línea 8.)* `workflow_dispatch` permite ejecutarlo a mano.
>
> *(Líneas 11-15.)* No repite la lógica: **reutiliza** otro workflow con `uses:` y le pasa el nombre del servicio. Es el mismo principio que una función.
>
> *(_deploy-service.yml.)* El workflow reutilizable:
> - *(Líneas 8-13.)* `workflow_call` recibe el nombre del servicio como parámetro.
> - *(Líneas 20-22.)* `concurrency` con `cancel-in-progress: false`: si se despliegan dos servicios a la vez, **esperan en fila** en vez de pisarse en el servidor.
> - *(Líneas 26-27.)* La clave SSH y el host vienen de **GitHub Secrets**, nunca del código. *(Líneas 30-33.)* Si faltan, el pipeline falla con un mensaje claro.
> - *(Líneas 34-37.)* Escribe la clave con permisos `600`, se conecta por SSH y ejecuta el script de despliegue.
> - *(Líneas 38-40.)* `if: always()` **borra la clave** aunque el despliegue falle.
>
> *(templates/.)* Dejamos una **plantilla**: agregar un servicio nuevo es copiar un archivo y cambiar un nombre.
>
> Este pipeline despliega, pero no revisa la seguridad. Mi compañero explica cómo le agregamos escáneres.

---

## Parte 3: Escáneres de código y de Dockerfile (~3 min)

**Archivos:**
- [EQUIPO] `.github/workflows/docker-images.yml`, líneas 1-18 (el orden de las etapas), 35-60 (gitleaks y semgrep) y 63-84 (hadolint).
- [EQUIPO] `.gitleaks.toml`.
- [EQUIPO] `docs/ESCANERES.md`, tabla "Qué se encontró".

**En vivo, sobre el Dockerfile desplegado** (ejecutarlo desde la carpeta del repo [DESPLEGADO]):
```
docker run --rm -i hadolint/hadolint < server/payments/Dockerfile
```
No muestra nada y termina sin error: **pasa limpio**. Lo probé el 20-12.

**Qué decir:**

> En la clase 9 armamos un pipeline de **seguridad**. *(Líneas 3-7.)* Tiene tres etapas en orden, y **si una falla, las siguientes no corren y no se publica nada**.
>
> *(Líneas 44-48.)* **Etapa 1, el código.** **gitleaks** busca contraseñas, tokens y claves en el código, **y también en todo el historial de git**. *(Línea 41: `fetch-depth: 0`.)* Esto importa: si alguien subió una contraseña y después la borró, sigue en el historial, y gitleaks la encuentra.
>
> *(Líneas 50-54.)* **semgrep** es un **SAST**: análisis estático. Revisa el código sin ejecutarlo y busca inyecciones, XSS y malas prácticas. *(Señalar `--error`.)* Si encuentra algo, el pipeline falla.
>
> *(Líneas 63-79.)* **Etapa 2, los Dockerfiles.** **hadolint** revisa los 8 Dockerfiles con buenas prácticas: usuario no root, versiones fijas, capas.
>
> *(ESCANERES.md.)* No todo lo que encuentran es un problema real. Hubo **falsos positivos**, como un ejemplo de `curl` en un README que gitleaks marcó como token. *(.gitleaks.toml.)* Esos se excluyen **de forma explícita y justificada**. Lo que no se hace es apagar el escáner.
>
> *(Terminal: ejecutar hadolint.)* Lo ejecuto en vivo contra el Dockerfile de payments que está desplegado en Kubernetes. Sin avisos: cumple las buenas prácticas.
>
> Un Dockerfile bien escrito todavía puede tener librerías vulnerables adentro. Eso lo revisa la siguiente etapa, que explica mi compañera.

---

## Parte 4: Escáneres de imagen y publicación (~3 min)

**Archivos:**
- [EQUIPO] `.github/workflows/docker-images.yml`:
  - líneas 87-102: matrix de 8 imágenes;
  - 126-135: construir sin publicar;
  - 137-157: trivy, grype, dockle y SBOM;
  - 165-181: publicar solo si todo pasó.

**En vivo, sobre la imagen desplegada** (tarda unos 30 segundos):
```
docker run --rm -v //var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity HIGH,CRITICAL entradasya/payments:1.0
```
Resultado del 20-12: `debian` con **10 vulnerabilidades (9 HIGH, 1 CRITICAL)**, `gobinary` con **0**.

**Qué decir:**

> **Etapa 3, la imagen.** *(Líneas 89-102.)* Con una **matrix**, GitHub ejecuta el mismo trabajo **8 veces en paralelo**, una por servicio. *(Línea 89: `needs`.)* Solo arranca si las etapas 1 y 2 pasaron.
>
> *(Líneas 126-132.)* Construye la imagen con `push: false`: **todavía no la publica**.
>
> *(Líneas 137-141.)* **trivy** busca vulnerabilidades conocidas, los **CVE**, en el sistema operativo y en las librerías. Con `--exit-code 1`, si hay alguna HIGH o CRITICAL, el pipeline se detiene.
> *(Líneas 143-146.)* **grype** es una segunda opinión con otra base de datos.
> *(Líneas 148-151.)* **dockle** revisa la imagen ya construida: usuario, healthcheck y secretos en variables.
> *(Líneas 153-157.)* El **SBOM** es el inventario de todo lo que lleva la imagen, como la lista de ingredientes de un producto.
>
> *(Líneas 165-181.)* Solo si **todo** pasó, se publica en el registry **la misma imagen que se escaneó**.
>
> *(Terminal: ejecutar trivy.)* Lo ejecuto en vivo sobre la imagen de payments que corre en el clúster. *(Señalar.)* El binario de Go tiene **cero** vulnerabilidades. Pero la base `debian:bookworm-slim` tiene **10, una crítica**, y ninguna tiene parche publicado todavía. Con este pipeline, **esa imagen no se habría publicado**.
>
> ¿Cómo se corrige? Como el binario de Go es estático, puede correr en una imagen **distroless** o **scratch**, que no tienen sistema operativo, ni shell, ni esos paquetes. Esa es la mejora que sigue. Esto muestra para qué sirven los escáneres: **una imagen chica no es lo mismo que una imagen segura**.
>
> Con las imágenes listas, mi compañero explica cómo las ejecuta Kubernetes.

---

## Parte 5: Manifiestos de Kubernetes (~3 min)

**Archivos:**
- [DESPLEGADO] `k8s/orders.yaml`:
  - líneas 1-13: el Service y su selector;
  - 17-33: el Deployment;
  - 37-39: `envFrom`;
  - 40-62: las tres probes;
  - 63-68: resources.
- [DESPLEGADO] `k8s/postgres.yaml`:
  - línea 36: StatefulSet;
  - 51-60: initContainer;
  - 70 en adelante: probes.
- [DESPLEGADO] `deploy/aks/kustomization.yaml`, líneas 13-37 y 40-77.

**En vivo:**
```
kubectl get all -n entradasya
```

**Qué decir:**

> *(orders.yaml, Service.)* Cada microservicio tiene un **Service** y un **Deployment**. El Service le da un **nombre fijo** en la red interna, `orders`, y con el **selector** *(líneas 12-13)* encuentra los pods que tienen el label `app: entradasya-orders` *(línea 28)*. Si los labels no coinciden, el Service queda sin pods.
>
> *(Líneas 37-39.)* `envFrom: secretRef`: la configuración y las contraseñas vienen de un **Secret** de Kubernetes. En el YAML no hay ninguna contraseña.
>
> *(Líneas 40-62.)* Las **tres probes**:
> - la **startup** da hasta 150 segundos para arrancar;
> - la **readiness** saca el pod del Service si no está listo;
> - la **liveness** lo reinicia si se cuelga.
>
> *(Líneas 63-68.)* **requests y limits**: lo mínimo reservado y el techo de memoria, para que un servicio no tumbe el nodo.
>
> *(postgres.yaml.)* La base de datos **no** es un Deployment: es un **StatefulSet** *(línea 36)*, porque tiene estado, y cada réplica necesita su propio disco con un nombre estable. *(Líneas 51-60.)* Un **initContainer** corre antes que Postgres y le da al usuario 999 la propiedad del disco.
>
> *(kustomization.yaml.)* Para Azure usamos **Kustomize**: no copiamos los YAML, aplicamos **parches**.
> - *(Líneas 13-37.)* Reemplaza las imágenes locales por las del registry.
> - *(Líneas 40-53.)* El client pasa a **LoadBalancer en el puerto 80**: el único con IP pública.
> - *(Líneas 54-77.)* Postgres usa un **disco administrado de Azure** con `volumeClaimTemplates`.
>
> *(Terminal.)* Este es el resultado: Deployments, un StatefulSet y Services, **todos ClusterIP menos el client**.
>
> Para terminar, mi compañero explica cómo se despliega y qué pasa cuando algo falla.

---

## Parte 6: Despliegue y operación (~3 min)

**Archivo:** [DESPLEGADO] `scripts/k8s-aks.py`
- líneas 137-145: `push`, que hace build, tag y push al ACR;
- 65-76: contraseñas al azar;
- 84-108: los Secrets por servicio;
- 154-170: `deploy` y los rollouts.

**En vivo:**
```
kubectl get pods -n entradasya -w                     (en otra terminal)
kubectl delete pod -l app=entradasya-events -n entradasya
kubectl scale deploy events --replicas=3 -n entradasya
kubectl get pods -n entradasya
kubectl scale deploy events --replicas=1 -n entradasya
```
Al final, abrir http://20.69.213.109 y hacer una compra rápida.

**Qué decir:**

> Todo el despliegue está automatizado en este script de Python.
>
> *(push, líneas 137-145.)* Primero `az acr login`. Después, para cada uno de los 8 servicios: `docker build`, `docker tag` con la dirección de nuestro **Azure Container Registry** y `docker push`. Kubernetes no compila: solo baja imágenes del registry.
>
> *(Líneas 65-76.)* Las contraseñas de las 6 bases y las claves JWT se generan con `secrets.token_urlsafe`, que es criptográficamente seguro. Se guardan solo en la PC que despliega y en los Secrets del clúster. **Nunca en git.**
>
> *(Líneas 93-94.)* Las URLs entre servicios usan el **DNS interno**: `http://events:8002`. *(Líneas 99-101.)* Cada servicio recibe **su propia base y su propio usuario**: una base por microservicio.
>
> *(deploy, líneas 154-170.)* Aplica todo con Kustomize y espera con `rollout status` a que cada servicio esté listo. Después lee la IP pública del LoadBalancer y se la pasa a los servicios que arman enlaces, como el del correo.
>
> *(Terminal: borrar el pod.)* Ahora, operación. Borro un pod a propósito, y Kubernetes **crea otro solo**, porque el Deployment pide 1 réplica. *(Escalar.)* Si llega mucho tráfico, con un comando hay **3 réplicas** y el Service reparte entre ellas.
>
> *(Navegador.)* Y la app sigue funcionando en la IP pública.
>
> **Cierre:** recorrimos el camino completo. Dockerfiles optimizados de 1,6 GB a 138 MB, pipelines por microservicio, escáneres que frenan imágenes vulnerables (y encontraron un hallazgo real que ya sabemos cómo corregir) y un despliegue en Kubernetes con un solo punto público, secretos fuera del código y autorreparación. Gracias, ingeniero.

---

## Comparación de los tres guiones

| | A ([07](GUION-VIDEO.md)) | B ([09](GUION-VIDEO-CODIGO.md)) | C (este) |
|---|---|---|---|
| Enfoque | Azure y Kubernetes, demo de la app | Código de la app (5 lenguajes) | Código DevOps: Docker, CI, escáneres, K8s |
| Cubre la consigna (clúster y servicios) | ✅✅ | ✅ (parte 6) | ✅ (partes 5-6) |
| Conecta con los prácticos del módulo | parcial | poco | ✅✅ (clases 4, 8 y 9) |
| Riesgo | poco código | poco DevOps | dos repos que explicar; el pipeline nunca corrió en GitHub |
