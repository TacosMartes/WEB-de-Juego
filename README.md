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

## Inicio de sesión con Google (opcional)

Si se configura la variable de entorno `GOOGLE_CLIENT_ID`, publicar un juego
exige iniciar sesión con Google y el autor del juego es el nombre (y la foto)
de esa cuenta, comprobado en el servidor. Jugar y dar me gusta no pide cuenta,
y el correo nunca se publica. Sin esa variable, se publica como antes,
escribiendo el nombre a mano.

Para activarlo: en Google Cloud Console crea un cliente OAuth 2.0 de tipo
«Aplicación web», añade como origen JavaScript autorizado el dominio de la
web (por ejemplo `https://web-de-juego-nine.vercel.app` y, para probar en
local, `http://localhost:8000`), copia el ID de cliente y ponlo en Vercel
como variable de entorno `GOOGLE_CLIENT_ID`. Después vuelve a desplegar.

