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
