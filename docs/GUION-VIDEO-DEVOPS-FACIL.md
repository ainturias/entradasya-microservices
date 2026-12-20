# Guion C explicado fácil: Docker, pipelines, escáneres y Kubernetes

> **Actualización 20-12:** el repo [DESPLEGADO] ya tiene su propio pipeline en verde: `.github/workflows/ci-cd.yml`. Hace gitleaks → hadolint → build → trivy → SBOM → push al ACR → deploy en AKS, y corre en cada push. En las partes 2-4 conviene mostrar **ese** workflow y su pestaña Actions en verde, en lugar del repo [EQUIPO]. Ya no aplica la advertencia de que "nunca se ejecutó". Las 8 imágenes desplegadas tienen 0 vulnerabilidades HIGH/CRITICAL con parche.

Es el [guion C](GUION-VIDEO-DEVOPS.md), pero explicado desde cero. Cada parte trae:

1. **La idea en palabras simples**, con un ejemplo de la vida real.
2. **El código**, copiado del repo.
3. **Qué hace cada línea**, explicado sin palabras técnicas.
4. **Qué decir en el video**: es para leer en voz alta.
5. **El comando en vivo** y qué tiene que aparecer en pantalla.

Cada parte dura **unos 3 minutos**. Habla una persona por parte y cada una lo hace una sola vez.

---

## Diccionario rápido (leer antes que nada)

| Palabra | Qué es, en simple |
|---|---|
| **Imagen** | Una "caja cerrada" con el programa y todo lo que necesita para funcionar. Como un táper con la comida ya lista. |
| **Contenedor** | La imagen **funcionando**. El táper abierto y la comida servida. |
| **Dockerfile** | La **receta** para armar la imagen, paso por paso. |
| **Registry** | El **depósito** donde se guardan las imágenes. Nosotros usamos ACR (Azure Container Registry). |
| **Pipeline (CI/CD)** | Un **robot** en GitHub que, cada vez que subimos código, hace tareas solo: probar, construir, revisar y publicar. |
| **Escáner** | Un **detector de problemas**: busca contraseñas olvidadas, código peligroso o librerías con fallas conocidas. |
| **CVE** | El **número de identificación** de una falla de seguridad conocida, por ejemplo CVE-2026-41992. |
| **Kubernetes** | El **jefe** que decide dónde corre cada contenedor, lo revive si se cae y le da más copias si hace falta. |
| **Pod** | Donde vive un contenedor dentro de Kubernetes. |
| **Deployment** | La orden "quiero **1 copia** del servicio orders funcionando siempre". |
| **Service** | El **nombre fijo** para encontrar a un servicio, como un número de teléfono que no cambia. |
| **Clúster / nodo** | El clúster es el **grupo de computadoras**. Cada computadora es un nodo. Nosotros tenemos 2. |

---

## Los dos repos (decirlo en el video)

- **[DESPLEGADO]** `ainturias/entradasya-microservices`: la app que **está funcionando** en Azure.
- **[EQUIPO]** `ainturias/dcid-entradas-ya`, rama `docker/optimizar-imagenes`: lo que hicimos en los **prácticos** (pipelines y escáneres).

> Frase para el video: *"Los pipelines y los escáneres los construimos en los prácticos, sobre la primera versión del proyecto. Para el despliegue final usamos la versión con 5 lenguajes."*

---

## Parte 1: Dockerfiles, la receta de la imagen (~3 min)

### La idea en simple
Si quieres mandarle una torta a alguien, **no le mandas la cocina entera**: le mandas solo la torta. Con las imágenes es igual. Para **cocinar** el programa (compilarlo) hacen falta herramientas pesadas, pero para **comerlo** (ejecutarlo) solo hace falta el resultado. Eso es un **multi-stage build**: una etapa cocina y la otra solo sirve el plato.

### El código, antes: así empezamos ([EQUIPO] `docs/Dockerfile.antes`)
```dockerfile
FROM node:22        # parte de una imagen enorme con TODO Node
WORKDIR /app        # trabaja en la carpeta /app
COPY . .            # copia TODO el proyecto, incluso lo que no hace falta
RUN npm install     # instala todo, incluso las herramientas de desarrollo
```
**Resultado: 1,64 GB.** Es como mandar la torta con el horno incluido.

### El código, después ([DESPLEGADO] `server/payments/Dockerfile`)
```dockerfile
# ---------- ETAPA 1: la cocina ----------
FROM golang:1.27-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

# ---------- ETAPA 2: el plato servido ----------
FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /out/server ./server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
ENV HOST=0.0.0.0 PORT=8004
EXPOSE 8004
USER 10001:10001
CMD ["./server"]
```

