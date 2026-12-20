# Guion B del video: cada integrante explica código

Es una alternativa al [guion A](GUION-VIDEO.md).

**Cómo funciona:**
- Cada integrante abre **código real del repo** en VS Code, lo explica y, al final, muestra en vivo que funciona (unos 20 segundos).
- La parte 6 cubre el código de Kubernetes, para que el video también cumpla la consigna del ingeniero.

**Reglas:**
- 6 partes de **unos 3 minutos** cada una.
- Cada uno habla **una sola vez y en orden**.

**Antes de grabar:**
- Abrir el repo en VS Code.
- Abrir la app en http://20.69.213.109.
- Tener una terminal con `kubectl` conectado.

Las líneas indicadas son del commit `9692a77`. Conviene marcarlas antes: así se seleccionan rápido mientras se habla.

| # | Parte | Código que explica | Demo en vivo al final |
|---|---|---|---|
| 1 | Frontend y login | `vite.config.ts` (proxy) y `auth` (bcrypt y JWT) | Iniciar sesión |
| 2 | La compra (.NET) | `OrderService.cs`: orquesta 4 servicios | Comprar con 4242 |
| 3 | Sin sobreventa (Python) | `events`: reserva con un UPDATE atómico | Ver que bajó el cupo |
| 4 | Pagos y puerta (Go) | `payments` y `checkin`: `ON CONFLICT` | Pago 0000 rechazado y QR usado dos veces |
| 5 | Entradas y correo | `tickets` (QR y PDF) y `notifications` | Descargar el PDF y ver Mailpit |
| 6 | Kubernetes como código | Manifiestos, Kustomize y el script de despliegue | `kubectl get pods,svc` y cierre |

**Orden de las demos:** van en el orden del flujo de la app. Cada parte continúa la anterior. La sesión se inicia en la 1, se compra en la 2, se usa esa compra en la 3, y así hasta la 5.

---

## Parte 1: Frontend y login (~3 min)

**Código que se abre:**
1. `client/vite.config.ts`, líneas 6-12 y 21-35: el proxy.
2. `server/auth/src/application/auth-service.ts`, líneas 14-21: el login.
3. `server/auth/src/infrastructure/security.ts`, líneas 6-7: bcrypt y JWT.

**Qué decir:**

> Buenas noches, ingeniero. Somos Capa 8 y presentamos **EntradasYa**, una plataforma de venta de entradas hecha con **8 microservicios en 5 lenguajes**, desplegada en Kubernetes en Azure. Cada uno de nosotros va a explicar una parte del código.
>
> Empiezo por el frontend. *(vite.config.ts.)* El frontend es React, y este archivo resuelve un problema importante. El navegador **no puede hablar directo** con los microservicios, porque en Kubernetes son internos. Por eso armamos un **proxy**: cada ruta `/api/auth`, `/api/orders`, etc. se reenvía a la URL interna del servicio. *(Señalar la línea 35, `preview: { proxy }`.)* En el clúster esas URLs son `http://orders:8003`: es el **DNS interno** de Kubernetes.
>
> *(auth-service.ts.)* Este es el login del servicio **auth**, en Node con TypeScript. Primero busca al usuario por correo. *(Señalar las líneas 16-18.)* Acá hay un detalle de seguridad: **si el usuario no existe, igual se ejecuta bcrypt** contra un hash falso. ¿Por qué? Si respondiéramos rápido cuando el correo no existe, un atacante podría medir el tiempo de respuesta y adivinar qué correos están registrados.
>
> *(security.ts.)* Las contraseñas se guardan con **bcrypt, con costo 12**: nunca en texto plano. Si el login es correcto, se firma un **token JWT** que dura **8 horas** e incluye el rol: cliente, organizador o portero. Los demás servicios validan ese token sin consultar a auth.
>
> *(Demo: iniciar sesión como cliente.)* Acá inicio sesión como cliente y el token queda guardado en el navegador.
>
> Con la sesión iniciada, mi compañero va a explicar qué pasa cuando compramos.

---

## Parte 2: La compra, el orquestador en .NET (~3 min)

