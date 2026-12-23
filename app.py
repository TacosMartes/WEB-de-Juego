"""Juegos y proyectos: Python + SQLite. Ejecutar: python3 app.py -> http://localhost:8000"""
import json, os, sqlite3, time, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode
BASE=Path(__file__).parent; DB=Path(os.environ.get("JUEGOS_DB", BASE/"juegos.db"))
def db():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS juegos(
      id INTEGER PRIMARY KEY AUTOINCREMENT, titulo TEXT NOT NULL, descripcion TEXT DEFAULT '',
      autor TEXT DEFAULT '', autor_foto TEXT DEFAULT '', enlace TEXT DEFAULT '', portada TEXT DEFAULT '', archivo TEXT DEFAULT '', archivo_nombre TEXT DEFAULT '',
      me_gusta INTEGER DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP)""")
    cols=[r[1] for r in con.execute("PRAGMA table_info(juegos)")]
    for c in ("archivo","archivo_nombre","autor_foto","autor_sub"):
        if c not in cols: con.execute(f"ALTER TABLE juegos ADD COLUMN {c} TEXT DEFAULT ''")
    if "trozos" not in cols: con.execute("ALTER TABLE juegos ADD COLUMN trozos INTEGER DEFAULT 0")
    con.execute("CREATE TABLE IF NOT EXISTS usuarios(sub TEXT PRIMARY KEY, nombre_usuario TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS comentarios(id INTEGER PRIMARY KEY AUTOINCREMENT, juego_id INTEGER, autor TEXT, texto TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP)")
    ccols=[r[1] for r in con.execute("PRAGMA table_info(comentarios)")]
    if "autor_sub" not in ccols: con.execute("ALTER TABLE comentarios ADD COLUMN autor_sub TEXT DEFAULT ''")
    return con

# Almacenamiento permanente en Vercel Blob si está conectado; si no, SQLite local.
BLOB_ACTIVO=bool(os.environ.get("BLOB_READ_WRITE_TOKEN") or os.environ.get("BLOB_STORE_ID"))
def _blob():
    from vercel.blob import sync as blob
    return blob
def cargar_juegos():
    if not BLOB_ACTIVO:
        with db() as con:
            return [dict(r) for r in con.execute("SELECT * FROM juegos ORDER BY id DESC")]
    try:
        r=_blob().get_blob("tusminijuegos/juegos.json",access="public")
        return json.loads(r.body.decode())
    except Exception:
        return []
def cargar_usuarios():
    if not BLOB_ACTIVO:
        with db() as con:
            return {r["sub"]:r["nombre_usuario"] for r in con.execute("SELECT * FROM usuarios")}
    try:
        r=_blob().get_blob("tusminijuegos/usuarios.json",access="public")
        return json.loads(r.body.decode())
    except Exception:
        return {}
def guardar_usuarios(usuarios):
    if BLOB_ACTIVO:
        _blob().put_blob("tusminijuegos/usuarios.json",json.dumps(usuarios,ensure_ascii=False).encode(),
                         access="public",allow_overwrite=True,content_type="application/json",cache_control_max_age=0)
    else:
        with db() as con:
            for sub,nombre in usuarios.items():
                con.execute("INSERT INTO usuarios(sub,nombre_usuario) VALUES(?,?) ON CONFLICT(sub) DO UPDATE SET nombre_usuario=excluded.nombre_usuario",(sub,nombre))
            con.commit()
def lista_comentarios(juego,sub):
    return [{"id":c.get("id"),"autor":c["autor"],"texto":c["texto"],
             "es_mio":bool(sub and c.get("autor_sub")==sub)}
            for c in (juego.get("comentarios",[]) if juego else [])]
def guardar_juegos(juegos):
    _blob().put_blob("tusminijuegos/juegos.json",json.dumps(juegos,ensure_ascii=False).encode(),
                     access="public",allow_overwrite=True,content_type="application/json",
                     cache_control_max_age=0)

# Inicio de sesión con Google (opcional): si GOOGLE_CLIENT_ID está configurado
# en Vercel, publicar exige una cuenta de Google y el autor sale de la cuenta,
# no de lo que escriba la persona. Sin esa variable, la web funciona como antes.
GOOGLE_CLIENT_ID=os.environ.get("GOOGLE_CLIENT_ID","").strip()
def usuario_google(cabeceras):
    """None = Google no configurado; False = sesión no válida; dict = usuario."""
    if not GOOGLE_CLIENT_ID: return None
    auth=cabeceras.get("Authorization","")
    if not auth.startswith("Bearer "): return False
    try:
        url="https://oauth2.googleapis.com/tokeninfo?"+urlencode({"id_token":auth[7:]})
        with urllib.request.urlopen(url,timeout=10) as r:
            datos=json.loads(r.read().decode())
    except Exception:
        return False
    if datos.get("aud")!=GOOGLE_CLIENT_ID: return False
    if datos.get("iss") not in ("accounts.google.com","https://accounts.google.com"): return False
    try:
        if int(datos.get("exp",0))<=time.time(): return False
    except (TypeError,ValueError):
        return False
    nombre=(datos.get("name") or "").strip()
    if not nombre: return False
    # Solo se publica el nombre y la foto de la cuenta, nunca el correo.
    return {"nombre":nombre,"foto":datos.get("picture",""),"sub":datos.get("sub","")}
class H(BaseHTTPRequestHandler):
    def _json(self,obj,code=200):
        b=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u=urlparse(self.path)
        if u.path=="/api/cuenta":
            usuario=usuario_google(self.headers)
            if not usuario: return self._json({"error":"inicia sesión con Google"},401)
            return self._json({"nombre":usuario["nombre"],"foto":usuario["foto"],
                               "nombre_usuario":cargar_usuarios().get(usuario["sub"],"")})
        if u.path=="/api/config":
            return self._json({"google_client_id":GOOGLE_CLIENT_ID or None})
        if u.path=="/api/juegos":
            q=parse_qs(u.query).get("q",[""])[0].lower()
            # La lista va sin el archivo del juego (puede pesar megas y hacía
            # lenta la página); el archivo se pide al pulsar «Jugar».
            return self._json([{**j,"archivo":"","autor_sub":"","comentarios":[],
                                "num_comentarios":len(j.get("comentarios",[])),
                                "tiene_archivo":bool(j.get("archivo") or j.get("trozos"))}
                               for j in cargar_juegos() if q in j["titulo"].lower()])
        partes=u.path.strip("/").split("/")
        if len(partes)==4 and partes[:2]==["api","juegos"] and partes[3]=="comentarios" and partes[2].isdigit():
            usuario=usuario_google(self.headers)
            sub=usuario.get("sub") if usuario else None
            if BLOB_ACTIVO:
                juego=next((j for j in cargar_juegos() if j["id"]==int(partes[2])),None)
                return self._json([{"id":c.get("id"),"autor":c["autor"],"texto":c["texto"],
                                    "es_mio":bool(sub and c.get("autor_sub")==sub)}
                                   for c in (juego.get("comentarios",[]) if juego else [])])
            with db() as con:
                return self._json([{**dict(r),"es_mio":bool(sub and r["autor_sub"]==sub)}
                                   for r in con.execute(
                    "SELECT id,autor,texto,creado,autor_sub FROM comentarios WHERE juego_id=? ORDER BY id",(int(partes[2]),))])
        if len(partes)==3 and partes[:2]==["api","juegos"] and partes[2].isdigit():
            for j in cargar_juegos():
                if j["id"]==int(partes[2]):
                    j={**j,"autor_sub":""}
                    if BLOB_ACTIVO and j.get("trozos"):
                        # Cada trozo vive en su propio blob: así ninguna subida
                        # pisa a la anterior (eso corrompía los .sb3 grandes).
                        trozos=[]
                        for i in range(int(j["trozos"])):
                            r=_blob().get_blob(f"tusminijuegos/archivos/{j['id']}/{i:05d}.txt",access="public")
                            trozos.append(r.body.decode())
                        j["archivo"]="".join(trozos)
                    return self._json(j)
            return self._json({"error":"no encontrado"},404)
        f=BASE/({"privacidad.html":"privacidad.html","manual.html":"manual.html"}.get(u.path.strip("/"),"index.html")); b=f.read_bytes()
        self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        ruta=urlparse(self.path).path
        usuario=usuario_google(self.headers)
        if usuario is False:
            return self._json({"error":"inicia sesión con Google para publicar"},401)
        partes=ruta.strip("/").split("/")
        if len(partes)==4 and partes[:2]==["api","juegos"] and partes[3]=="archivo" and partes[2].isdigit():
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            if BLOB_ACTIVO:
                indice=int(d.get("indice",0))
                _blob().put_blob(f"tusminijuegos/archivos/{partes[2]}/{indice:05d}.txt",
                                 d.get("parte","").encode(),access="public",allow_overwrite=True,
                                 content_type="text/plain",cache_control_max_age=0)
                return self._json({"ok":True})
            with db() as con:
                con.execute("UPDATE juegos SET archivo=archivo||? WHERE id=?",(d.get("parte",""),int(partes[2])))
                con.commit(); return self._json({"ok":True})
        if len(partes)==4 and partes[:2]==["api","juegos"] and partes[3]=="comentarios" and partes[2].isdigit():
            if not usuario:
                return self._json({"error":"Tienes que tener cuenta iniciada para poder usar esta función"},401)
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            texto=(d.get("texto") or "").strip()
            if not texto: return self._json({"error":"Escribe un comentario"},400)
            if len(texto)>500: return self._json({"error":"El comentario es demasiado largo"},400)
            autor=cargar_usuarios().get(usuario["sub"]) or usuario["nombre"]
            comentario={"autor":autor,"texto":texto,"autor_sub":usuario.get("sub","")}
            if BLOB_ACTIVO:
                juegos=cargar_juegos()
                juego=next((j for j in juegos if j["id"]==int(partes[2])),None)
                if not juego: return self._json({"error":"no encontrado"},404)
                comentario["id"]=max([c.get("id",0) for c in juego.get("comentarios",[])],default=0)+1
                juego.setdefault("comentarios",[]).append(comentario)
                guardar_juegos(juegos)
                return self._json([{"id":c.get("id"),"autor":c["autor"],"texto":c["texto"],
                                    "es_mio":c.get("autor_sub")==usuario.get("sub")}
                                   for c in juego["comentarios"]],201)
            with db() as con:
                con.execute("INSERT INTO comentarios(juego_id,autor,texto,autor_sub) VALUES(?,?,?,?)",
                            (int(partes[2]),autor,texto,usuario.get("sub",""))); con.commit()
                return self._json([{**dict(r),"es_mio":r["autor_sub"]==usuario.get("sub")}
                                   for r in con.execute(
                    "SELECT id,autor,texto,creado,autor_sub FROM comentarios WHERE juego_id=? ORDER BY id",(int(partes[2]),))],201)
        if ruta!="/api/juegos": return self._json({"error":"no encontrado"},404)
        d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
        if not d.get("titulo"): return self._json({"error":"falta el título"},400)
        if BLOB_ACTIVO:
            juegos=cargar_juegos()
            # Republicar el mismo juego (mismo autor y título) lo sustituye,
            # conservando su id y sus me gusta, en vez de duplicarlo.
            previo=next((j for j in juegos if usuario and j["titulo"].lower()==d["titulo"].lower()
                         and ((j.get("autor_sub") and j["autor_sub"]==usuario.get("sub"))
                              or (not j.get("autor_sub") and j.get("autor")==usuario["nombre"]))),None)
            nuevo={"id":previo["id"] if previo else max([j["id"] for j in juegos],default=0)+1,
                   "titulo":d["titulo"],"descripcion":d.get("descripcion",""),
                   "autor":(cargar_usuarios().get(usuario["sub"]) or usuario["nombre"]) if usuario else d.get("autor",""),
                   "autor_foto":usuario["foto"] if usuario else "",
                   "autor_sub":usuario.get("sub","") if usuario else "","enlace":"",
                   "portada":d.get("portada",""),"archivo":d.get("archivo",""),
                   "archivo_nombre":d.get("archivo_nombre",""),
                   "trozos":int(d.get("archivo_trozos",0) or 0),
                   "me_gusta":previo.get("me_gusta",0) if previo else 0}
            if previo: juegos[juegos.index(previo)]=nuevo
            else: juegos.insert(0,nuevo)
            guardar_juegos(juegos)
            return self._json({"id":nuevo["id"]},201)
        with db() as con:
            cur=con.execute("INSERT INTO juegos(titulo,descripcion,autor,autor_foto,autor_sub,enlace,portada,archivo,archivo_nombre,trozos) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (d["titulo"],d.get("descripcion",""),(cargar_usuarios().get(usuario["sub"]) or usuario["nombre"]) if usuario else d.get("autor",""),
                 usuario["foto"] if usuario else "",usuario.get("sub","") if usuario else "",
                 d.get("enlace",""),d.get("portada",""),d.get("archivo",""),d.get("archivo_nombre",""),
                 int(d.get("archivo_trozos",0) or 0)))
            con.commit(); return self._json({"id":cur.lastrowid},201)
    def do_PATCH(self):
        if urlparse(self.path).path=="/api/cuenta":
            usuario=usuario_google(self.headers)
            if not usuario: return self._json({"error":"inicia sesión con Google"},401)
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            nombre=(d.get("nombre_usuario") or "").strip()
            if not 2<=len(nombre)<=30:
                return self._json({"error":"El nombre de usuario debe tener entre 2 y 30 caracteres"},400)
            usuarios=cargar_usuarios()
            if any(s!=usuario["sub"] and n.lower()==nombre.lower() for s,n in usuarios.items()):
                return self._json({"error":"Ese nombre de usuario ya está en uso"},409)
            usuarios[usuario["sub"]]=nombre; guardar_usuarios(usuarios)
            if BLOB_ACTIVO:
                juegos=cargar_juegos()
                for j in juegos:
                    if j.get("autor_sub")==usuario["sub"]: j["autor"]=nombre
                guardar_juegos(juegos)
            else:
                with db() as con:
                    con.execute("UPDATE juegos SET autor=? WHERE autor_sub=?",(nombre,usuario["sub"])); con.commit()
            return self._json({"nombre_usuario":nombre})
        usuario=usuario_google(self.headers)
        if usuario is False:
            return self._json({"error":"Tienes que tener cuenta iniciada para poder usar esta función"},401)
        p=urlparse(self.path).path.strip("/").split("/")
        if len(p)==5 and p[:2]==["api","juegos"] and p[3]=="comentarios" and p[2].isdigit() and p[4].isdigit():
            if not usuario: return self._json({"error":"inicia sesión"},401)
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            texto=(d.get("texto") or "").strip()
            if not texto or len(texto)>500: return self._json({"error":"texto no válido"},400)
            if BLOB_ACTIVO:
                juegos=cargar_juegos()
                juego=next((j for j in juegos if j["id"]==int(p[2])),None)
                comentario=next((c for c in (juego.get("comentarios",[]) if juego else [])
                                 if c.get("id")==int(p[4])),None)
                if not comentario: return self._json({"error":"no encontrado"},404)
                if comentario.get("autor_sub")!=usuario.get("sub"):
                    return self._json({"error":"solo puedes editar tus comentarios"},403)
                comentario["texto"]=texto; guardar_juegos(juegos)
                return self._json(lista_comentarios(juego,usuario.get("sub")))
            with db() as con:
                r=con.execute("SELECT autor_sub FROM comentarios WHERE id=? AND juego_id=?",
                              (int(p[4]),int(p[2]))).fetchone()
                if not r: return self._json({"error":"no encontrado"},404)
                if r["autor_sub"]!=usuario.get("sub"):
                    return self._json({"error":"solo puedes editar tus comentarios"},403)
                con.execute("UPDATE comentarios SET texto=? WHERE id=?",(texto,int(p[4]))); con.commit()
                return self._json([{**dict(r),"es_mio":r["autor_sub"]==usuario.get("sub")}
                                   for r in con.execute(
                    "SELECT id,autor,texto,creado,autor_sub FROM comentarios WHERE juego_id=? ORDER BY id",(int(p[2]),))])
        if len(p)==3 and p[:2]==["api","juegos"] and p[2].isdigit():
            if not usuario: return self._json({"error":"inicia sesión"},401)
            d=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
            def es_suyo(j):
                return (j.get("autor_sub") and j["autor_sub"]==usuario.get("sub")) or \
                       (not j.get("autor_sub") and j.get("autor")==usuario["nombre"])
            if BLOB_ACTIVO:
                juegos=cargar_juegos()
                juego=next((j for j in juegos if j["id"]==int(p[2])),None)
                if not juego: return self._json({"error":"no encontrado"},404)
                if not es_suyo(juego): return self._json({"error":"solo puedes editar tus juegos"},403)
                if d.get("titulo"): juego["titulo"]=d["titulo"]
                juego["descripcion"]=d.get("descripcion","")
                if d.get("archivo_nombre"):
                    juego["archivo_nombre"]=d["archivo_nombre"]
                    juego["trozos"]=int(d.get("archivo_trozos",0) or 0); juego["archivo"]=""
                guardar_juegos(juegos); return self._json({"ok":True,"id":juego["id"]})
            with db() as con:
                r=con.execute("SELECT * FROM juegos WHERE id=?",(int(p[2]),)).fetchone()
                if not r: return self._json({"error":"no encontrado"},404)
                if not es_suyo(dict(r)): return self._json({"error":"solo puedes editar tus juegos"},403)
                con.execute("UPDATE juegos SET titulo=?,descripcion=? WHERE id=?",
                            (d.get("titulo") or r["titulo"],d.get("descripcion",""),int(p[2])))
                if d.get("archivo_nombre"):
                    con.execute("UPDATE juegos SET archivo='',archivo_nombre=?,trozos=? WHERE id=?",
                                (d["archivo_nombre"],int(d.get("archivo_trozos",0) or 0),int(p[2])))
                con.commit(); return self._json({"ok":True,"id":int(p[2])})
        if len(p)==4 and p[:2]==["api","juegos"] and p[3]=="megusta" and p[2].isdigit():
            if BLOB_ACTIVO:
                juegos=cargar_juegos(); total=0
                for j in juegos:
                    if j["id"]==int(p[2]): j["me_gusta"]=j.get("me_gusta",0)+1; total=j["me_gusta"]
                guardar_juegos(juegos); return self._json({"me_gusta":total})
            with db() as con:
                con.execute("UPDATE juegos SET me_gusta=me_gusta+1 WHERE id=?",(int(p[2]),)); con.commit()
                r=con.execute("SELECT me_gusta FROM juegos WHERE id=?",(int(p[2]),)).fetchone()
                return self._json({"me_gusta":r["me_gusta"] if r else 0})
        self._json({"error":"no encontrado"},404)
    def do_DELETE(self):
        usuario=usuario_google(self.headers)
        if usuario is False:
            return self._json({"error":"Tienes que tener cuenta iniciada para poder usar esta función"},401)
        p=urlparse(self.path).path.strip("/").split("/")
        if len(p)==5 and p[:2]==["api","juegos"] and p[3]=="comentarios" and p[2].isdigit() and p[4].isdigit():
            if not usuario: return self._json({"error":"inicia sesión"},401)
            if BLOB_ACTIVO:
                juegos=cargar_juegos()
                juego=next((j for j in juegos if j["id"]==int(p[2])),None)
                comentario=next((c for c in (juego.get("comentarios",[]) if juego else [])
                                 if c.get("id")==int(p[4])),None)
                if not comentario: return self._json({"error":"no encontrado"},404)
                if comentario.get("autor_sub")!=usuario.get("sub"):
                    return self._json({"error":"solo puedes eliminar tus comentarios"},403)
                juego["comentarios"]=[c for c in juego["comentarios"] if c.get("id")!=int(p[4])]
                guardar_juegos(juegos)
                return self._json(lista_comentarios(juego,usuario.get("sub")))
            with db() as con:
                r=con.execute("SELECT autor_sub FROM comentarios WHERE id=? AND juego_id=?",
                              (int(p[4]),int(p[2]))).fetchone()
                if not r: return self._json({"error":"no encontrado"},404)
                if r["autor_sub"]!=usuario.get("sub"):
                    return self._json({"error":"solo puedes eliminar tus comentarios"},403)
                con.execute("DELETE FROM comentarios WHERE id=?",(int(p[4]),)); con.commit()
                return self._json([{**dict(r),"es_mio":r["autor_sub"]==usuario.get("sub")}
                                   for r in con.execute(
                    "SELECT id,autor,texto,creado,autor_sub FROM comentarios WHERE juego_id=? ORDER BY id",(int(p[2]),))])
        if len(p)!=3 or p[:2]!=["api","juegos"] or not p[2].isdigit():
            return self._json({"error":"no encontrado"},404)
        def es_suyo(j):
            return usuario and ((j.get("autor_sub") and j["autor_sub"]==usuario.get("sub"))
                                or (not j.get("autor_sub") and j.get("autor")==usuario["nombre"]))
        if BLOB_ACTIVO:
            juegos=cargar_juegos()
            juego=next((j for j in juegos if j["id"]==int(p[2])),None)
            if not juego: return self._json({"error":"no encontrado"},404)
            if not es_suyo(juego): return self._json({"error":"solo puedes eliminar tus juegos"},403)
            guardar_juegos([j for j in juegos if j["id"]!=int(p[2])])
            for i in range(int(juego.get("trozos",0) or 0)):
                try: _blob().del_blob(f"tusminijuegos/archivos/{p[2]}/{i:05d}.txt")
                except Exception: pass
            return self._json({"ok":True})
        with db() as con:
            r=con.execute("SELECT * FROM juegos WHERE id=?",(int(p[2]),)).fetchone()
            if not r: return self._json({"error":"no encontrado"},404)
            if usuario and not es_suyo(dict(r)):
                return self._json({"error":"solo puedes eliminar tus juegos"},403)
            con.execute("DELETE FROM juegos WHERE id=?",(int(p[2]),)); con.commit()
            return self._json({"ok":True})
    def log_message(self,*a): pass
handler=H
if __name__=="__main__":
    print("http://localhost:8000"); HTTPServer(("",8000),H).serve_forever()
