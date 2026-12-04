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