**Código que se abre:**
1. `server/orders/Program.cs`, líneas 75-82: el endpoint y la `Idempotency-Key`.
2. `server/orders/Application/OrderService.cs`, líneas 8-27 (`Purchase`) y 29-100 (`Resume`).
3. `server/orders/Infrastructure/HttpCommerceGateway.cs`, líneas 11-14 y 38-44.

**Qué decir:**

> El servicio **orders**, en .NET 10, es el **orquestador**: coordina a los demás servicios para completar una compra.
>
> *(Program.cs.)* El endpoint `POST /api/orders` exige dos cosas: un **token de rol cliente** y un encabezado **Idempotency-Key**. Esa clave es un identificador único por compra. Si el usuario hace doble clic o se corta la conexión y reintenta, **no se cobra dos veces**. *(OrderService, líneas 16-25.)* Guardamos un hash de los datos de la compra. Si llega la misma clave con datos distintos, respondemos 409 Conflict.
>
> *(Resume, líneas 36-99.)* Este método es el corazón de la compra. Son cuatro pasos y **cada uno se guarda en la base antes de seguir**:
> 1. **Reservar** el cupo en events.
> 2. **Cobrar** en payments. Si el pago se rechaza, *(líneas 63-69)* se **liberan los cupos** para que otro pueda comprarlos.
> 3. **Emitir** las entradas en tickets.
> 4. **Avisar** a notifications para que mande el correo.
>
> Como cada paso queda marcado (`Reserved`, `PaymentStatus`, `TicketsIssued`, `NotificationSent`), si un servicio falla a mitad, el reintento **continúa desde donde quedó** y no repite los pasos ya hechos.
>
> *(HttpCommerceGateway, líneas 11-14.)* Así llama a los otros servicios: la URL sale de una variable de entorno, por ejemplo `EVENTS_URL`, y en cada llamada envía un encabezado **X-Service-Key**. Las rutas `/internal` solo aceptan llamadas que traen esa clave, así que un usuario no puede llamarlas aunque llegue a ellas.
>
> *(Demo: comprar 1 entrada con 4242 4242 4242 4242.)* Compro con la tarjeta de prueba y la orden queda **pagada**.
>
> El primer paso de la compra fue reservar el cupo. Mi compañero va a explicar cómo evitamos vender más entradas de las que hay.

---

## Parte 3: Sin sobreventa, la reserva en Python (~3 min)

**Código que se abre:** `server/events/app/infrastructure/adapters/postgres.py`
- líneas 121-145: el método `reserve`;
- línea 19: la restricción `CHECK` de la tabla.

**Qué decir:**

> El servicio **events**, en Python con FastAPI, maneja los eventos, los sectores y los cupos.
>
> El problema clásico de una boletería es la **sobreventa**. Si quedan 2 entradas y 3 personas compran en el mismo segundo, ¿cuántas se venden? Si el código leyera el cupo y después lo restara, las 3 podrían leer "quedan 2" y vender de más.
>
> *(Señalar las líneas 136-137.)* La solución es este **UPDATE atómico**:
> ```sql
> UPDATE sectors SET available = available - %s
> WHERE id = %s AND available >= %s
> ```
> La resta y la verificación se hacen **en una sola operación** dentro de PostgreSQL. Si no alcanzan los cupos, no se actualiza ninguna fila y *(líneas 138-139)* respondemos **"No hay suficientes entradas"**. Es imposible vender de más, aunque lleguen mil compras al mismo tiempo.
>
> *(Línea 19.)* Además, la propia tabla tiene un `CHECK (available >= 0)`: es una segunda red de seguridad en la base de datos.
>
> *(Línea 123.)* El `pg_advisory_xact_lock` bloquea por número de orden. Si orders reintenta la misma reserva, *(líneas 124-130)* devolvemos la reserva que ya existía en vez de descontar otra vez. Esto también es **idempotencia**.
>
> Algo de arquitectura: events tiene **su propia base**, `events_db`. Ningún otro servicio puede tocar los cupos directamente: tienen que pedírselo a events por su API.
>
> *(Demo: volver al evento y mostrar que el sector tiene un cupo menos.)* El cupo disponible del sector bajó en una entrada por la compra que hizo mi compañero.
>
> Después de reservar viene el pago, y mi compañero nos explica los servicios en Go.