### Qué hace cada línea
| Línea | Qué hace, en simple |
|---|---|
| `FROM golang:1.27-bookworm AS build` | Toma una imagen que ya trae Go instalado y le pone el apodo **build** (la cocina). |
| `WORKDIR /src` | "Trabaja en la carpeta /src". |
| `COPY go.mod go.sum ./` | Copia **solo la lista de ingredientes** (las dependencias). |
| `RUN go mod download` | Descarga esos ingredientes. **Truco:** como la lista casi nunca cambia, Docker guarda este paso en **caché** y no lo repite. Construir la segunda vez es mucho más rápido. |
| `COPY cmd/ ...` y `COPY internal/ ...` | Ahora sí copia el código. |
| `RUN CGO_ENABLED=0 go build ...` | **Compila.** Genera un solo archivo ejecutable, `server`. `CGO_ENABLED=0` hace que no dependa de nada del sistema. |
| `FROM debian:bookworm-slim` | **Empieza de cero** con un Linux mínimo. Todo lo de la cocina queda afuera. |
| `COPY --from=build /out/server ./server` | Trae **solo el ejecutable** desde la cocina. El compilador de Go no viene. |
| `COPY --from=build .../ca-certificates.crt ...` | Trae los certificados para poder hablar por HTTPS. |
| `ENV HOST=0.0.0.0 PORT=8004` | Configura en qué dirección y puerto escucha. |
| `EXPOSE 8004` | Anota que el programa usa el puerto 8004. |
| `USER 10001:10001` | **Seguridad:** el programa NO corre como administrador (root). Si alguien lo hackea, no puede hacer casi nada. |
| `CMD ["./server"]` | El comando que se ejecuta al encender el contenedor. |

### El archivo `.dockerignore` (la lista de "esto NO va en la caja")
```
.env
.env.*
node_modules
bin
obj
```
Sirve para que **las contraseñas (.env)** y las carpetas pesadas **nunca entren** a la imagen.

### Qué decir en el video
> Buenas noches, ingeniero. Somos Capa 8. En este video cada uno explica una parte del código DevOps del proyecto EntradasYa.
>
> Empiezo por los Dockerfiles. Un Dockerfile es la **receta** para armar una imagen. *(Mostrar el Dockerfile.antes.)* Nuestra primera receta tenía 4 líneas y producía una imagen de **1,64 GB**, porque metía todo: herramientas, código de prueba, todo.
>
> *(Mostrar el de payments.)* La versión final usa un **multi-stage build**, con dos etapas.
> - La primera es como **la cocina**: tiene el compilador de Go y genera un solo archivo ejecutable.
> - La segunda es **el plato servido**: empieza de cero con un Linux mínimo y copia solo ese ejecutable. El compilador **no llega a producción**.
>
> *(Señalar `USER 10001`.)* Además, el contenedor no corre como administrador. Si alguien encuentra una falla, no puede tomar control de la máquina.
>
> *(Señalar `COPY go.mod`.)* Un truco: primero copiamos la lista de dependencias y después el código. Docker recuerda ese paso, así que cuando solo cambia el código, construye mucho más rápido.
>
> *(Mostrar .dockerignore.)* Y este archivo evita que las contraseñas entren a la imagen.

### En vivo
```
docker images | findstr payments
```
**Tiene que verse:**
```
entradasya/payments   antes         1.64GB
entradasya/payments   node-alpine   247MB
entradasya/payments   optimizada    120MB
entradasya/payments   1.0           138MB
```
> *"De 1,64 GB a 138 MB: la imagen es **12 veces más chica**."*
>
> *"Construir esto a mano para 8 servicios no escala. Mi compañero explica cómo lo automatizamos."*

---

## Parte 2: Pipelines, el robot que trabaja solo (~3 min)

### La idea en simple
Un pipeline es como un **robot de fábrica**. Cada vez que subimos código a GitHub, el robot se despierta y hace los pasos solo, siempre igual y sin olvidarse de ninguno. Nadie tiene que acordarse de "subir al servidor" a mano.

### El código, parte 1: el que se dispara ([EQUIPO] `.github/workflows/deploy-auth.yml`)
```yaml
name: deploy-auth

on:
  push:
    branches: [main]
    paths: ['services/auth/**']
  workflow_dispatch:

jobs:
  deploy:
    uses: ./.github/workflows/_deploy-service.yml
    with:
      service: auth
    secrets: inherit
```

