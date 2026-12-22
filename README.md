# Juegos y proyectos (Python + SQLite)

Web abierta para publicar juegos y proyectos: cualquiera puede subir uno con el
botón de publicar y queda guardado en la base de datos SQLite, apareciendo en
el inicio. Cada juego tiene botón de me gusta con contador.

- `app.py` — servidor en Python (solo biblioteca estándar) y API.
- `index.html` — front-end web.
- Base de datos SQLite (`juegos.db`), tabla `juegos`.

Ejecutar en local: `python3 app.py` y abrir http://localhost:8000

Para el currículum: «Desarrollé una web de publicación de juegos con Python y
SQLite: API REST, subida de proyectos y sistema de me gusta.»

TusMiniJuegos: almacenamiento permanente con Vercel Blob.
