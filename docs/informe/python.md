# Programación Python

> **Estado: borrador generado con IA (ver `docs/bitacora-ia.md`). Andrea debe leerlo completo, comprobar cada cifra y cada ruta de archivo, y reescribir con sus palabras las conclusiones (sección 4) antes de entregarlo.** Los lineamientos no permiten entregar con IA las conclusiones sin revisión.

Autora y responsable: Andrea Guadalupe Pérez Jiménez. Componente: la API y el análisis de datos en Python (`api/`).

## 1. Presentación

Este apartado describe la parte del proyecto que se hizo en Python: las clases del dominio, la lectura y limpieza de datos, la conexión a PostgreSQL y a MongoDB, la API REST que usan la app y los sensores, las tres gráficas, las pruebas y la integración continua. Es el componente que Andrea defiende de forma individual.

## 2. Introducción

El sistema guarda a las personas, sus plantas y los cuidados en PostgreSQL, repartido en tres nodos por región, y las lecturas de los sensores en MongoDB (una base por región). La API en Python es la **única** puerta de entrada a esos datos: la app de Flutter, el simulador de sensores y los reportes pasan por ella o por sus capas de datos.

La API se organizó en capas que solo dependen de las de abajo (`api/plantas/`):

| Capa | Para qué sirve |
|---|---|
| `dominio/` | Reglas y clases del negocio (especies, plantas, cuidados, lecturas, excepciones, validaciones) |
| `seguridad/` | Contraseñas, tokens, HMAC del correo, credencial de sensor, límite de intentos, cifrado y firmas |
| `datos/` | PostgreSQL, MongoDB, archivos JSON y CSV, consultas de reportes |
| `analisis/` | Limpieza con pandas y gráficas con Matplotlib |
| `servicios/` | Casos de uso: cuentas, jardín, administración, lecturas, ingesta |
| `web/` | FastAPI: rutas, CORS, errores, bitácora de accesos, OpenAPI |

La prueba `test_cada_capa_solo_importa_de_las_capas_de_abajo` (`api/tests/test_principios_solid.py`) lee los `import` de cada archivo y falla si una capa importa de una que no debe.

## 3. Contenido

### 3.1 Dominio y programación orientada a objetos (B2 a B5)

- Jerarquía de excepciones propias (`dominio/excepciones.py`) para que cada falla tenga nombre y la API la traduzca a un código HTTP sin mostrar detalles internos.
- Clases del dominio con validaciones (`dominio/especie.py`, `planta.py`, `usuario.py`, `cuidado.py`).
- **Herencia y polimorfismo:** `LecturaSensor` es una clase abstracta; `LecturaHumedad` y `LecturaAmbiente` se registran solas con `__init_subclass__`, de modo que agregar un sensor nuevo es escribir una subclase, sin tocar el resto (principio abierto/cerrado, probado en `test_un_tipo_de_sensor_nuevo_se_agrega_sin_tocar_las_demas_clases`).
- Pruebas unitarias del dominio con casos límite, entradas inválidas y flujos completos (`api/tests/dominio/`).

### 3.2 Archivos y limpieza de datos (B7 y B8)

- Lectura y escritura de JSON y CSV con administradores de contexto: escritura atómica, límite de tamaño, rechazo de `NaN` y neutralización de fórmulas en CSV (`datos/archivos.py`, `datos/lecturas_archivo.py`).
- Limpieza con pandas (`analisis/limpieza.py`): nulos, duplicados, valores atípicos por sensor, UUID y fechas normalizados, y un **reporte** de lo corregido y lo eliminado. Con el CSV sintético de Alexa (A13) entraron 100 571 filas y salieron 98 671 (`docs/evidencias/a13_reporte_limpieza_b8.json`).

### 3.3 Bases de datos (B9, B14)

- PostgreSQL con **psycopg 3** y DB-API 2.0 (decisión D-02): todo con parámetros (una prueba revisa el código y falla si alguien arma SQL con f-strings), una operación por transacción, `app.usuario_id` fijado en cada transacción para la auditoría, `region_id` en toda consulta a tablas fragmentadas y límites de tiempo en el servidor (5 s para conectar, 10 s por consulta).
- Hallazgo medido: con réplica síncrona y suscriptores caídos, un `COMMIT` del directorio de correos puede esperar sin límite. Se resolvió con un temporizador que cancela la consulta a los 5 s y responde 503 (`DirectorioNoDisponible`); está en D-02, sección 4.
- MongoDB con pymongo (`datos/mongo.py`): cada lectura se guarda en el nodo de su región, de forma idempotente y con reintentos.

### 3.4 API REST con FastAPI (B10 a B13)

- **16 rutas y 18 operaciones** documentadas en `docs/openapi.json`, generado desde el código; una prueba falla si alguien agrega una ruta y no lo regenera.
- Autenticación con JWT (HS256, 7 días) y contraseñas con scrypt (N = 2^15, r = 8, p = 1, sal de 16 bytes). La región y el usuario salen **del token**, nunca de la ruta ni del cuerpo; lo ajeno responde 404 igual que lo inexistente (D-03).
- Dos roles (`usuario`, `admin`); en las rutas de administración se vuelve a leer la cuenta en la base porque el token no se revoca.
- CORS con origen exacto y sin comodines; validación estricta de entradas (sin conversión de tipos ni campos de más) contra inyección SQL y NoSQL; respuestas 422 que no repiten lo enviado.
- Bitácora de accesos: una línea JSON por petición, sin contraseñas, tokens ni correo en claro (`docs/seguridad/bitacora-accesos.md`).

### 3.5 Sensores y análisis (B15, B16)