| Línea | Qué hace, en simple |
|---|---|
| `name: deploy-auth` | El nombre que aparece en GitHub. |
| `on: push: branches: [main]` | "Despiértate cuando alguien suba código a la rama **main**". |
| `paths: ['services/auth/**']` | "...pero **solo si cambió algo dentro de la carpeta de auth**". Si cambio payments, este robot sigue durmiendo. **Cada microservicio se despliega por separado.** |
| `workflow_dispatch:` | Agrega un botón para ejecutarlo a mano. |
| `uses: ./.github/workflows/_deploy-service.yml` | No repite los pasos: **llama a otro robot** que ya sabe desplegar. Como llamar a una función. |
| `with: service: auth` | Le dice al otro robot **qué servicio** desplegar. |
| `secrets: inherit` | Le presta las contraseñas guardadas en GitHub. |

### El código, parte 2: el que hace el trabajo ([EQUIPO] `.github/workflows/_deploy-service.yml`, resumido)
```yaml
on:
  workflow_call:              # este robot solo trabaja cuando otro lo llama
    inputs:
      service:                # recibe el nombre del servicio
        required: true
        type: string

jobs:
  deploy:
    runs-on: ubuntu-24.04     # corre en una máquina Linux de GitHub
    concurrency:
      group: ec2-deploy       # todos los despliegues hacen UNA sola fila
      cancel-in-progress: false   # el que llega espera, no cancela al otro
    steps:
      - name: Desplegar en la EC2
        env:
          KEY: ${{ secrets.EC2_SSH_KEY }}   # la llave SSH, guardada en GitHub
          HOST: ${{ secrets.EC2_HOST }}     # la dirección del servidor
        run: |
          if [ -z "$KEY" ] || [ -z "$HOST" ]; then
            echo "::error::Faltan los secrets"   # si falta algo, avisa claro
            exit 1
          fi
          install -m 600 /dev/null key.pem        # crea un archivo que solo yo puedo leer
          printf '%s\n' "$KEY" > key.pem          # guarda la llave ahí
          ssh -i key.pem "ubuntu@$HOST" "bash .../deploy-service.sh $SVC"   # entra al servidor y despliega
      - name: Limpiar la clave
        if: always()          # SIEMPRE, aunque lo anterior haya fallado
        run: rm -f key.pem    # borra la llave
```

| Idea | Por qué importa |
|---|---|
| `concurrency` | Si suben auth y payments al mismo tiempo, **esperan en fila**. Si no, se pisarían en el servidor. |
| `secrets.EC2_SSH_KEY` | La llave **no está en el código**: está guardada en GitHub, en una caja fuerte. |
| `if: always()` + `rm -f key.pem` | Pase lo que pase, la llave **se borra** al final. No queda tirada. |

### Qué decir en el video
> Un pipeline es un **robot**. Cada vez que subimos código, hace los pasos solo, siempre igual.
>
> *(deploy-auth.yml.)* Este es el robot del servicio auth. Se despierta cuando alguien sube código a main, pero *(señalar `paths`)* **solo si cambió algo en la carpeta de auth**. Así cada microservicio se despliega independiente: si cambio pagos, no se toca el login.
>
> *(Señalar `uses`.)* No repetimos los pasos en 8 archivos. Tenemos **un robot reutilizable** y cada servicio lo llama pasándole su nombre, como una función con un parámetro.
>
> *(_deploy-service.yml.)* Tres detalles de este robot:
> - *(`concurrency`.)* Si dos servicios se despliegan a la vez, **hacen fila**.
> - *(`secrets`.)* La llave para entrar al servidor **no está en el código**: está en la caja fuerte de GitHub.
> - *(`if: always()`.)* Al final, **siempre borra la llave**, aunque el despliegue falle.
>
> Este robot despliega, pero no revisa si el código es seguro. Mi compañero explica los escáneres.

### En vivo
Abrir en VS Code la carpeta `.github/workflows/`. **Se ven 11 archivos:** un `deploy-<servicio>.yml` por servicio, más `_deploy-service.yml`, `deploy-infra.yml` y `docker-images.yml`.

---

## Parte 3: Escáneres de código y de Dockerfile (~3 min)

### La idea en simple
Antes de subir a un avión, pasas por **seguridad del aeropuerto**. Revisan tu equipaje en **varios controles**, y si uno encuentra algo, **no subes**. El pipeline de seguridad es igual: tres controles en orden, y si uno falla, la imagen **no se publica**.

```
 Control 1: el código    →   Control 2: la receta   →   Control 3: la caja terminada   →   ✈️ se publica
 (gitleaks + semgrep)        (hadolint)                  (trivy + grype + dockle)
         si falla ✋               si falla ✋                    si falla ✋
```

