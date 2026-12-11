<img src="app/static/img/icons/songhub.png" alt="Logotipo de SongHub" width="72">

# SongHub

SongHub permite publicar y explorar conjuntos de datos musicales en CSV, compartirlos en comunidades y consultar modelos de características en formato UVL. El proyecto parte de [UVLHub](https://docs.uvlhub.io/).

## Enlaces

| Enlace | Uso |
| --- | --- |
| [SongHub en Render](https://songhub-gbmi.onrender.com/) | Abrir la aplicación |
| [Iniciar sesión](https://songhub-gbmi.onrender.com/login) | Entrar con una cuenta de prueba |
| [Registrarse](https://songhub-gbmi.onrender.com/signup/) | Crear una cuenta y verificar su correo |
| [Explorar](https://songhub-gbmi.onrender.com/explore) | Buscar conjuntos de datos publicados |
| [Comunidades](https://songhub-gbmi.onrender.com/community) | Consultar las comunidades |
| [FakeNodo en Render](https://songhub-fakenodo.onrender.com/health) | Consultar el estado del servicio que simula la API de Zenodo |
| [GitHub](https://github.com/EGCETSII-SONGHUB/SongHub) | Consultar el código y las incidencias |

## Cuentas de prueba

Las cuentas de demostración se crean con el correo verificado. Puedes usarlas desde la pantalla de [inicio de sesión](https://songhub-gbmi.onrender.com/login).

| Rol | Correo | Contraseña inicial |
| --- | --- | --- |
| Usuario | `user1@example.com` | `1234` |
| Curador | `curator@example.com` | `1234` |
| Administrador | `admin@example.com` | `1234` |

## Desarrollo local con Docker

Copia [`.env.docker.example`](.env.docker.example) a `.env` si todavía no lo tienes. Desde la raíz del repositorio, inicia los servicios con:

```bash
docker compose -f docker/docker-compose.dev.yml up -d --build
```

Abre [SongHub](http://localhost/) para usar la aplicación y [Mailpit](http://localhost:8025/) para leer los correos de prueba. Si quieres usar FakeNodo en Docker, configura `ZENODO_API_URL=http://fakenodo:5000/api/deposit/depositions` en `.env`. Puedes comprobar el servicio en [FakeNodo local](http://localhost:5001/health) y consultar su [guía de configuración](fakenodo/README.md).

## Correo y verificación

Las cuentas nuevas reciben un enlace firmado y deben verificar su correo antes de subir conjuntos de datos. El enlace caduca al cabo de una hora por defecto. Puedes ajustar el plazo con `EMAIL_VERIFICATION_MAX_AGE` en segundos.

En desarrollo, Mailpit captura los mensajes en el puerto SMTP `1025`. El valor de `MAIL_SERVER` es `mailpit` dentro de Docker, `localhost` cuando Flask se ejecuta en el equipo anfitrión y `10.0.2.2` desde Vagrant con Mailpit en el anfitrión. Si solo necesitas iniciar Mailpit, ejecuta `docker compose -f docker/docker-compose.dev.yml up -d mailpit`.

Con Mailpit en marcha, ejecuta `pytest app/features/email/tests/test_mailpit.py -m integration` con `MAILPIT_API_URL` configurada para tu entorno para comprobar el envío de correo.

En producción, SongHub envía el correo mediante la API de Brevo. Configura `BREVO_API_KEY` y `MAIL_DEFAULT_SENDER` en Render.