---

## Parte 4: Pagos y control de acceso en Go (~3 min)

**Código que se abre:**
1. `server/payments/internal/application/payments.go`, líneas 22-37.
2. `server/payments/internal/infrastructure/postgres/repository.go`, líneas 28-44.
3. `server/checkin/internal/application/checkin.go`, líneas 25-55.
4. `server/checkin/internal/infrastructure/postgres/repository.go`, líneas 15-18 y 22-31.

**Qué decir:**

> Dos servicios están escritos en **Go**: payments y checkin. Elegimos Go porque compila a un binario chico y rápido. Sus imágenes pesan unos 140 MB, contra 730 del frontend.
>
> *(payments.go.)* **payments** simula una pasarela de pago. La regla de la demo está en las líneas 31-34: **una tarjeta terminada en 0000 se rechaza** y cualquier otra se aprueba. *(Líneas 26-27.)* El monto se guarda en **centavos, como número entero**, porque los decimales de punto flotante pueden dar errores de redondeo con dinero.
>
> *(payments repository.go.)* Este `INSERT ... ON CONFLICT(order_id) DO NOTHING` garantiza **un solo pago por orden**. Si orders reintenta el cobro, no se cobra otra vez: se devuelve el pago original.
>
> *(checkin.go.)* **checkin** es lo que usa el portero en la puerta. Recibe el código del QR, *(línea 36)* le pregunta a tickets si el código existe, *(línea 43)* revisa que la entrada sea de **este** evento y la registra.
>
> *(checkin repository.go, líneas 15-18.)* Acá está el truco: la columna `ticket_id` es **UNIQUE**. *(Líneas 22-31.)* Al registrar el ingreso usamos otra vez `ON CONFLICT DO NOTHING`. Si la entrada ya se usó, PostgreSQL no inserta, y respondemos **"ya_utilizada"** junto con la hora del primer ingreso. Así, aunque dos porteros escaneen la misma entrada al mismo tiempo, **solo uno la deja pasar**.
>
> *(Demo: comprar con una tarjeta terminada en 0000 → rechazada. Entrar como portero, validar el código de la entrada dos veces → "permitido" y después "ya utilizada".)*
>
> El QR que acabamos de escanear lo genera el servicio tickets, que explica mi compañera.

---

## Parte 5: Entradas con QR y correo (~3 min)

**Código que se abre:**
1. `server/tickets/app/infrastructure/adapters/postgres.py`, líneas 33-45: la emisión y el código `EY-<uuid>`.
2. `server/tickets/app/infrastructure/adapters/pdf.py`, líneas 120-127 (el QR) y 21-39 (la escritura segura).
3. `server/notifications/src/application/confirmation-service.ts`, líneas 4 y 11-15.

**Qué decir:**