### El código: control 1, revisar el código ([EQUIPO] `.github/workflows/docker-images.yml`)
```yaml
  scan-codigo:
    steps:
      - uses: actions/checkout@v5
        with:
          fetch-depth: 0          # baja TODO el historial de git, no solo lo último

      - name: gitleaks (secretos, contraseñas, tokens)
        run: |
          docker run --rm -v "$PWD":/repo ghcr.io/gitleaks/gitleaks:latest git /repo \
            --no-banner -c /repo/.gitleaks.toml \
            --report-format json --report-path /repo/reports/gitleaks.json

      - name: "semgrep (SAST: inyecciones, XSS, malas prácticas)"
        run: |
          docker run --rm -v "$PWD":/src semgrep/semgrep:latest semgrep scan \
            --config p/javascript --config p/dockerfile --error \
            --json --output /src/reports/semgrep.json /src/services /src/web/src
```

| Herramienta | Qué busca, en simple | Ejemplo |
|---|---|---|
| **gitleaks** | **Contraseñas olvidadas** en el código. | Alguien escribió `password = "1234"` en un archivo. |
| `fetch-depth: 0` | Revisa también **el pasado**: todo el historial de git. | Si subiste una contraseña y después la borraste, **sigue en el historial**, y gitleaks la encuentra igual. |
| **semgrep** (SAST) | **Código peligroso**, leyéndolo sin ejecutarlo. | Código que permite meter comandos en la base de datos (inyección SQL). |
| `--error` | Si semgrep encuentra algo, **el pipeline falla**. | |
| `docker run ... :latest` | Cada herramienta corre en su propio contenedor, siempre en la **última versión**, para tener la lista de problemas actualizada. | |

### El código: control 2, revisar la receta
```yaml
  scan-dockerfiles:
    steps:
      - name: hadolint en los 8 Dockerfiles
        run: |
          fallo=0
          for f in services/*/Dockerfile web/Dockerfile; do       # recorre los 8 Dockerfiles
            docker run --rm -i hadolint/hadolint:latest hadolint - < "$f" || fallo=1   # si uno falla, lo anota
          done
          exit $fallo                                             # al final, falla si alguno falló
```
**hadolint** es como un **profesor que corrige la receta**: "no uses root", "fija las versiones", "junta estos pasos".

### Falsos positivos: cuando el detector se equivoca ([EQUIPO] `docs/ESCANERES.md`)
| Lo que marcó | ¿Era real? | Qué hicimos |
|---|---|---|
| gitleaks: un "token" en un README | ❌ Era un ejemplo de `curl` | Lo excluimos en `.gitleaks.toml`, **anotando por qué** |
| semgrep: `res.send(pdf)` | ❌ Era un PDF, no HTML | Comentario `nosemgrep` con la explicación |
| hadolint: `USER node` | ✅ Pide un número | Cambiado a `USER 1000:1000` |

> La regla: **no se apaga el detector**. Se revisa cada aviso y, si es falso, se excluye explicando por qué.

### Qué decir en el video
> El pipeline de seguridad funciona como **los controles de un aeropuerto**: tres controles en orden, y si uno encuentra algo, la imagen **no se publica**.
>
> *(gitleaks.)* El primer control busca **contraseñas olvidadas** en el código. *(Señalar `fetch-depth: 0`.)* Y revisa **todo el historial**: si alguien subió una contraseña y después la borró, sigue guardada en git, y gitleaks la encuentra igual.
>
> *(semgrep.)* Semgrep lee el código **sin ejecutarlo** y busca patrones peligrosos, como inyecciones. Eso se llama **SAST**, análisis estático.
>
> *(hadolint.)* El segundo control es **hadolint**, que corrige los Dockerfiles como un profesor: que no corran como administrador, que las versiones estén fijas.
>
> *(ESCANERES.md.)* No todo aviso es real. Por ejemplo, gitleaks marcó como contraseña un ejemplo de un README. Esos **falsos positivos** los excluimos, pero **anotando por qué**. Nunca apagamos el escáner.
>
> Ahora lo ejecuto en vivo contra el Dockerfile que está desplegado en Kubernetes.

### En vivo (en la carpeta del repo [DESPLEGADO])
```
docker run --rm -i hadolint/hadolint < server/payments/Dockerfile
```
**Tiene que verse:** nada. Ningún mensaje.
> *"Sin avisos: la receta cumple las buenas prácticas."*
>
> *"Pero una receta bien escrita puede usar ingredientes en mal estado. Eso lo revisa el tercer control, que explica mi compañera."*

---

## Parte 4: Escanear la imagen terminada (~3 min)

### La idea en simple
El control 3 abre **la caja ya armada** y revisa cada pieza que trae adentro contra una **lista mundial de fallas conocidas** (los CVE). Es como revisar si alguna pieza de tu auto está en la lista de **retiros del fabricante**.

