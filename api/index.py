"""Entrada serverless para Vercel: reutiliza el manejador de app.py.
En Vercel el disco es temporal: la BD SQLite vive en /tmp y se reinicia
entre despliegues; para datos permanentes usa Render/Railway."""
import os, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.setdefault("JUEGOS_DB", "/tmp/juegos.db")
import app
app.DB = Path("/tmp/juegos.db")

class handler(app.H):
    def _restaurar_ruta(self):
        u = urlparse(self.path)
        ruta = parse_qs(u.query).get("ruta", [None])[0]
        if ruta:
            self.path = ruta
    def do_GET(self):
        self._restaurar_ruta(); super().do_GET()
    def do_POST(self):
        self._restaurar_ruta(); super().do_POST()
    def do_PATCH(self):
        self._restaurar_ruta(); super().do_PATCH()
    def do_DELETE(self):
        self._restaurar_ruta(); super().do_DELETE()
