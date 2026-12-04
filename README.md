# Práctica: Diseño y Simulación de Microservicios en Entorno Cloud (Codespaces)

**Nombre:** Erick Echea (`@ErickEchea`)  
**Herramientas:** GitHub Codespaces (terminal Linux y editor) y Python 3 (`http.server` y `urllib`)  
**Repositorio:** https://github.com/ErickEchea/practica-microservicios-cloud

## Objetivo

El propósito de esta práctica es comprender cómo se reparten las partes de una aplicación moderna entre los distintos servicios en la nube (cómputo, almacenamiento, redes y serverless) y llevar esa idea a un prototipo funcional. Para ello se construyeron dos microservicios independientes en Python que se comunican mediante peticiones HTTP (REST), simulando el recorrido completo desde el cliente hacia el servicio de tareas (puerto 8001), luego al servicio de notificaciones (puerto 8002) y finalmente al almacenamiento de datos.

## Parte 1: Mapa de servicios en la nube

Para el sistema de gestión de tareas y notificaciones, cada necesidad se ubicó dentro de la categoría de nube que mejor responde a su función, incluyendo ejemplos en AWS, Azure y GCP junto con la explicación de su papel en el sistema:

| Necesidad del sistema | Categoría Cloud | Equivalente en AWS / Azure / GCP | Rol en el sistema |
| :--- | :--- | :--- | :--- |
| Ejecutar el microservicio de Tareas de forma continua | Compute | AWS: EC2 o ECS / Azure: Virtual Machines o App Service / GCP: Compute Engine o Cloud Run | Se requiere un entorno que permanezca encendido todo el tiempo para atender peticiones HTTP de creación y consulta de tareas sin interrupciones ni demoras de arranque. |
| Enviar una notificación puntual al crearse una tarea sin administrar servidores | Serverless | AWS: Lambda / Azure: Azure Functions / GCP: Cloud Functions | Como la notificación solo se dispara en el momento exacto en que alguien crea una tarea, conviene usar funciones sin servidor: se ejecutan únicamente cuando ocurre el evento, escalan solas y evitan administrar infraestructura. |
| Guardar el historial o respaldos de tareas y adjuntos | Storage | AWS: S3, RDS o DynamoDB / Azure: Blob Storage o Azure SQL / GCP: Cloud Storage o Cloud SQL | Permite guardar de forma segura y permanente tanto los registros de tareas como copias de respaldo o archivos adjuntos, evitando que los datos se pierdan si el servicio se reinicia (algo que ocurre en este prototipo al guardarse en memoria). |
| Conectar y aislar los servicios en una red privada con rutas/puertos | Networking | AWS: VPC, Security Groups y API Gateway / Azure: Virtual Network y NSG / GCP: VPC Network y Firewall Rules | Define una red privada para que los servicios se comuniquen por sus puertos internos (del 8001 al 8002) sin exponer el servicio de notificaciones a internet, controlando qué rutas son públicas y cuáles quedan internas. |

## Parte 2: Implementación de dos microservicios en Codespaces

### Preparación del repositorio en GitHub

Primero creé el repositorio público `practica-microservicios-cloud` en GitHub para alojar el código del laboratorio y abrir directamente un entorno Linux en GitHub Codespaces sin depender de instalaciones locales.

![Repositorio creado en GitHub](capturas/01_repositorio_github.png)  
*Figura 1. Repositorio público `practica-microservicios-cloud` creado en GitHub.*

### Paso 1 y Paso 2: Estructura del laboratorio y servicio de notificaciones (`notif_service.py`)

Una vez iniciado el entorno Linux en GitHub Codespaces (`solid parakeet`), creé y verifiqué el directorio `lab-microservicios` desde la terminal integrada:

```bash
mkdir -p lab-microservicios
cd lab-microservicios
ls -la
```