### El código ([EQUIPO] `.github/workflows/docker-images.yml`)
```yaml
  imagenes:
    needs: [scan-codigo, scan-dockerfiles]   # solo arranca si los controles 1 y 2 pasaron
    strategy:
      matrix:
        include:                             # la MISMA tarea, 8 veces en paralelo
          - { service: auth,     context: services/auth }
          - { service: events,   context: services/events }
          - { service: orders,   context: services/orders }
          # ... payments, tickets, notifications, checkin, web
    steps:
      - name: Construir imagen (sin publicar)
        uses: docker/build-push-action@v7
        with:
          load: true          # la deja en la máquina del robot
          push: false         # todavía NO la sube al registry

      - name: trivy (vulnerabilidades HIGH y CRITICAL; falla si hay alguna)
        run: |
          docker run ... aquasec/trivy:latest image --severity HIGH,CRITICAL --exit-code 1 ... "$LOCAL"

      - name: grype (segunda opinión)
        run: docker run ... anchore/grype:latest "docker:$LOCAL" --fail-on high --only-fixed ...

      - name: dockle (buenas prácticas de la imagen)
        run: docker run ... goodwithtech/dockle:latest --exit-code 1 --exit-level warn ... "$LOCAL"

      - name: SBOM (inventario de dependencias)
        run: docker run ... aquasec/trivy:latest image --format cyclonedx ... "$LOCAL"

      - name: Publicar la imagen escaneada     # solo llega acá si TODO pasó
        run: |
          docker tag "$LOCAL" "$tag"
          docker push "$tag"
```

| Pieza | Qué hace, en simple |
|---|---|
| `needs:` | "No empieces hasta que los controles 1 y 2 terminen bien". |
| `matrix` | Escribimos la tarea **una vez** y GitHub la ejecuta **8 veces a la vez**, una por servicio. |
| `push: false` | Construye la imagen pero **todavía no la publica**. Primero se revisa. |
| **trivy** | Revisa cada pieza de la imagen contra la lista de fallas conocidas. `--severity HIGH,CRITICAL` mira solo las graves. `--exit-code 1` hace que **frene todo** si encuentra alguna. |
| **grype** | **Segunda opinión**, con otra lista de fallas. Como ir a otro médico. |
| **dockle** | Revisa que la caja esté bien armada: usuario sin privilegios, sin contraseñas adentro. |
| **SBOM** | La **lista de ingredientes** de la imagen. Si mañana sale una falla nueva, sabemos al instante si nos afecta. |
| `docker push` al final | Se publica **la misma imagen que se revisó**, no otra. |

### Qué decir en el video
> El tercer control revisa **la imagen ya armada**.
>
> *(`needs`.)* Solo empieza si los controles anteriores pasaron. *(`matrix`.)* Escribimos la tarea una vez y GitHub la ejecuta **8 veces en paralelo**, una por microservicio.
>
> *(`push: false`.)* Primero construye la imagen **sin publicarla**.
>
> *(trivy.)* **Trivy** revisa cada librería y cada paquete de la imagen contra una **lista mundial de fallas conocidas**, los CVE. Si encuentra una grave, *(señalar `--exit-code 1`)* **frena todo**.
>
> *(grype y dockle.)* **Grype** da una segunda opinión y **dockle** revisa que la imagen esté bien armada.
>
> *(SBOM.)* El **SBOM** es la lista de ingredientes: si mañana se descubre una falla, sabemos al instante si nos afecta.
>
> *(Publicar.)* Solo si **todo** pasó se publica, y se publica **la misma imagen que se revisó**.
>
> Ahora lo pruebo en vivo con la imagen que está funcionando en nuestro clúster.

### En vivo (tarda unos 30 segundos)
```
docker run --rm -v //var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity HIGH,CRITICAL entradasya/payments:1.0
```
**Tiene que verse** (probado el 20-12):
```
entradasya/payments:1.0 (debian 12.15)   debian     10
app/server                               gobinary    0
Total: 10 (HIGH: 9, CRITICAL: 1)
```
> *"Miren esto. **Nuestro código, el binario de Go, tiene cero fallas.** Pero el Linux base, `debian-slim`, trae **10**, una crítica, y todavía no tienen parche."*
>
> *"Con nuestro pipeline, **esta imagen no se habría publicado**. ¿La solución? Como el binario de Go no necesita nada del sistema, puede correr en una imagen **distroless**, que no trae Linux ni esos paquetes. Esto demuestra algo importante: **una imagen chica no es lo mismo que una imagen segura**."*
>
> *"Ya tenemos imágenes revisadas. Mi compañero explica cómo Kubernetes las pone a funcionar."*

