"""Juegos y proyectos: Python + SQLite. Ejecutar: python3 app.py -> http://localhost:8000"""
import json, os, sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
BASE=Path(__file__).parent; DB=Path(os.environ.get("JUEGOS_DB", BASE/"juegos.db"))
def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS juegos(
      id INTEGER PRIMARY KEY AUTOINCREMENT, titulo TEXT NOT NULL, descripcion TEXT DEFAULT '',
      autor TEXT DEFAULT '', enlace TEXT DEFAULT '', portada TEXT DEFAULT '', archivo TEXT DEFAULT '', archivo_nombre TEXT DEFAULT '',
      me_gusta INTEGER DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP)""")
    cols=[r[1] for r in con.execute("PRAGMA table_info(juegos)")]
    for c in ("archivo","archivo_nombre"):
        if c not in cols: con.execute(f"ALTER TABLE juegos ADD COLUMN {c} TEXT DEFAULT ''")
    return con
class H(BaseHTTPRequestHandler):
    def _json(self,obj,code=200):
        b=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/juegos":
            q=parse_qs(u.query).get("q",[""])[0]
            with db() as con:
                rows=con.execute("SELECT * FROM juegos WHERE titulo LIKE ? ORDER BY id DESC",(f"%{q}%",)).fetchall()
            return self._json([dict(r) for r in rows])
        f=BASE/"index.html"; b=f.read_bytes()
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        ruta=urlparse(self.path).path
        partes=ruta.strip("/").split("/")
        if len(partes)==4 and partes[:2]==["api","juegos"] and partes[3]=="archivo" and partes[2].isdigit():
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            with db() as con:
                con.execute("UPDATE juegos SET archivo=archivo||? WHERE id=?",(d.get("parte",""),int(partes[2])))
                con.commit(); return self._json({"ok":True})
        if ruta!="/api/juegos": return self._json({"error":"no encontrado"},404)
        d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
        if not d.get("titulo"): return self._json({"error":"falta el título"},400)
        with db() as con:
            cur=con.execute("INSERT INTO juegos(titulo,descripcion,autor,enlace,portada,archivo,archivo_nombre) VALUES(?,?,?,?,?,?,?)",
                (d["titulo"],d.get("descripcion",""),d.get("autor",""),d.get("enlace",""),d.get("portada",""),d.get("archivo",""),d.get("archivo_nombre","")))
            con.commit(); return self._json({"id":cur.lastrowid},201)
    def do_PATCH(self):
        p=urlparse(self.path).path.strip("/").split("/")
        if len(p)==4 and p[:2]==["api","juegos"] and p[3]=="megusta" and p[2].isdigit():
            with db() as con:
                con.execute("UPDATE juegos SET me_gusta=me_gusta+1 WHERE id=?",(int(p[2]),)); con.commit()
                r=con.execute("SELECT me_gusta FROM juegos WHERE id=?",(int(p[2]),)).fetchone()
                return self._json({"me_gusta":r["me_gusta"] if r else 0})
        self._json({"error":"no encontrado"},404)
    def log_message(self,*a): pass
handler=H
if __name__=="__main__":
    print("http://localhost:8000"); HTTPServer(("",8000),H).serve_forever()