- Simulador de sensores y ruta `POST /lecturas` con una credencial propia de cada sensor (HMAC), distinta de la sesión de una persona (`docs/seguridad/ingesta-sensores.md`). La API guarda primero en MongoDB y después actualiza la humedad de la planta; **nunca** inserta alertas, porque las crea el trigger de la base.
- Tres gráficas con Matplotlib, cada una con su CSV: humedad promedio por planta, plantas con más alertas de riego y especies por región (`docs/graficas/`, proceso en `docs/analisis/graficas.md`). Se hicieron con los datos sintéticos del laboratorio.

### 3.6 Calidad, integración continua y contenedor (B17, B21)

- Principios SOLID con ejemplos del código real y sus limitaciones (`docs/arquitectura/solid.md`).
- Integración continua en GitHub Actions: `pip-audit`, `ruff`, `bandit` y `pytest` con cobertura mínima de 60 %. En B17 el CI dio 99.68 % con 2808 pruebas pasadas y 92 saltadas, y se comprobó que **falla** cuando se agregan 4000 funciones sin pruebas (28.02 %; `docs/evidencias/b17_cobertura_falla.md`).
- Al 2026-12-06, en la rama principal, la suite local da **2935 pruebas pasadas y 92 saltadas** y `ruff` limpio. Las saltadas son pruebas de integración que necesitan los PostgreSQL y MongoDB reales del laboratorio (en Windows se saltan unas pocas más, las de permisos de archivo).
- Imagen de Docker de la API en dos etapas, con usuario sin privilegios (uid 10001) y comprobación de salud, y `docker-compose.yml` con las contraseñas y llaves fuera del código (B21, `docs/despliegue.md`).
- Dependencias verificadas una por una en su fuente oficial y con `pip-audit` (`docs/dependencias.md`).

### 3.7 Límites conocidos (dichos con honestidad)

- `datos/repositorio.py` mezcla usuarios, plantas, cuidados, alertas y sensores en un solo archivo de más de 700 líneas; incumple responsabilidad única y no se dividió por no tocar código ya probado (`docs/arquitectura/solid.md`).
- No hay ruta de baja de cuenta ni de cambio de contraseña; la baja está decidida en D-07 y su implementación es trabajo posterior.
- El token dura 7 días y no se revoca; el límite de intentos de inicio de sesión está en la memoria de un solo proceso (D-03 y `docs/seguridad/informe-hackeo-etico.md`).
- Las pruebas de integración no corren en el CI (no tiene los nodos): se corren en el laboratorio y la evidencia está en `docs/evidencias/`.

## 4. Conclusiones

La API quedó funcionando de punta a punta y lo puedo demostrar: 16 rutas documentadas en OpenAPI, registro e inicio de sesión con dos roles, lecturas de sensores con una credencial propia por sensor, limpieza con pandas y las tres gráficas, todo detrás de HTTPS en Azure. Las dos decisiones que más pesan, D-02 y D-03, salieron de medir y no de suponer: con réplica síncrona un `COMMIT` podía esperar sin límite si los suscriptores estaban caídos, y por eso la API corta a los 5 s y responde 503; y la región y el usuario salen siempre del token, nunca de lo que manda el cliente, así lo ajeno responde 404 igual que lo que no existe.

Lo más difícil no fue escribir las rutas, sino probarlas contra el sistema real. Con servicios falsos todas las pruebas pasaban; las fallas verdaderas (un `\x00` en un texto, una prueba que suponía una base vacía, el `COMMIT` sin límite) aparecieron solo contra PostgreSQL y MongoDB de verdad con los 100 000 usuarios sintéticos. Por eso metí fallas a propósito para comprobar que las pruebas las detectan, y por eso el CI exige 60 % de cobertura y se comprobó que falla cuando baja.

Con más tiempo dividiría `repositorio.py` (más de 700 líneas que mezclan responsabilidades), revocaría los tokens, limitaría los intentos de inicio de sesión entre procesos en lugar de un solo proceso y implementaría la baja de cuenta decidida en D-07. Esas cuatro cosas están dichas como límites en este reporte y no las presento como resueltas.

Sobre la IA en este componente: me ayudó a escribir más rápido código, pruebas y documentación, pero cada parte que entrego la revisé y la puedo explicar y modificar sin ella; lo que no pueda explicar, no lo debo defender como mío. El detalle de qué se usó, qué falló y cómo se verificó está en `uso-de-ia.md`.

## 5. Bibliografía

> Andrea: deja **solo** lo que realmente consultaste y comprueba que cada dirección abre.

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes.
- Documentación oficial de las herramientas, con la versión fija y la fuente que consta en `docs/dependencias.md`: FastAPI (`https://github.com/fastapi/fastapi`), psycopg (`https://github.com/psycopg/psycopg`), PyMongo (`https://github.com/mongodb/mongo-python-driver`), pandas (`https://pandas.pydata.org/`), Matplotlib (`https://matplotlib.org/`), PyJWT (`https://github.com/jpadilla/pyjwt`), cryptography (`https://cryptography.io/`), pytest (`https://docs.pytest.org/`), ruff (`https://github.com/astral-sh/ruff`), bandit (`https://github.com/PyCQA/bandit`) y pip-audit (`https://github.com/pypa/pip-audit`).
- Imágenes oficiales de Docker Hub: `python`, `postgres`, `mongo` y `debian` (`https://hub.docker.com/_/python`, `/_/postgres`, `/_/mongo`, `/_/debian`).
- Documentos del propio repositorio: `docs/registro-decisiones.md` (D-02, D-03 y D-06), `docs/arquitectura/solid.md`, `docs/analisis/graficas.md`, `docs/openapi.json`.