### (Opcional) Solo si antes se configura cosign: ~1 minuto más
**La idea en simple:** es un **sello de garantía**, como el sello de una caja de remedios. Si alguien cambia lo que hay adentro, el sello no coincide.
```
cosign verify --key cosign.pub acrentradasyacapa8.azurecr.io/entradasya/payments@sha256:...
→ The signatures were verified against the specified public key     ✅ es la nuestra

cosign verify --key cosign.pub acrentradasyacapa8.azurecr.io/entradasya/demo-firma:1.0
→ Error: no matching signatures                                       ❌ alguien la cambió
```
> *"Además, **firmamos** cada imagen con cosign. Si alguien roba el acceso al registry y cambia la imagen, la firma no coincide y lo detectamos."*

---

## Parte 5: Manifiestos de Kubernetes, las instrucciones para el jefe (~3 min)

### La idea en simple
Kubernetes es **el jefe de una cocina**. Nosotros no le decimos *"enciende esto en esta máquina"*. Le escribimos **lo que queremos** ("quiero 1 copia de orders, siempre funcionando") y él se encarga de cumplirlo. Esas instrucciones son los archivos **YAML**, que se llaman manifiestos.

### El código: el Service, el "número de teléfono" ([DESPLEGADO] `k8s/orders.yaml`, líneas 1-13)
```yaml
apiVersion: v1
kind: Service                  # es un Service: un nombre fijo para encontrar a orders
metadata:
  name: orders                 # el nombre: otros servicios lo llaman http://orders:8003
  namespace: entradasya        # vive en nuestra "carpeta" del clúster
spec:
  type: ClusterIP              # SOLO se puede llamar desde dentro del clúster
  ports:
  - name: http
    port: 8003                 # puerto del Service
    targetPort: 8003           # puerto del contenedor
  selector:
    app: entradasya-orders     # "mando las llamadas a los pods con esta etiqueta"
```

### El código: el Deployment, "quiero 1 copia funcionando" (líneas 17-39)
```yaml
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 1                          # cuántas copias quiero
  selector:
    matchLabels:
      app: entradasya-orders
  template:                            # el molde de cada pod
    metadata:
      labels:
        app: entradasya-orders         # la ETIQUETA: tiene que coincidir con el selector del Service
    spec:
      containers:
      - name: orders
        image: entradasya/orders:k8s-local   # qué imagen usar (en Azure se cambia por la del ACR)
        ports:
        - containerPort: 8003
        envFrom:
        - secretRef:
            name: orders-config        # las contraseñas vienen de un Secret, NO están escritas acá
```

> **Lo más importante:** el `selector` del Service y el `label` del pod **tienen que ser iguales**. Si no coinciden, el teléfono suena y nadie atiende.

### El código: las 3 sondas de salud (líneas 40-62)
```yaml
        startupProbe:              # 1) "¿Ya terminaste de arrancar?"
          httpGet:
            path: /health
            port: 8003
          periodSeconds: 5         #    pregunta cada 5 segundos
          failureThreshold: 30     #    hasta 30 veces = 150 segundos de paciencia

        readinessProbe:            # 2) "¿Estás listo para atender?"
          httpGet:
            path: /health
            port: 8003
          periodSeconds: 10        #    si dice que no, NO le mandan clientes

        livenessProbe:             # 3) "¿Sigues vivo?"
          httpGet:
            path: /health
            port: 8003
          failureThreshold: 6      #    si no responde 6 veces seguidas, lo REINICIAN
```

| Sonda | Ejemplo de la vida real |
|---|---|
| **startup** | Un empleado nuevo: le das tiempo para que se acomode antes de exigirle. |
| **readiness** | El cartel de "abierto / cerrado" de una tienda: si está cerrado, no entran clientes. |
| **liveness** | Tomar el pulso: si no hay pulso, se reanima (se reinicia). |

### El código: recursos (líneas 63-68)
```yaml
        resources:
          requests:
            cpu: 50m          # "resérvame como mínimo 5 % de un procesador"
            memory: 64Mi      # "y 64 MB de memoria"
          limits:
            memory: 512Mi     # "nunca me dejes pasar de 512 MB"
```
Así **un servicio no se come toda la máquina** y deja sin recursos a los demás.