> El servicio **tickets**, en Python, genera las entradas.
>
> *(postgres.py, línea 45.)* Cada entrada recibe un código **`EY-` más un UUID aleatorio**. Es imposible de adivinar: nadie puede inventar un QR válido. *(Línea 35.)* Igual que en events, un bloqueo por número de orden evita emitir entradas duplicadas si orders reintenta.
>
> *(pdf.py, líneas 120-121.)* El QR se genera con la librería `qrcode` y el PDF con **ReportLab**. El QR solo contiene el código; los datos de la entrada quedan en el servidor.
>
> *(pdf.py, líneas 21-39.)* Un detalle: el PDF primero se escribe en un **archivo temporal** y después se renombra con `os.replace`. Si el pod se cae a mitad de la escritura, nunca queda un PDF roto. Estos archivos se guardan en `/data/tickets`, que en Kubernetes es un **disco persistente de Azure**, así que sobreviven si el pod se reinicia.
>
> *(confirmation-service.ts.)* **notifications**, en Node, manda el correo de confirmación. *(Línea 4.)* La función `escape` limpia el nombre del usuario y del evento antes de meterlos en el HTML, para evitar **inyección de HTML**. *(Líneas 11-12.)* Además, solo acepta enlaces que apunten a nuestro propio sitio, así nadie puede usar el servicio para mandar correos con enlaces falsos.
>
> *(Demo: abrir la compra y descargar el PDF con el QR. En la terminal, `kubectl port-forward svc/mailpit 8025:8025 -n entradasya`; abrir http://localhost:8025 y mostrar el correo.)* Este es el correo que llegó. Usamos Mailpit, un servidor de correo de prueba que corre dentro del clúster, sin salida a Internet.
>
> Todo este código corre en Kubernetes. Para cerrar, mi compañero muestra el código de la infraestructura.

---

## Parte 6: Kubernetes como código (~3 min)

**Código que se abre:**
1. `k8s/orders.yaml`: el Service, el Deployment, `envFrom` con el Secret y las tres probes.
2. `deploy/aks/kustomization.yaml`: líneas 13-37 (imágenes del ACR) y 40-53 (LoadBalancer).
3. `scripts/k8s-aks.py`: líneas 71-75 (contraseñas al azar) y 93-94 (URLs internas).

**Terminal:**
```
kubectl get nodes
kubectl get pods,svc -n entradasya
```

**Qué decir:**

> Toda la infraestructura también es código.
>
> *(orders.yaml.)* Cada microservicio tiene un **Deployment**, que define qué imagen correr y cuántas réplicas, y un **Service**, que le da un nombre fijo en la red. El **selector** del Service coincide con el **label** del pod. Tiene **tres probes**:
> - la **startup** le da tiempo para arrancar;
> - la **readiness** le corta el tráfico si no está listo;
> - la **liveness** lo reinicia si se cuelga.
>
> Y `envFrom` carga la configuración desde un **Secret**, no desde el YAML.
>
> *(kustomization.yaml.)* Para Azure usamos **Kustomize**: reutiliza los mismos manifiestos y solo cambia lo que hace falta.
> - Las imágenes apuntan a nuestro **Azure Container Registry**.
> - El client pasa a ser **LoadBalancer en el puerto 80**: es el único servicio expuesto a Internet.
> - PostgreSQL y los PDF usan **discos administrados de Azure**.
>
> *(k8s-aks.py.)* Este script despliega todo con un comando. *(Líneas 71-75.)* Las contraseñas de las bases y las claves JWT se generan **al azar con `secrets.token_urlsafe`** y nunca se suben a GitHub. *(Líneas 93-94.)* Las URLs entre servicios se arman con el nombre del Service: así es como orders encuentra a `http://events:8002` dentro del clúster, que es justamente lo que usa el proxy que explicó mi primer compañero.
>
> *(Terminal.)* Este es el resultado:
> - **2 nodos** en AKS;
> - **10 pods en Running**;
> - **todos los Services en ClusterIP menos el client**, que tiene la IP pública con la que hicimos toda la demo.
>
> **Cierre:** vimos 8 servicios en 5 lenguajes, cada uno con su base de datos, protegidos contra cobros dobles, sobreventa y reingreso, y desplegados en Kubernetes con un solo punto de entrada público. El código y la documentación están en nuestro repositorio de GitHub. Gracias, ingeniero.

---

## Guion A o guion B

| | Guion A ([07](GUION-VIDEO.md)) | Guion B (este) |
|---|---|---|
| Enfoque | Infraestructura: Docker, Azure, Kubernetes | Código de la app y, al final, Kubernetes |
| Ventaja | Cubre más a fondo lo que pidió el ingeniero (clúster y servicios) | Cada integrante demuestra que entiende el código |
| Riesgo | Menos código de la app | Menos tiempo para mostrar el portal de Azure |

**Mezcla posible:** usar las partes 1 a 5 de este guion y reemplazar la 6 por las partes 3 y 5 del guion A (portal de Azure y autorreparación). Eso suma 7 partes, así que un integrante tendría que tomar dos.
