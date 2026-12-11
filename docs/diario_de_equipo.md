# DIARIO DE EQUIPO


## ÍNDICE

* [EQUIPO](#miembros-del-equipo)
* [DECISIONES](#decisiones)
* [REUNIONES](#reuniones)


## MIEMBROS DEL EQUIPO

Los miembros del equipo son los expuestos en la siguiente tabla, junto con su UVUS, nombre de usuario en github y iniciales que se usarán para referirse a los miembros a lo largo del documento.

---
|NOMBRE|UVUS|CORREO ELECTRÓNICO|USUARIO EN GITHUB|INICIALES|
|:---:|:---:|:---:|:---:|:---:|
|AMARO CALDERON, PAULA SHAOGUAN|BCY2000|pauamacal@alum.us.es|paulaamaroc|PA|
|CARO PÉREZ, ALEJANDRO|FQY7185|alecarper@alum.us.es|Alejandro-fqy7185|AC|
|CALDERON CARMONA, LUIS|JGR9196|luicalcar@alum.us.es|JGR9196|LCC|
|POSTIGO MARTINEZ, DAVID|PCG8810|davposmar@alum.us.es|davposmar|DP|
|VALERA PRADOS, AITANA|XVG3574|aitvalpra@alum.us.es|aitanavp|AV|
|RAJA OLMEDO, MIGUEL|YGB1663|migrajolm@alum.us.es|miguelraja|MR




## DECISIONES

En esta sección se registran las decisiones tomadas por el equipo durante la realización del proyecto, desde posibles cambios en el reparto de tareas por parte del equipo, decisiones de diseño tomadas durante la realización de las issues, decisiones tomadas por el equipo en reuniones, etc…

|ID|DESCRIPCIÓN|FECHA|PARTICIPANTES|ELEMENTOS AFECTADOS|
|:-:|:--------:|:---:|:----:|:--:|
|0|Elegir realizar el trabajo sobre dataset de canciones del tipo csv|14/10/2026|PA,AC,LCC,DP,AV,MR|PROYECTO|
|1| Se acuerda entre AV y DP, la realización de la tarea relativa al Fakenodo únicamente por parte de DP por motivos de horarios de AV, a cambio AV realiza la parte correspondiente de DP en la tarea relativa al doble factor.|18/11/2026|DP, AV|[Fakenodo issue #2 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/issues/2),[Two-factor issue #7 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/issues/7)|
|2|A la hora de realizar la feature de Fakenodo, se decide que se realizará como un contenedor independiente dentro del entorno de desarrollo, esto nos permite desarrollar de forma más fiel la integración con un sistema externo como sería Zenodo en producción. Además nos permite jugar con una base de datos de SQLite para mantener persistencia entre sesiones al almacenarse en un volumen. Esta decisión se piensa que es la más favorable de cara a probar la integración con el servicio externo a futuro.|18/11/2026|DP|[Fakenodo issue #2 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/issues/2)|
|3| Añadir git a los devcontainers para poder subir y traer los cambios desde el contendor. |18/11/2026|DP|devcontainer.json|
|4|El rol `curator` se define como rol global (moderación a nivel de plataforma) y no por comunidad. La curación por comunidad es un permiso que depende de la pertenencia, por lo que se modelaría en una tabla de miembros de la comunidad (por ejemplo `community_member` con su rol) y no en `User`. El curator global puede revisar peticiones de cualquier comunidad, pero editar y gestionar curators sigue siendo por comunidad.  y el `admin` global actúa como superusuario.|28/11/2026|PA|[Pull request #13 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/pull/13), app/features/auth/models.py, features de comunidades|
|5|El rol se guarda como columna `role` de tipo `String(20)` en `User`, con valor por defecto `user`, y no como tabla aparte ni `Enum` de base de datos, para que añadir un rol en el futuro no obligue a migrar un tipo. El decorador `@role_required` redirige al login si el usuario es anónimo, devuelve 403 si no tiene el rol y deja pasar siempre al `admin`.|28/11/2026|PA|app/features/auth/models.py, app/features/auth/decorators.py, migración `3b9e5d27c4f0_add_user_role.py`|
|6|No se puede quitar el rol al último administrador, para que la plataforma no se quede sin nadie que gestione roles. El primer administrador se crea con el comando `rosemary user:promote <email>` (vía de producción), y el seeder solo crea `admin@example.com` y `curator@example.com` para desarrollo. La página de gestión de usuarios es una feature independiente (`admin`) registrada en `pyproject.toml`.|28/11/2026|PA|app/features/auth/services.py, rosemary/src/rosemary/commands/user_promote.py, app/features/auth/seeders.py, app/features/admin, pyproject.toml|
|7|`/zenodo/test` se restringe a administradores porque creaba un depósito real con el token del servidor. Consecuencia aceptada: la página de subida de datasets llama a ese endpoint al cargar, así que el aviso de conexión limitada con Zenodo solo lo ven los administradores (el resto recibe 403 sin que se rompa la página).|28/11/2026|PA|app/features/zenodo/routes.py, app/features/zenodo/assets/js/scripts.js, tests de zenodo|
|8| Siguiendo la revisión de lla pull request #13 realizada por AV, `trunk` ya tenía tres cabezas de migración (`002`, `002_songhub_datasets` y `daa40a343908`). En lugar de abrir otra rama de migraciones, la migración de roles las une declarando varios padres en `down_revision`, de modo que queda una sola cabeza. Se corrige también `drop_column` en `downgrade()`.|29/11/2026|PA, AV|migrations/versions/3b9e5d27c4f0_add_user_role.py, [Pull request #13 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/pull/13)|
|9|El test `test_draft_song_dataset_and_edit_are_hidden_from_strangers` fallaba en `trunk` por la verificación de email (el helper de registro no marcaba `email_verified`), no por los roles. Se decide fusionar la pull request de roles y corregir el test aparte, arreglando el helper del test (marca al usuario como verificado) en lugar de tocar el código de producción.|29/11/2026|PA|app/features/songdataset/tests/test_integration.py, app/features/dataset/__init__.py|
|10|En la activación de la 2FA, el secreto TOTP pendiente se guarda en la sesión ligado al id del usuario hasta que un código válido lo confirma, para que el QR no cambie tras un código erróneo y no se reutilice un secreto dejado por otra persona en el mismo navegador. Los códigos de recuperación se muestran una sola vez, en la propia respuesta del POST y con `Cache-Control: no-store`.|29/11/2026|PA|app/features/twofactor/routes.py, app/features/twofactor/templates/twofactor/setup.html|
|11|Activar y desactivar la 2FA comparten un mismo formulario de código de 6 dígitos, y desactivar exige el código TOTP actual. Se añade la plantilla `disable.html` y el estado de la 2FA se expone a las plantillas con un `app_context_processor` (`two_factor_enabled()`) para mostrar el botón en el perfil sin modificar `profile/routes.py`.|29/11/2026|PA|app/features/twofactor/forms.py, app/features/twofactor/routes.py, app/features/twofactor/templates/twofactor/disable.html, app/features/profile/templates/profile/edit.html|
|12|Se ha decidido usar Brevo como entorno SMTP para el correo electrónico del sistema en el día a día (una vez ya desplegado)|27/11/2026|AC|Claves secretas de Render|
|13|La relación `CommunityDatasetRequest.dataset` apunta a `BaseDataset` y no a `DataSet`. Al fusionar `trunk`, `DataSet` pasó a ser un alias de `UVLDataset`, y apuntar a él habría dejado fuera los datasets de canciones. La FK sigue siendo `data_set.id`, así que no hizo falta una migración nueva.|27/11/2026|MR|[Pull request #12 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/pull/12), app/features/community/models.py, app/features/community/services.py, app/features/community/seeders.py|
|14|Ciclo de vida de las peticiones: no se puede proponer un dataset que ya está en la comunidad ni que ya tiene una petición pendiente, pero sí volver a proponer uno rechazado. Una petición resuelta es definitiva (no pasa de aceptada a rechazada ni al revés, y volver a resolverla da error) y el solicitante no puede resolver su propia petición.|22/11/2026|MR|[Pull request #12 en SongHub](https://github.com/EGCETSII-SONGHUB/SongHub/pull/12), app/features/community/services.py, app/features/community/repositories.py|

## REUNIONES

En esta sección se recoge las reuniones realizadas por el equipo y que se ha hablado en cada una de ellas. Asimismo se recoge la plantilla que seguirán todas las posibles reuniones.

### ÍNDICE DE REUNIONES
* [REUNIÓN 22/11/2026](#reunión-22112026)
* [REUNIÓN 29/11/2026](#reunión-29112026)


#### TEMAS TRATADOS

#### RESUMEN DE LA REUNIÓN

#### ACUERDOS
---
### REUNIÓN 22/11/2026
ID: 1

FECHA: 22/11/2026


|NOMBRE|USUARIO EN GITHUB|INICIALES|PRESENTE|
|:---:|:---:|:---:|:---:|
|AMARO CALDERON, PAULA SHAOGUAN|paulaamaroc|PA|✅|
|CARO PÉREZ, ALEJANDRO|Alejandro-fqy7185|AC|✅|
|CALDERON CARMONA, LUIS|JGR9196|LCC|✅|
|POSTIGO MARTINEZ, DAVID|davposmar|DP|✅|
|VALERA PRADOS, AITANA|aitanavp|AV|✅|
|RAJA OLMEDO, MIGUEL|miguelraja|MR|✅|

#### TEMAS TRATADOS
Se realizó una reunión para hablar sobre las tareas que estábamos realizando, cómo lo estábamos realizando, si estábamos siguiendo lo acordado, la situación actual de las tareas y de la aplicación, hablando del avance con el tema de los dataset de tipo CSV y cualquier otra consideración, además de hablar sobre las posibles dependencias que tenemos con las tareas y la mejor manera para poder abordarlas. 

#### RESUMEN DE LA REUNIÓN

En resumen, se revisó el estado del proyecto y de las tareas, se planificó el avance,los posibles errores encontrados y las decisiones importantes que hayamos tomado.
#### ACUERDOS

El equipo continuará trabajando según lo acordado y siguiendo las prácticas establecidas.

---

### REUNIÓN 29/11/2026
ID: 2

FECHA: 29/11/2026


|NOMBRE|USUARIO EN GITHUB|INICIALES|PRESENTE|
|:---:|:---:|:---:|:---:|
|AMARO CALDERON, PAULA SHAOGUAN|paulaamaroc|PA|✅|
|CARO PÉREZ, ALEJANDRO|Alejandro-fqy7185|AC|✅|
|CALDERON CARMONA, LUIS|JGR9196|LCC|✅|
|POSTIGO MARTINEZ, DAVID|davposmar|DP|✅|
|VALERA PRADOS, AITANA|aitanavp|AV|✅|
|RAJA OLMEDO, MIGUEL|miguelraja|MR|✅|

#### TEMAS TRATADOS
Se realizó un repaso del estado actual del proyecto, teniendo en cuenta el estado de los WI que se estaban desarrollando. Asimismo, se reportaron los defectos encontrados y se preguntó por el comportamiento de la aplicación en determinados casos, con esto teniendo una visión de todo apoyándose en el panel del project del equipo en github.

En adición, se comentaron los procedimientos del pipeline del equipo y se planificó incorporar los elementos resultantes al CI/CD para poder aprovecharlos en la parte final del proyecto.

Por último, se habló del despliegue, incluyendo esto la página web que usaremos durante el desarrollo del proyecto.

#### RESUMEN DE LA REUNIÓN

En resumen, se revisó el estado del proyecto, se reportaron fallos, se planificó la manera de continuar con el desarrollo de las tareas, la manera de añadir CI/CD y el despliegue de la aplicación.

#### ACUERDOS

El equipo continuará con su trabajo como de normal y priorizará el añadido de CI/CD y el despliegue de la aplicación.

---
# PLANTILLA


### PLANTILLA
ID:

FECHA:


|NOMBRE|USUARIO EN GITHUB|INICIALES|PRESENTE|
|:---:|:---:|:---:|:---:|
|AMARO CALDERON, PAULA SHAOGUAN|paulaamaroc|PA|
|CARO PÉREZ, ALEJANDRO|Alejandro-fqy7185|AC|
|CALDERON CARMONA, LUIS|JGR9196|LCC|
|POSTIGO MARTINEZ, DAVID|davposmar|DP|
|VALERA PRADOS, AITANA|aitanavp|AV|
|RAJA OLMEDO, MIGUEL|miguelraja|MR|