### El código: la base de datos es diferente ([DESPLEGADO] `k8s/postgres.yaml`)
```yaml
kind: StatefulSet            # NO es un Deployment: es un StatefulSet, porque GUARDA datos
...
      initContainers:        # un contenedor que corre ANTES que Postgres
      - name: permissions
        image: busybox:1.37
        command: [sh, -c, "mkdir -p /data && chown 999:999 /data"]   # le da el disco al usuario de Postgres
```
| | Deployment | StatefulSet |
|---|---|---|
| Para qué | Programas que **no guardan nada**: los microservicios | Programas que **guardan datos**: la base de datos |
| Si se reinicia | Puede nacer con otro nombre y sin disco | Mantiene **su nombre** (`postgres-0`) y **su disco** |

### El código: Kustomize, los "parches" para Azure ([DESPLEGADO] `deploy/aks/kustomization.yaml`)
```yaml
resources:
- ../../k8s                  # usa los MISMOS archivos de antes...

images:                      # ...pero cambia de dónde salen las imágenes
- name: entradasya/orders
  newName: ACR_LOGIN_SERVER/entradasya/orders     # → del registry de Azure
  newTag: "1.0"

patches:
- target:
    kind: Service
    name: client             # al Service del frontend...
  patch: |-
    - op: replace
      path: /spec/type
      value: LoadBalancer    # ...lo convierte en LoadBalancer: le da una IP PÚBLICA
```
**La idea:** no copiamos los archivos para Azure. Ponemos **parches** encima, como una calcomanía que tapa solo lo que cambia.

### Qué decir en el video
> Kubernetes es como **el jefe de una cocina**. No le decimos qué hacer paso a paso: le escribimos **lo que queremos** y él lo cumple.
>
> *(Service.)* El **Service** es como un **número de teléfono fijo**. Los otros servicios llaman a `http://orders:8003` sin saber dónde está el pod. *(Señalar `ClusterIP`.)* Es **ClusterIP**: solo se puede llamar desde dentro del clúster. Desde Internet, no.
>
> *(Deployment.)* El **Deployment** dice "quiero **1 copia** de orders siempre funcionando". *(Señalar `labels` y `selector`.)* La etiqueta del pod **tiene que ser igual** al selector del Service. Si no, el teléfono suena y nadie atiende.
>
> *(`envFrom`.)* Las contraseñas **no están escritas en el archivo**: vienen de un **Secret**.
>
> *(Probes.)* Tres sondas de salud:
> - la **startup** le da tiempo para arrancar, como a un empleado nuevo;
> - la **readiness** es el cartel de "abierto o cerrado";
> - la **liveness** le toma el pulso y, si no responde, lo reinicia.
>
> *(resources.)* Y le ponemos un límite de memoria, para que **un servicio no se coma toda la máquina**.
>
> *(postgres.yaml.)* La base de datos es distinta: es un **StatefulSet**, porque **guarda datos**. Siempre se llama `postgres-0` y siempre tiene **su mismo disco**.
>
> *(kustomization.yaml.)* Para Azure no copiamos los archivos: usamos **Kustomize**, que les pone **parches** encima. Cambia las imágenes por las de nuestro registry y convierte el frontend en **LoadBalancer**, el único con IP pública.

### En vivo
```
kubectl get all -n entradasya
```
**Tiene que verse:** 10 pods con `1/1 Running`, los Deployments, `statefulset.apps/postgres` y los Services. Todos son `ClusterIP` menos `client`, que es `LoadBalancer` con IP pública.
> *"Todo interno, menos la puerta de entrada: el frontend."*
>
> *"Para terminar, mi compañero muestra cómo se despliega todo esto y qué pasa cuando algo falla."*

---

## Parte 6: Desplegar y operar (~3 min)

### La idea en simple
Desplegar a mano son **muchos pasos**: construir 8 imágenes, subirlas, crear contraseñas, crear los Secrets, aplicar los YAML, esperar... Si uno se olvida un paso, algo falla. Por eso escribimos un **script** que hace todo con **un solo comando**.

### El código: subir las imágenes ([DESPLEGADO] `scripts/k8s-aks.py`, líneas 137-145)
```python
def push(acr):
    run('az', 'acr', 'login', '--name', acr)              # 1) inicia sesión en nuestro registry de Azure
    for name in PORTS:                                     # 2) para cada uno de los 8 servicios:
        local = f'entradasya/{name}:{TAG}'                 #    nombre local:   entradasya/orders:1.0
        remote = f'{login_server(acr)}/entradasya/{name}:{TAG}'   # nombre en Azure: acrentradasyacapa8.azurecr.io/entradasya/orders:1.0
        run('docker', 'build', '-t', local, str(folder(name)))   # 3) construye la imagen
        run('docker', 'tag', local, remote)                       # 4) le pone la "dirección" de Azure
        run('docker', 'push', remote)                             # 5) la sube
```
> En el script real, `run('az', ...)` está escrito como `run(tool('az'), ...)`: `tool()` busca dónde está instalado cada programa. Acá lo simplificamos para que se lea mejor.

