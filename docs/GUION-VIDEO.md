# Guion del video: proyecto final (Capa 8)

Duración: **unos 18 minutos**, en 6 partes de **unos 3 minutos** cada una.

Reglas que pidió el docente:
- **Cada integrante muestra algo técnico en pantalla.** Nadie solo presenta.
- **Cada uno habla una sola vez y en orden.** Cada parte termina con la frase que le da paso a la siguiente persona.

| # | Parte | Qué muestra |
|---|---|---|
| 1 | La app y su arquitectura | Diagrama de Archify: los 8 componentes y una base por servicio |
| 2 | Imágenes y registry | Dockerfiles multi-stage y sin root, tamaños, ACR |
| 3 | El clúster en Azure | Portal: grupo de recursos, AKS, nodos y `kubectl get nodes` |
| 4 | Los manifiestos | Deployment, Service, probes, resources, Secrets y Kustomize |
| 5 | Red, seguridad y autorreparación | ClusterIP vs LoadBalancer, StatefulSet y PVC, borrar un pod en vivo |
| 6 | Demo en vivo y cierre | Compra, PDF con QR, pago rechazado, check-in doble, correo en Mailpit |

**Antes de grabar:**
- Abrir `docs/arquitectura/entradasya-aks.html` en el navegador.
- Iniciar sesión en el portal de Azure.
- Tener una terminal con `kubectl` conectada.
- Tener la app abierta en http://20.69.213.109.

Las terminales de las partes 3, 4 y 5 necesitan `kubectl` conectado al clúster (`az aks get-credentials`).

---

## Parte 1: La app y su arquitectura (~3 min)

**En pantalla:** el diagrama `docs/arquitectura/entradasya-aks.html`. Se puede hacer clic en cada caja para resaltar sus conexiones.

**Qué decir:**

> Buenas noches, ingeniero. Somos el grupo Capa 8 y presentamos **EntradasYa**, una plataforma para vender entradas a eventos, desplegada en Kubernetes sobre Azure.
>
> Este diagrama lo generamos con **Archify**, una herramienta que lee el repositorio y dibuja la arquitectura a partir del código real. Cada caja tiene una referencia al archivo de donde sale.
>
> La app tiene **8 componentes** y es **políglota**: cada servicio usa el lenguaje que mejor le sirve.
> - **auth**, en Node, hace el login y emite tokens JWT.
> - **events**, en Python con FastAPI, maneja los eventos y los cupos.
> - **orders**, en .NET, orquesta la compra.
> - **payments**, en Go, simula el pago.
> - **tickets**, en FastAPI, genera el PDF con el QR.
> - **notifications**, en Node, envía los correos.
> - **checkin**, en Go, valida el QR en la puerta.
> - **client** es el frontend en React.
>
> *(Señalar la flecha verde.)* El camino principal es la compra. El usuario entra al client, el client llama a **orders**, y orders reserva el cupo en events, cobra en payments, pide la entrada a tickets y avisa a notifications.
>
> Algo importante: aplicamos **una base de datos por servicio**. Hay un solo PostgreSQL, pero adentro tiene 6 bases separadas, cada una con su propio usuario. Así un servicio no puede leer los datos de otro.
>
> Ahora mi compañero nos va a mostrar cómo empaquetamos cada servicio en una imagen.

---

## Parte 2: Imágenes y registry (~3 min)

**En pantalla:**
1. Abrir `server/payments/Dockerfile` (Go, multi-stage) y `server/orders/Dockerfile` (.NET).
2. En la terminal:
   ```
   docker images | findstr entradasya
   az acr repository list -n acrentradasyacapa8 -o table
   az acr repository show-tags -n acrentradasyacapa8 --repository entradasya/orders -o table
   ```
3. En el portal: **acrentradasyacapa8 → Repositorios**.

**Qué decir:**

> Kubernetes no compila código: solo ejecuta **imágenes publicadas en un registry**. Así que el primer paso fue tener un Dockerfile por servicio.
>
> *(Mostrar el Dockerfile de payments.)* Este es el de payments, en Go. Es **multi-stage**: en la primera etapa usamos la imagen de Go para compilar. En la segunda solo copiamos el binario a una imagen Debian slim. El compilador no viaja a producción.
>
> *(Señalar `USER 10001`.)* Además, **ningún contenedor corre como root**. Si alguien encuentra una vulnerabilidad, no tiene permisos de administrador dentro del contenedor.
>
> *(Mostrar `docker images`.)* Se nota la diferencia de tamaños: payments y checkin, en Go, pesan unos **140 MB**, mientras que client, que trae Node y las dependencias de React, pesa unos **730 MB**.
>
> *(Mostrar el ACR.)* Las 8 imágenes las subimos a **Azure Container Registry**, nuestro registry privado en Azure, con la etiqueta **1.0**. Usamos ACR porque el clúster tiene permiso directo para bajar las imágenes y no hace falta guardar contraseñas en Kubernetes.
>
> Con las imágenes listas, mi compañero nos muestra el clúster donde corren.