Dentro de esa carpeta implementé [`notif_service.py`](lab-microservicios/notif_service.py), un servicio ligero escrito con la librería estándar de Python que escucha en el puerto `8002`. Cuando recibe una petición en `POST /notificar`, guarda el aviso en una lista en memoria y permite consultarlo después en `GET /notificaciones`:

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
*Figura 2. Archivo `notif_service.py` en GitHub Codespaces y verificación de la carpeta `lab-microservicios` en la terminal Linux.*

### Paso 3: Servicio de tareas (`tareas_service.py`)

Después implementé [`tareas_service.py`](lab-microservicios/tareas_service.py) en el puerto `8001`. Este microservicio permite listar tareas (`GET /tareas`) y crear nuevas (`POST /tareas`). Cada vez que entra una tarea nueva, la guarda en memoria y envía una solicitud HTTP `POST` a `http://127.0.0.1:8002/notificar` mediante `urllib.request` con un tiempo máximo de espera de dos segundos. Si el otro servicio no responde, captura el error para seguir trabajando con normalidad:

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
*Figura 3. Código completo de `tareas_service.py` abierto en el editor de GitHub Codespaces.*

### Paso 4: Ejecución simultánea y pruebas con `curl`

Para comprobar que los dos servicios funcionaran por separado pero comunicándose entre sí, abrí tres terminales en Codespaces: en la primera ejecuté `python3 notif_service.py` (puerto 8002), en la segunda `python3 tareas_service.py` (puerto 8001) y en la tercera lancé las peticiones de prueba con `curl`:

```bash
curl -X POST http://127.0.0.1:8001/tareas \
  -H "Content-Type: application/json" \
  -d '{"titulo": "Configurar pipeline CI"}'

curl http://127.0.0.1:8001/tareas

curl http://127.0.0.1:8002/notificaciones
```

Al enviar la tarea `"Configurar pipeline CI"`, el servicio de tareas respondió con `{"tarea": {"id": 1, "titulo": "Configurar pipeline CI"}, "notificacion": "enviada"}`. Luego, al consultar `GET /tareas` en el puerto 8001 apareció `{"total": 1, "tareas": [{"id": 1, "titulo": "Configurar pipeline CI"}]}`, y al consultar `GET /notificaciones` en el puerto 8002 se confirmó que el aviso llegó correctamente: `{"total": 1, "items": ["Nueva tarea registrada: Configurar pipeline CI"]}`. En las terminales de ambos servidores se observó además que tanto `POST /tareas` como `POST /notificar` se procesaron en el mismo segundo (`17:16:16`) con código `201`.

![Pruebas curl en GitHub Codespaces](capturas/04_pruebas_curl_comunicacion.png)  
*Figura 4. Peticiones `curl` ejecutadas en la tercera terminal comprobando la creación de la tarea y la entrega de la notificación.*

![Servidores activos y registros HTTP](capturas/05_servidores_activos_logs.png)  
*Figura 5. Terminales divididas con `notif_service.py` y `tareas_service.py` corriendo al mismo tiempo y mostrando los registros HTTP 201 y 200.*

## Parte 3: Preguntas de cierre y reflexión

### 1. Aislamiento y fallos

**¿Qué ocurre si apagas `notif_service.py` (Terminal 1) y creas una nueva tarea en `tareas_service.py`? ¿Por qué esto ilustra tanto la independencia como la necesidad de resiliencia en microservicios?**

Al detener `notif_service.py` con `Ctrl+C` (dejando únicamente activo el puerto 8001) y enviar una nueva petición `POST /tareas` hacia `tareas_service.py`, el servicio de tareas no se cae ni rechaza la solicitud. Guarda sin problema la tarea con `id: 2`, responde con código `201` y en el campo de notificación informa el fallo de conexión que capturó: `"error: <urlopen error [Errno 111] Connection refused>"`. Al consultar `GET /tareas` aparecen ambas tareas guardadas (`"total": 2`), mientras que intentar consultar `GET /notificaciones` en el puerto 8002 devuelve `curl: (7) Failed to connect to 127.0.0.1 port 8002`, confirmando que ese servicio está apagado.