### El código: contraseñas al azar (líneas 71-75)
```python
values = {'JWT_SECRET': secrets.token_urlsafe(48),          # clave para firmar los logins
          'SERVICE_KEY': secrets.token_urlsafe(32),         # clave para que los servicios se hablen entre sí
          'POSTGRES_PASSWORD': secrets.token_urlsafe(32)}   # contraseña del administrador de la base
for component in DATABASES:
    values[f'DB_PASSWORD_{component.upper()}'] = secrets.token_urlsafe(24)   # una contraseña distinta por cada base
```
- `secrets.token_urlsafe` genera texto **al azar, imposible de adivinar**, por ejemplo `kV8M3zQKxHgXb7t2Q7A2fO...`.
- Se guardan **solo en la PC que despliega** y en Kubernetes. **Nunca se suben a GitHub.**

### El código: cómo se encuentran los servicios (líneas 93-94 y 99-101)
```python
env[f'{dependency.upper()}_URL'] = f'http://{dependency}:{PORTS[dependency]}'
#   resultado →  EVENTS_URL = http://events:8002     (el "número de teléfono" del Service)

env['DATABASE_URL'] = f'postgresql://entradasya_{component}:{password}@postgres:5432/{component}_db'
#   resultado →  cada servicio tiene SU base y SU usuario: orders → orders_db
```

### Qué decir en el video
> Desplegar a mano son muchos pasos, y si uno se olvida algo, falla. Por eso hicimos un **script que hace todo con un comando**.
>
> *(push.)* Primero inicia sesión en nuestro **registry de Azure**. Después, para cada uno de los 8 servicios: **construye** la imagen, le pone la **dirección** del registry y la **sube**. Kubernetes no compila nada: solo descarga imágenes ya listas.
>
> *(Contraseñas.)* Las contraseñas se generan **al azar**, son imposibles de adivinar y **nunca se suben a GitHub**. Además, **cada servicio tiene su propia base de datos y su propia contraseña**: si alguien entra a uno, no puede leer los datos de los otros.
>
> *(URLs.)* Los servicios se encuentran por nombre: orders llama a `http://events:8002`. Es el "número de teléfono" que explicó mi compañero.
>
> Ahora lo más interesante: **¿qué pasa si algo falla?**

### En vivo
**Terminal 1** (dejarla abierta mirando):
```
kubectl get pods -n entradasya -w
```
**Terminal 2:**
```
kubectl delete pod -l app=entradasya-events -n entradasya
```
**Tiene que verse en la terminal 1:** el pod de events pasa a `Terminating` y aparece **uno nuevo** que pasa a `Running`, solo.
> *"Borré el servicio de eventos **a propósito**, y Kubernetes **creó otro solo**, en segundos, porque le pedimos 1 copia siempre. Nadie tuvo que hacer nada."*

```
kubectl scale deploy events --replicas=3 -n entradasya
kubectl get pods -n entradasya
```
**Tiene que verse:** **3 pods** de events en `Running`.
> *"Y si llega mucha gente, con un comando tenemos **3 copias**, y el Service reparte el trabajo entre las tres."*

```
kubectl scale deploy events --replicas=1 -n entradasya
```
(Volver a 1 copia para no gastar.)

**Navegador:** abrir http://20.69.213.109 y mostrar que la app sigue funcionando.

### Cierre (leerlo tal cual)
> *"Recorrimos el camino completo:*
> - *recetas de Docker que pasaron de **1,6 GB a 138 MB**;*
> - *un **robot por servicio** que despliega solo;*
> - ***controles de seguridad** que frenan imágenes con fallas, y que encontraron una de verdad;*
> - *y **Kubernetes**, que mantiene todo funcionando, con un solo punto público, contraseñas fuera del código y servicios que se reviven solos.*
>
> *Gracias, ingeniero."*

---

## Checklist antes de grabar

- [ ] Clúster encendido y app funcionando en http://20.69.213.109.
- [ ] Docker Desktop abierto.
- [ ] Imágenes de los escáneres ya descargadas, para que no tarde en vivo:
  ```
  docker pull hadolint/hadolint
  docker pull aquasec/trivy:latest
  ```
- [ ] Los 2 repos abiertos en VS Code: [DESPLEGADO] y [EQUIPO] en la rama `docker/optimizar-imagenes`.
- [ ] Dos terminales con `kubectl` conectado.
- [ ] Ensayar una vez cada comando en vivo.
- [ ] Después de grabar: `az group delete -n rg-entradasya-aks --yes`.
