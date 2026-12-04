# Práctica: Diseño y Simulación de Microservicios en Entorno Cloud (GitHub Codespaces)

- **Autor:** Erick Echea (`@ErickEchea`)
- **Repositorio:** [https://github.com/ErickEchea/practica-microservicios-cloud](https://github.com/ErickEchea/practica-microservicios-cloud)
- **Entorno utilizado:** GitHub Codespaces (terminal Linux y editor VS Code Web) + Python 3 (librería estándar `http.server` y `urllib.request`)

---

## Objetivo de la práctica

Modelar cómo se distribuyen los componentes de un sistema en servicios en la nube (**Compute**, **Storage**, **Networking** y **Serverless**) y construir un prototipo funcional de dos microservicios independientes comunicados por HTTP (REST), simulando el flujo:

```mermaid
flowchart LR
    C["Cliente (curl)"] -->|POST /tareas<br/>GET /tareas| A["Servicio de Tareas<br/>tareas_service.py (:8001)"]
    A -->|POST /notificar| B["Servicio de Notificaciones<br/>notif_service.py (:8002)"]
    C -->|GET /notificaciones| B
    A -.->|Estado en memoria<br/>(Storage en prod.)| S[("Almacenamiento<br/>de Tareas")]
    B -.->|Historial en memoria<br/>(Storage en prod.)| N[("Registro de<br/>Notificaciones")]
```

---

## Parte 1: Mapa de servicios en la nube

Para el sistema de **Gestión de Tareas y Notificaciones**, la siguiente tabla asigna cada necesidad a su categoría en la nube, ejemplos de servicios equivalentes en los principales proveedores y su rol/justificación técnica:

| Necesidad del sistema | Categoría Cloud | Equivalente en AWS / Azure / GCP (ej.) | Rol en el sistema y justificación |
| :--- | :--- | :--- | :--- |
| **Ejecutar el microservicio de Tareas de forma continua** | **Compute** | **AWS:** EC2 / ECS (Fargate)<br>**Azure:** Virtual Machines / App Service / Container Apps<br>**GCP:** Compute Engine / Cloud Run / GKE | Provee capacidad de cómputo persistente y disponible 24/7 para mantener activo el servidor HTTP (`tareas_service.py`), atendiendo operaciones REST (`GET /tareas`, `POST /tareas`) de manera continua y con baja latencia. |
| **Enviar una notificación puntual al crearse una tarea sin administrar servidores** | **Serverless** | **AWS:** AWS Lambda<br>**Azure:** Azure Functions<br>**GCP:** Cloud Run Functions (Cloud Functions) | Ejecuta el envío de notificaciones bajo demanda (*event-driven*) únicamente cuando ocurre el evento de creación de una tarea, sin aprovisionar ni administrar servidores, escalando automáticamente y cobrando solo por ejecución. |
| **Guardar el historial o respaldos de tareas y adjuntos** | **Storage** | **AWS:** Amazon S3 / RDS o DynamoDB<br>**Azure:** Azure Blob Storage / Azure SQL<br>**GCP:** Cloud Storage / Cloud SQL | Garantiza almacenamiento duradero, replicado y desacoplado del cómputo para conservar el historial de tareas, respaldos y archivos adjuntos, evitando la pérdida de datos ante reinicios del servicio (limitación de las listas en memoria del prototipo). |
| **Conectar y aislar los servicios en una red privada con rutas/puertos** | **Networking** | **AWS:** Amazon VPC, Security Groups, API Gateway / ALB<br>**Azure:** Virtual Network (VNet), NSG, API Management<br>**GCP:** VPC Network, Firewall Rules, Cloud Load Balancing | Define la red privada virtual, el enrutamiento interno por puertos (`8001` → `8002`) y las reglas de seguridad/firewall, permitiendo exponer solo el punto de entrada necesario y aislando el servicio interno de notificaciones del tráfico externo. |

---

## Parte 2: Implementación de dos microservicios en Codespaces

### Creación del repositorio en GitHub

Se creó el repositorio público `ErickEchea/practica-microservicios-cloud` en GitHub para alojar la estructura del laboratorio y lanzar el entorno Linux en GitHub Codespaces.

![Repositorio creado en GitHub](capturas/01_repositorio_github.png)
*Figura 1. Repositorio público `practica-microservicios-cloud` creado en GitHub.*

---

### Paso 1 y Paso 2: Estructura del laboratorio y Servicio de Notificaciones (`notif_service.py`)

En la terminal Linux de GitHub Codespaces (`solid parakeet`) se creó y verificó el directorio `lab-microservicios`:

```bash
mkdir -p lab-microservicios
cd lab-microservicios
ls -la
```

Dentro de `lab-microservicios/` se implementó [`notif_service.py`](lab-microservicios/notif_service.py), que escucha en el puerto **`8002`** y expone `POST /notificar` y `GET /notificaciones`:

```python
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

notificaciones = []


class NotifHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/notificaciones":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps({"total": len(notificaciones), "items": notificaciones}).encode()
            )
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/notificar":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or "{}")
            mensaje = f"Nueva tarea registrada: {body.get('titulo', 'Sin título')}"
            notificaciones.append(mensaje)
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps({"estado": "enviada", "mensaje": mensaje}).encode()
            )
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    print("Servicio de Notificaciones escuchando en http://localhost:8002")
    HTTPServer(("127.0.0.1", 8002), NotifHandler).serve_forever()
```

![notif_service.py en GitHub Codespaces](capturas/02_codespaces_notif_service.png)
*Figura 2. Entorno GitHub Codespaces con `lab-microservicios/notif_service.py` en el editor y verificación de la carpeta en la terminal Linux.*

---

### Paso 3: Servicio de Tareas (`tareas_service.py`)

Se creó [`tareas_service.py`](lab-microservicios/tareas_service.py), que escucha en el puerto **`8001`**, almacena tareas en memoria (`GET /tareas`, `POST /tareas`) y realiza una llamada HTTP `POST` hacia `http://127.0.0.1:8002/notificar` cada vez que se registra una tarea nueva:

```python
import json
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

tareas = []
NOTIF_URL = "http://127.0.0.1:8002/notificar"


class TareasHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/tareas":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps({"total": len(tareas), "tareas": tareas}).encode()
            )
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/tareas":
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or "{}")
            tarea = {
                "id": len(tareas) + 1,
                "titulo": data.get("titulo", "Tarea sin nombre"),
            }
            tareas.append(tarea)

            # Comunicación entre microservicios vía HTTP
            notif_estado = "no_enviada"
            try:
                req = urllib.request.Request(
                    NOTIF_URL,
                    data=json.dumps({"titulo": tarea["titulo"]}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=2) as resp:
                    if resp.status == 201:
                        notif_estado = "enviada"
            except Exception as e:
                notif_estado = f"error: {e}"

            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {
                        "tarea": tarea,
                        "notificacion": notif_estado,
                    }
                ).encode()
            )
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == "__main__":
    print("Servicio de Tareas escuchando en http://localhost:8001")
    HTTPServer(("127.0.0.1", 8001), TareasHandler).serve_forever()
```

![tareas_service.py en GitHub Codespaces](capturas/03_codespaces_tareas_service.png)
*Figura 3. Implementación completa de `lab-microservicios/tareas_service.py` en el editor de GitHub Codespaces.*

---

### Paso 4: Levantar ambos servicios y probar la comunicación

En GitHub Codespaces se abrieron tres terminales:

- **Terminal 1 (Notificaciones — puerto 8002):**
  ```bash
  cd lab-microservicios
  python3 notif_service.py
  ```
- **Terminal 2 (Tareas — puerto 8001):**
  ```bash
  cd lab-microservicios
  python3 tareas_service.py
  ```
- **Terminal 3 (Pruebas HTTP con `curl`):**
  ```bash
  curl -X POST http://127.0.0.1:8001/tareas \
    -H "Content-Type: application/json" \
    -d '{"titulo": "Configurar pipeline CI"}'

  curl http://127.0.0.1:8001/tareas

  curl http://127.0.0.1:8002/notificaciones
  ```

#### Respuestas obtenidas

1. **`POST http://127.0.0.1:8001/tareas`**:
   ```json
   {"tarea": {"id": 1, "titulo": "Configurar pipeline CI"}, "notificacion": "enviada"}
   ```
2. **`GET http://127.0.0.1:8001/tareas`**:
   ```json
   {"total": 1, "tareas": [{"id": 1, "titulo": "Configurar pipeline CI"}]}
   ```
3. **`GET http://127.0.0.1:8002/notificaciones`**:
   ```json
   {"total": 1, "items": ["Nueva tarea registrada: Configurar pipeline CI"]}
   ```

![Pruebas curl de comunicación entre microservicios](capturas/04_pruebas_curl_comunicacion.png)
*Figura 4. Ejecución de las peticiones `curl` en Terminal 3 verificando la creación de la tarea y el envío automático de la notificación entre ambos microservicios.*

![Logs en vivo de ambos microservicios](capturas/05_servidores_activos_logs.png)
*Figura 5. Terminales divididas mostrando `notif_service.py` (puerto 8002) y `tareas_service.py` (puerto 8001) en ejecución simultánea con los logs HTTP (`201` y `200`) recibidos en el mismo instante (`17:16:16`).*

---

## Parte 3: Preguntas de cierre y reflexión

### 1. Aislamiento y fallos
> *¿Qué ocurre si apagas `notif_service.py` (Terminal 1) y creas una nueva tarea en `tareas_service.py`? ¿Por qué esto ilustra tanto la independencia como la necesidad de resiliencia en microservicios?*

Al detener `notif_service.py` con `Ctrl+C` (dejando únicamente activo `tareas_service.py` en el puerto `8001`) y enviar una nueva petición `POST /tareas`, se observa que:

1. **`tareas_service.py` sigue funcionando y guarda la tarea** (`id: 2`), respondiendo con código HTTP `201 Created`.
2. Al intentar contactar `http://127.0.0.1:8002/notificar`, `urllib.request.urlopen` lanza un error de conexión que es capturado por el bloque `try / except`, devolviendo:
   ```json
   {"tarea": {"id": 2, "titulo": "Prueba sin servicio de notificaciones"}, "notificacion": "error: <urlopen error [Errno 111] Connection refused>"}
   ```
3. Al consultar `GET /tareas` se confirma que `"total": 2` (la nueva tarea se conservó), mientras que `GET /notificaciones` falla con `curl: (7) Failed to connect to 127.0.0.1 port 8002` comprobando que el servicio de notificaciones está apagado.

![Prueba de aislamiento y fallo en GitHub Codespaces](capturas/06_prueba_aislamiento_fallo.png)
*Figura 6. Prueba real de aislamiento de fallos: con `notif_service.py` detenido (`Puertos: 1`), `tareas_service.py` continúa creando y listando tareas e informa de forma controlada el error de conexión con el servicio de notificaciones.*

- **Por qué ilustra independencia (aislamiento de fallos):** Al ejecutarse como procesos separados y proteger la llamada remota con `timeout=2` y manejo de excepciones, la caída del componente secundario (Notificaciones) no detiene ni bloquea la funcionalidad principal del negocio (crear y consultar tareas). En un monolito fuertemente acoplado, una falla en el módulo de notificaciones podría interrumpir toda la aplicación.
- **Por qué evidencia la necesidad de resiliencia:** Aunque la tarea no se perdió, **la notificación sí se perdió** (degradación parcial del sistema). Para un entorno real, las llamadas HTTP síncronas directas no son suficientes; se necesitan patrones de resiliencia como **colas de mensajes asíncronas** (RabbitMQ, Amazon SQS, Kafka) para encolar y reintentar la notificación cuando el servicio regrese, **políticas de reintentos con *backoff* exponencial**, **Circuit Breaker** (evitando tiempos de espera repetidos sobre servicios caídos) y **observabilidad/alertas** para detectar fallos parciales.

---

### 2. Despliegue independiente
> *En un sistema real con estos dos servicios, ¿por qué conviene que cada microservicio tenga su propio pipeline y despliegue independiente en lugar de desplegar todo junto?*

1. **Agilidad y autonomía de los equipos:** Si se agrega soporte para notificaciones por correo, push o Slack en `notif_service`, se puede probar y publicar únicamente ese servicio sin esperar ni coordinar un despliegue completo con `tareas_service`.
2. **Menor riesgo y radio de impacto (*blast radius*):** Un error en una nueva versión de Notificaciones no obliga a reiniciar ni comprometer la estabilidad de Tareas, y permite revertir (*rollback*) exclusivamente el microservicio afectado en segundos.
3. **Escalado y ciclos de liberación diferenciados:** Cada servicio puede tener frecuencias de cambio y patrones de carga distintos (por ejemplo, escalar Tareas con instancias continuas y Notificaciones con escalado por eventos o Serverless).
4. **Pipelines CI/CD más rápidos y flexibilidad tecnológica:** Solo se compilan y ejecutan pruebas del componente modificado, reduciendo los tiempos de entrega, y cada servicio puede actualizar su versión de lenguaje o dependencias sin romper al otro siempre que se respete el contrato REST acordado.

---

### 3. Salto a contenedores
> *¿Qué problema aparecería si queremos ejecutar estos servicios en distintos servidores o máquinas de compañeros y cómo lo resolvería empaquetarlos en contenedores?*

**Problemas sin contenedores ("en mi máquina funciona"):**
- **Inconsistencias de entorno y sistema operativo:** Diferencias entre Linux (Codespaces), Windows y macOS (comandos `python3` vs. `python`/`py`, rutas, permisos, librerías del sistema o versiones incompatibles de Python).
- **Dependencias faltantes o en conflicto:** En cuanto los servicios incorporan librerías externas (FastAPI, drivers de base de datos, SDKs cloud), instalar todo manualmente en cada máquina provoca errores y desincronización.
- **Configuración acoplada a `localhost`:** Direcciones fijas como `NOTIF_URL = "http://127.0.0.1:8002/notificar"` fallan cuando los servicios se despliegan en servidores distintos, además de posibles choques de puertos en la máquina anfitriona.
- **Arranque manual repetitivo:** Levantar y coordinar varias terminales a mano no es reproducible ni escalable en producción.

**Cómo lo resuelven los contenedores (Docker / Docker Compose / Kubernetes):**
- **Empaquetado inmutable y portable:** Cada microservicio se empaqueta en una imagen con su código, versión exacta de Python y dependencias, asegurando un comportamiento idéntico en cualquier equipo de desarrollo, servidor Linux o plataforma cloud.
- **Aislamiento y configuración por variables de entorno:** Cada contenedor ejecuta su propio proceso aislado, mapea puertos de forma controlada y recibe rutas como `NOTIF_URL=http://notif-service:8002/notificar` por variables de entorno usando DNS interno de red.
- **Orquestación reproducible:** Con un archivo `docker-compose.yml` (o manifiestos de Kubernetes en la nube), cualquier compañero o servidor puede levantar ambos servicios conectados dentro de una red privada aislada con un único comando (`docker compose up`), eliminando configuraciones manuales.

---

## Estructura del repositorio

```text
practica-microservicios-cloud/
├── .gitignore
├── README.md
├── Informe_Practica_Microservicios_Cloud.pdf
├── Informe_Practica_Microservicios_Cloud.docx
├── capturas/
│   ├── 01_repositorio_github.png
│   ├── 02_codespaces_notif_service.png
│   ├── 03_codespaces_tareas_service.png
│   ├── 04_pruebas_curl_comunicacion.png
│   ├── 05_servidores_activos_logs.png
│   └── 06_prueba_aislamiento_fallo.png
└── lab-microservicios/
    ├── notif_service.py
    └── tareas_service.py
```