---

## Parte 3: El clúster en Azure (~3 min)

**En pantalla:**
1. Portal → **Grupos de recursos → rg-entradasya-aks**: muestra el AKS y el ACR.
2. Abrir **aks-entradasya → Información general**: Kubernetes 1.36, tier Free.
3. **Grupos de nodos (Node pools)**: 2 nodos Standard_D2als_v7.
4. Botón **Conectar**: muestra los comandos.
5. En la terminal:
   ```
   az aks get-credentials -g rg-entradasya-aks -n aks-entradasya
   kubectl get nodes -o wide
   ```

**Qué decir:**

> Creamos un clúster administrado: **Azure Kubernetes Service**.
>
> *(Grupo de recursos.)* Todo está en un solo grupo de recursos, `rg-entradasya-aks`, con el clúster y el registry. Cuando terminemos, borramos el grupo y se borra todo de una vez, para no seguir pagando.
>
> *(Información general.)* Usamos el **tier Free**: Azure no cobra el control plane, que es el cerebro de Kubernetes. Solo pagamos las máquinas de los nodos.
>
> *(Grupos de nodos.)* Tenemos **2 nodos** de 2 vCPU y 4 GB cada uno. Un problema real que tuvimos fue la **cuota**: la suscripción tiene un límite de 4 vCPU por región, y en East US ya estaba llena. Tuvimos que crear el clúster en **East US 2** y elegir un tamaño de VM disponible ahí.
>
> *(Conectar y terminal.)* Con `az aks get-credentials`, Azure nos da las credenciales para manejar el clúster desde nuestra PC. Con `kubectl get nodes` vemos los dos nodos en estado **Ready**.
>
> Ahora mi compañero nos muestra cómo le dijimos a Kubernetes qué ejecutar.

---

## Parte 4: Los manifiestos (~3 min)

**En pantalla:**
1. Abrir `k8s/orders.yaml` en VS Code.
2. Abrir `deploy/aks/kustomization.yaml`.
3. En la terminal:
   ```
   kubectl get deploy,statefulset -n entradasya
   kubectl describe deploy orders -n entradasya
   kubectl get secrets -n entradasya
   ```

**Qué decir:**

> Cada microservicio tiene un archivo YAML con **dos recursos**: un **Deployment** y un **Service**.
>
> *(Orders: el Deployment.)* El Deployment dice qué imagen correr, en qué puerto y cuántas réplicas.
>
> *(Señalar `selector` y `labels`.)* Así se conecta el Service con sus pods: el **selector** del Service tiene que coincidir con el **label** del pod, en este caso `app: entradasya-orders`.
>
> *(Señalar las probes.)* Tenemos **tres sondas de salud**:
> - La **startupProbe** le da al servicio hasta dos minutos y medio para arrancar. Mientras arranca, Kubernetes no lo da por muerto.
> - La **readinessProbe** pregunta a `/health` si el servicio está listo. Mientras no responda, Kubernetes no le manda tráfico.
> - La **livenessProbe** revisa que siga vivo. Si se cuelga, Kubernetes lo reinicia.
>
> *(Señalar `resources`.)* Con **requests y limits** reservamos un mínimo de CPU y memoria y ponemos un techo, para que un servicio no se coma el nodo entero.
>
> *(Señalar `envFrom: secretRef`.)* Las contraseñas **no están en el YAML**. Cada servicio lee su configuración desde un **Secret** de Kubernetes, por ejemplo `orders-config`. Las contraseñas se generaron al azar al desplegar y no se subieron a GitHub.
>
> *(kustomization.yaml.)* Para Azure no copiamos los manifiestos. Usamos **Kustomize**, que toma los mismos archivos y aplica solo las diferencias: cambia las imágenes por las del ACR, convierte el frontend en LoadBalancer y pasa el almacenamiento a discos de Azure. Todo se despliega con un solo `kubectl apply`.
>
> Mi compañera nos va a mostrar cómo quedó la red y qué pasa cuando algo falla.

---

## Parte 5: Red, seguridad y autorreparación (~3 min)