Este resultado muestra bien la independencia entre microservicios: como corren en procesos distintos y la llamada HTTP está protegida con un bloque `try / except` y un límite de espera de dos segundos, que falle un servicio secundario no tumba la función principal de crear y consultar tareas. Al mismo tiempo, deja clara la necesidad de diseñar pensando en la resiliencia, porque la notificación de esa segunda tarea simplemente se perdió. En un sistema real no bastaría con una llamada HTTP directa; convendría usar una cola de mensajes (como RabbitMQ o Amazon SQS) para guardar el evento y reintentar el envío en cuanto el servicio de notificaciones vuelva a responder, junto con reintentos controlados y alertas que avisen del fallo.

![Prueba de aislamiento y fallo](capturas/06_prueba_aislamiento_fallo.png)  
*Figura 6. Prueba con `notif_service.py` detenido: `tareas_service.py` continúa registrando tareas y reporta de forma controlada el error de conexión con el puerto 8002.*

### 2. Despliegue independiente

**En un sistema real con estos dos servicios, ¿por qué conviene que cada microservicio tenga su propio pipeline y despliegue independiente en lugar de desplegar todo junto?**

Tener pipelines y despliegues separados permite que cada parte del sistema evolucione a su propio ritmo sin frenar al resto. Si en el futuro se quisiera agregar envío de correos electrónicos o alertas por mensajería al servicio de notificaciones, ese cambio se podría probar y subir a producción sin tener que tocar ni volver a desplegar el servicio de tareas.

Además, reduce mucho el riesgo cuando se publica una actualización: si una versión nueva del servicio de notificaciones presenta un error, el problema queda aislado ahí y se puede regresar a la versión anterior rápidamente sin afectar el registro de tareas. También hace más eficiente el trabajo diario, porque las pruebas automáticas solo revisan el servicio que cambió y cada componente puede escalar según su propia demanda real.

### 3. Salto a contenedores

**¿Qué problema aparecería si queremos ejecutar estos servicios en distintos servidores o máquinas de compañeros y cómo lo resolvería empaquetarlos en contenedores?**

Si intentáramos correr estos archivos directamente en las computadoras de otros compañeros o en varios servidores, aparecerían los problemas clásicos de diferencias entre entornos. En Linux se usa `python3` mientras que en Windows cambia el comando o la versión instalada; y en cuanto un proyecto real incorpora librerías externas o bases de datos, instalar todo a mano en cada máquina suele provocar conflictos. A eso se suma que direcciones escritas directo en el código como `http://127.0.0.1:8002/notificar` dejan de funcionar si los servicios se separan en servidores distintos, o los puertos 8001 y 8002 pueden estar ocupados por otro programa.

Empaquetar cada microservicio en un contenedor (por ejemplo con Docker) soluciona esto porque dentro de cada imagen viaja el código junto con la versión exacta de Python y todas sus dependencias, logrando que corra igual en cualquier máquina o servidor. Los contenedores también aíslan cada proceso, permiten pasar rutas como `NOTIF_URL` mediante variables de entorno usando nombres internos dentro de una red privada y, con una herramienta como Docker Compose, cualquier compañero puede levantar ambos servicios ya conectados usando un solo comando en lugar de abrir varias terminales manualmente.

## Archivos del repositorio

- `lab-microservicios/notif_service.py`: microservicio de notificaciones (puerto 8002).
- `lab-microservicios/tareas_service.py`: microservicio de tareas (puerto 8001).
- `capturas/`: capturas de pantalla del repositorio y las pruebas en GitHub Codespaces.
- `Informe_Practica_Microservicios_Cloud.pdf`: informe completo en PDF.
- `Informe_Practica_Microservicios_Cloud.docx`: informe completo editable en Word.