**En pantalla (terminal):**
```
kubectl get svc -n entradasya
kubectl get pvc -n entradasya
kubectl get pods -n entradasya -w        # dejar abierto en una segunda terminal
kubectl delete pod -l app=entradasya-events -n entradasya
kubectl scale deploy events --replicas=3 -n entradasya
kubectl get pods -n entradasya
kubectl scale deploy events --replicas=1 -n entradasya
```
Opcional: en el portal, **aks-entradasya → Servicios e ingresos**.

**Qué decir:**

> *(`get svc`.)* Esta es la regla de seguridad más importante: **todos los servicios son ClusterIP** menos uno. ClusterIP significa que solo se pueden alcanzar desde dentro del clúster. Las APIs, la base de datos y el servidor de correo no tienen IP pública.
>
> El único **LoadBalancer** es el **client**. Tiene la **EXTERNAL-IP** 20.69.213.109 en el puerto 80. Cada servicio expuesto es una puerta más para un atacante, así que dejamos abierta solo la del frontend.
>
> ¿Cómo llega el navegador a las APIs si son internas? A través del frontend. El client tiene un proxy: cuando el navegador pide `/api/orders`, el client lo reenvía por dentro del clúster a `http://orders:8003`, usando el DNS interno de Kubernetes.
>
> *(`get pvc`.)* PostgreSQL corre como **StatefulSet**, porque guarda estado, con un **disco administrado de Azure de 2 GB**. Los PDF de las entradas también tienen su propio disco. Si el pod se reinicia, los datos siguen ahí.
>
> *(Borrar el pod de events.)* Ahora voy a **borrar un pod a propósito**. *(Mirar la terminal con `-w`.)* Kubernetes detecta que falta una réplica y crea otra sola, en segundos. Esto es lo que se dice de tratar los contenedores como **ganado y no como mascotas**: no los arreglamos a mano, se reemplazan.
>
> *(Escalar.)* Y si llega mucha gente, con un comando escalamos events a **3 réplicas**, y el Service reparte el tráfico entre las tres. *(Volver a 1.)*
>
> Para cerrar, mi compañero nos muestra la app funcionando desde Internet.

---

## Parte 6: Demo en vivo y cierre (~3 min)

**En pantalla:**
1. El navegador en **http://20.69.213.109**.
2. Iniciar sesión como `cliente@entradasya.test` / `Cliente123!`.
3. Elegir un evento y comprar con la tarjeta `4242 4242 4242 4242`.
4. Ver la entrada y **descargar el PDF con el QR**.
5. Hacer otra compra con una tarjeta terminada en `0000`: se rechaza.
6. Cerrar sesión, entrar como `portero@entradasya.test` / `Portero123!` y validar el código de la entrada **dos veces**.
7. En la terminal, para ver el correo enviado:
   ```
   kubectl port-forward svc/mailpit 8025:8025 -n entradasya
   ```
   Abrir http://localhost:8025.

**Qué decir:**

> Esta es la app real, en la IP pública del LoadBalancer, sin puerto en la URL.
>
> *(Comprar.)* Entro como cliente y compro una entrada con la tarjeta de prueba 4242. Detrás de este clic pasan **cinco servicios**: orders reserva en events, cobra en payments, pide la entrada a tickets y avisa a notifications. Todo por la red interna del clúster.
>
> *(PDF.)* Acá está la entrada en PDF con su QR, guardada en el disco persistente.
>
> *(Tarjeta 0000.)* Si el pago falla, con la tarjeta terminada en 0000, la orden se rechaza y no se genera ninguna entrada.
>
> *(Portero.)* Ahora entro como portero. El primer escaneo es **permitido**. Si alguien intenta entrar con el mismo QR, sale **"ya utilizada"**: no se puede usar dos veces.
>
> *(Mailpit.)* El correo de confirmación llegó a Mailpit. Mailpit tampoco es público: para verlo abrimos un túnel temporal con `kubectl port-forward`.
>
> **Para cerrar:** EntradasYa quedó en un clúster AKS con imágenes en un registry privado, servicios aislados en ClusterIP, un solo punto de entrada público, secretos fuera del código, datos persistentes y autorreparación. El código y la guía están en nuestro repositorio de GitHub. Gracias, ingeniero.

---

## Después de grabar

1. Subir el video y copiar el enlace.
2. El líder sube a Moodle el archivo con la **lista de integrantes y el enlace** antes del **lunes 21-12 a las 00:00**.
3. **Borrar Azure** para que no siga cobrando:
   ```
   az group delete -n rg-entradasya-aks --yes
   ```
