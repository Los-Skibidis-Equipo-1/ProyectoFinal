# Revisión de dependencias

Los lineamientos piden verificar que cada paquete exista y venga de su fuente oficial, porque una IA puede inventar un nombre o sugerir uno parecido (typosquatting). Este documento lista los paquetes de Python de la API (`api/requirements.txt` y `api/requirements-dev.txt`). Los paquetes de Flutter (pub.dev) y las imágenes de Docker se agregan aquí en C1 y B21, cada uno con la misma información.

Estado de la revisión (B1): las 11 versiones se instalaron sin errores y `pip-audit` no encontró vulnerabilidades conocidas (2026-11-27, Windows, Python 3.13). `ruff`, `pytest --cov` y `bandit` también pasaron. Ver «Cómo repetir la verificación».

## Paquetes de la API (`requirements.txt`)

| Paquete | Versión | Fuente oficial | Para qué se usa | Tarea |
|---|---|---|---|---|
| fastapi | 0.165.0 | [pypi.org/project/fastapi](https://pypi.org/project/fastapi/) · [github.com/fastapi/fastapi](https://github.com/fastapi/fastapi) | API REST y documentación OpenAPI | B10, B12 |
| uvicorn | 0.54.0 | [pypi.org/project/uvicorn](https://pypi.org/project/uvicorn/) · [uvicorn.dev](https://uvicorn.dev/) | Servidor que ejecuta la API | B10 |
| psycopg[binary] | 3.3.9 | [pypi.org/project/psycopg](https://pypi.org/project/psycopg/) · [pypi.org/project/psycopg-binary](https://pypi.org/project/psycopg-binary/) · [github.com/psycopg/psycopg](https://github.com/psycopg/psycopg) | Conexión a PostgreSQL con DB-API 2.0 (`psycopg` trae el controlador y `[binary]` la biblioteca libpq ya compilada) | B9, B10 |
| pymongo | 4.19.0 | [pypi.org/project/pymongo](https://pypi.org/project/pymongo/) · [github.com/mongodb/mongo-python-driver](https://github.com/mongodb/mongo-python-driver) | Lecturas de sensores en MongoDB | B14 |
| pandas | 3.0.5 | [pypi.org/project/pandas](https://pypi.org/project/pandas/) · [pandas.pydata.org](https://pandas.pydata.org/) | Limpieza y análisis de datos | B8, B16 |
| matplotlib | 3.11.2 | [pypi.org/project/matplotlib](https://pypi.org/project/matplotlib/) · [matplotlib.org](https://matplotlib.org/) | Las tres gráficas del análisis | B16 |
| PyJWT | 2.15.0 | [pypi.org/project/PyJWT](https://pypi.org/project/PyJWT/) · [github.com/jpadilla/pyjwt](https://github.com/jpadilla/pyjwt) | Tokens JWT (HS256) | B6, B11 |
| cryptography | 50.0.1 | [pypi.org/project/cryptography](https://pypi.org/project/cryptography/) · [github.com/pyca/cryptography](https://github.com/pyca/cryptography) · [cryptography.io](https://cryptography.io/) | AES-256-GCM y firmas Ed25519 (`plantas/seguridad/cifrado.py` y `firmas.py`) | B18 |

Las contraseñas se protegen con `scrypt` de la biblioteca estándar (`hashlib`), así que no necesitan un paquete aparte.

## Herramientas de desarrollo (`requirements-dev.txt`)

| Paquete | Versión | Fuente oficial | Para qué se usa |
|---|---|---|---|
| pytest | 9.1.1 | [pypi.org/project/pytest](https://pypi.org/project/pytest/) · [docs.pytest.org](https://docs.pytest.org/) | Pruebas unitarias |
| pytest-cov | 7.1.0 | [pypi.org/project/pytest-cov](https://pypi.org/project/pytest-cov/) · [github.com/pytest-dev/pytest-cov](https://github.com/pytest-dev/pytest-cov) | Cobertura mínima de 60 % |
| ruff | 0.16.9 | [pypi.org/project/ruff](https://pypi.org/project/ruff/) · [github.com/astral-sh/ruff](https://github.com/astral-sh/ruff) | Estilo PEP 8 y errores comunes |
| bandit | 1.9.4 | [pypi.org/project/bandit](https://pypi.org/project/bandit/) · [github.com/PyCQA/bandit](https://github.com/PyCQA/bandit) | Análisis estático de seguridad del código |
| pip-audit | 2.10.1 | [pypi.org/project/pip-audit](https://pypi.org/project/pip-audit/) · [github.com/pypa/pip-audit](https://github.com/pypa/pip-audit) | Busca vulnerabilidades conocidas en las dependencias |

## Cómo se verificó cada paquete (2026-11-27)

- **Nombre y fuente:** se buscó cada paquete en pypi.org y se comparó el nombre exacto con el de la documentación oficial de la herramienta. Los de la tabla son los que publican los proyectos originales (PyCQA para bandit, PyPA para pip-audit, pytest-dev para pytest-cov, Astral para ruff).
- **Versión:** las 11 versiones de las tablas existen en PyPI y se instalaron con `pip install -r requirements-dev.txt` en un entorno virtual limpio (Windows, Python 3.13, pip 26.3). Antes de eso, pytest y ruff ya se habían ejecutado sobre `api/` en otro entorno. Cuando se escribió esto el código de uvicorn, pandas, matplotlib, PyJWT, fastapi y pymongo todavía no se usaba; PyJWT se usa desde B6 y pandas desde B8 (`numpy` lo instala pandas y no se importa directamente).
- **Nombres parecidos descartados:** al buscar aparecieron `fastapi-framework`, `fastapi-advanced`, `fastapi-sdk`, `banditrs`, `flake8-bandit`, `pytest-cov-exclude` y `pytest-cov-container`. No son los paquetes que necesitamos y no se usan. En el entorno de prueba también había `httpx2`, que no es `httpx`; cuando B10 necesite el cliente de pruebas de FastAPI se instala `httpx` y se verifica aquí.
- **Vulnerabilidades (`pip-audit`):** sin hallazgos. Ver la sección siguiente.

## Resultado de `pip-audit`

Corrido el 2026-11-27 por Andrea, en `api/` con el entorno virtual activo:

| Comando | Resultado |
|---|---|
| `pip-audit -r requirements.txt` | No known vulnerabilities found |
| `pip-audit -r requirements-dev.txt` | No known vulnerabilities found |

`pip-audit` revisó también las dependencias indirectas (por ejemplo `starlette`, `pydantic`, `numpy`, `requests`). Se vuelve a correr cada vez que cambie un requirements y antes de la entrega.

## Resultado de las herramientas de calidad

Corridas el 2026-11-27 por Andrea (Windows, Python 3.13.2), desde `api/`:

| Comando | Resultado |
|---|---|
| `ruff check .` | All checks passed |
| `ruff format --check .` | 8 files already formatted |
| `pytest --cov` | 6 pruebas en OK; cobertura 100 % (mínimo exigido: 60 %) |
| `bandit -c pyproject.toml -r plantas` | No issues identified (18 líneas) |

La cobertura de 100 % todavía no dice nada: los paquetes solo tienen docstrings y no hay instrucciones que medir. Se vuelve útil desde B2, cuando haya código, y es el número que el CI va a exigir.

## Cómo repetir la verificación

Desde la carpeta `api/`, con el entorno virtual activo:

```bash
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pip-audit -r requirements.txt
pip-audit -r requirements-dev.txt
pip list                         # confirma que las versiones coinciden con las de este documento
ruff check . && ruff format --check .
pytest
bandit -c pyproject.toml -r plantas
```

Si algún `pip install` falla porque una versión no existe, se corrige en el archivo de requisitos y en las tablas de arriba. `pip install` y `pip-audit` ya pasaron sin errores el 2026-11-27.

## Paquetes que faltan y se agregan con su tarea

Cada uno se verifica aquí en el mismo pull request que lo agrega, nunca antes.

| Paquete | Se agrega en | Nota |
|---|---|---|
| python-multipart, email-validator u otros que pida FastAPI | B10 a B12 | Solo si la tarea los necesita |

## psycopg (agregado en B9)

La decisión de usar psycopg 3 y no psycopg2 está en `docs/registro-decisiones.md` (D-02). Lo que se comprobó el 2026-12-01 en pypi.org:

| Comprobación | Resultado |
|---|---|
| Nombre | `psycopg` es el controlador y `psycopg-binary` su componente compilado; `pip install "psycopg[binary]"` instala los dos con versiones que coinciden |
| Versión | `psycopg` 3.3.9 y `psycopg-binary` 3.3.9, publicadas el 2026-11-12, las más recientes; sin versiones retiradas (yanked) |
| Python | Requiere 3.10 o más; el proyecto usa 3.11 o más |
| Windows | `psycopg_binary-3.3.9-cp313-cp313-win_amd64.whl` (Python 3.13 en Windows de 64 bits, como en nuestras computadoras) |
| Licencia | LGPL-3.0: se usa como biblioteca, sin modificarla |
| Procedencia | La versión 3.3.9 no trae atestaciones de procedencia ni se publicó con Trusted Publishing (lo avisa PyPI); es lo normal en este paquete y se compensa fijando la versión exacta y corriendo `pip-audit` |

Pendiente: correr `pip install -r requirements-dev.txt` y `pip-audit -r requirements.txt` con esta versión y anotar aquí el resultado.

## httpx2 (agregado en B10)

Es el cliente HTTP que usa `fastapi.testclient.TestClient` para probar la API sin levantar un servidor. Solo va en `requirements-dev.txt` (no en la imagen de producción). Se comprobó el 2026-12-01:

| Comprobación | Resultado |
|---|---|
| Nombre | `httpx2` en pypi.org. El código de `starlette/testclient.py` (Starlette 1.7, la que instala FastAPI 0.165.0) intenta primero `import httpx2` y solo si no está prueba con `httpx`; si no hay ninguno, pide `pip install httpx2` |
| Versión | 2.17.0, publicada el 2026-11-30, la más reciente; sin versiones retiradas |
| Python | Requiere 3.11 o más, igual que el proyecto |
| Origen | Continuación del proyecto HTTPX (autor original Tom Christie); hoy lo mantiene Pydantic Services Inc. (repositorio `github.com/pydantic/httpx2`) |
| Licencia | BSD-3-Clause |

Pendiente (Andrea): `pip install -r requirements-dev.txt` y `pip-audit -r requirements-dev.txt`; anotar aquí el resultado. FastAPI 0.165.0 trae `pydantic` y `starlette` como dependencias indirectas; `pip-audit` las revisa.

## Dependencias indirectas

Cada paquete trae otros (por ejemplo `pydantic` y `starlette` con FastAPI, y `numpy` con pandas). `pip-audit` revisa también esas. Cuando el proyecto esté estable se puede guardar `pip freeze` como `api/requirements.lock` para reproducir la instalación exacta.


## Revision de imagenes
| Componente | Imagen/Paquete | Fuente oficial | Para qué se usa |
|------------|----------------|----------------|-----------------|
|debian:12-slim| Imagen       |Docker Hub (hub.docker.com/_/debian)| Contenedor de debian para servidor|
|------------|----------------|----------------|-----------------|
|openssh-server|Paquete       |repositorios oficiales de Debian| generar y leer llaves para ssh|
|------------|----------------|----------------|-----------------|
| Ubuntu Server 24.04 LTS |Imagen|Canonical, Azure Marketplace|  Imagen publicada por Canonical; sistema actualizado con apt upgrade al crear la VM y unattended-upgrades activo|
|------------|----------------|----------------|-----------------|
|Docker Engine| Paquete apt  | https://download.docker.com/linux/ubuntu| Repositorio firmado: apt verifica cada paquete con la llave pública GPG de Docker|
|------------|----------------|----------------|-----------------|
|containerd.io|	Paquete app| Repositorio oficial de Docker| Dependencia de Docker Engine; misma verificación de firma|
|------------|----------------|----------------|-----------------|
|docker-compose-plugin| Paquete apt	| Repositorio oficial de Docker	|Necesario para el archivo de composición (lineamiento e.2)
|------------|----------------|----------------|-----------------|
| docker-buildx-plugin|	Paquete apt | Repositorio oficial de Docker	Instalado con Docker Engine|
|------------|----------------|----------------|-----------------|
| docker-ce-rootless-extras	|Paquete apt | Repositorio oficial de Docker | Dependencia recomendada de Docker Engine
|------------|----------------|----------------|-----------------|
|pigz| Paquete apt |Repositorio de Ubuntu | Dependencia de Docker para comprimir capas|
|------------|----------------|----------------|-----------------|
| unattended-upgrades | Paquete apt	| Repositorio de Ubuntu| Ya venía en la imagen; se dejó activo para parches de seguridad automáticos
|------------|----------------|----------------|-----------------|
|hello-world| Imagen Docker	Docker Hub | imagen oficial (library/hello-world)| Solo para comprobar la instalación; no forma parte del sistema
|------------|----------------|----------------|-----------------|
|debian:12-slim	12 |Imagen Docker | Docker Hub, imagen oficial (library/debian)	seguridad y vpn-centro	Imagen oficial; ya registrada en C10
|------------|----------------|----------------|-----------------|
wireguard-tools	VERSION	Paquete apt	Repositorio oficial de Debian 12	seguridad y vpn-centro	Paquete firmado de Debian; provee wg y wg-quick
|------------|----------------|----------------|-----------------|
iproute2	VERSION	Paquete apt	Repositorio oficial de Debian 12	seguridad y vpn-centro	Necesario para ip link y ip address
|------------|----------------|----------------|-----------------|
iputils-ping	VERSION	Paquete apt	Repositorio oficial de Debian 12	seguridad y vpn-centro	Para las pruebas de conectividad
|------------|----------------|----------------|-----------------|
iptables	VERSION	Paquete apt	Repositorio oficial de Debian 12	vpn-centro	Para el firewall del centro (C11)
|------------|----------------|----------------|-----------------|
Módulo wireguard del kernel	Incluido en el kernel	Módulo del sistema	Kernel de Ubuntu 24.04 en Azure y kernel de WSL2	VM y laptops	No se instala nada; solo se carga
|------------|----------------|----------------|-----------------|
| Flutter SDK | 3.47.0 (stable), Dart 3.13.0 | SDK | flutter.dev / github.com/flutter/flutter | Toda la app (Android, web y Windows) | Canal estable oficial; se fija esta versión para todo el equipo y el CI (C2) |
| `cupertino_icons` | 1.0.9 | Paquete pub.dev | pub.dev/packages/cupertino_icons (publicador verificado flutter.dev) | `dependencies` en `app/pubspec.yaml` | Viene con `flutter create`; íconos de estilo iOS |
| `flutter_lints` | 6.0.0 | Paquete pub.dev | pub.dev/packages/flutter_lints (publicador verificado flutter.dev) | `dev_dependencies` (solo desarrollo) | Reglas de estilo que usa `flutter analyze` |
| `flutter_test` | Incluido en el SDK | SDK | Parte de Flutter | `dev_dependencies` | Pruebas de widget |
| go_router | 18.1.5 | Rutas de la app, rutas protegidas por sesión y navegación por secciones | pub.dev (paquete oficial del equipo de Flutter) | C3 |
|------------|----------------|----------------|-----------------|
|actions/checkout|	|v4|	Descargar el repo en el CI
|------------|----------------|----------------|-----------------|
|actions/setup-python|	|v5| Python 3.12 en el CI
|------------|----------------|----------------|-----------------|
|subosito/flutter-action| |v2| Flutter 3.47.0 en el CI
|------------|----------------|----------------|-----------------|
|ruff| (de requirements-dev)|	|Estilo y formato PEP 8
|------------|----------------|----------------|-----------------|
|bandit| (de requirements-dev)|	Análisis estático de seguridad
|------------|----------------|----------------|-----------------|
|pip-audit	|(de requirements-dev)|	Vulnerabilidades conocidas en dependencias
|------------|----------------|----------------|-----------------|
|pytest-cov	|(de requirements-dev)|	Cobertura mínima de 60 %
| nftables | 1.0.6-2+deb12u2 | Paquete apt | Repositorio oficial de Debian 12 | seguridad y vpn-centro | Paquete firmado de Debian; reemplaza a iptables en vpn-centro (C11) |
|------------|----------------|----------------|-----------------|
|caddy	|VERSION_CADDY	|Imagen Docker	|Docker Hub, imagen oficial (library/caddy)	proxy-https en la VM	Imagen oficial; obtiene y renueva el certificado TLS
|------------|----------------|----------------|-----------------|
|python	|3.13-slim-bookworm (ver la tabla de imágenes de B21, más abajo)	|Imagen Docker	|Docker Hub, imagen oficial (library/python)	Base de api/Dockerfile	Imagen oficial; las dependencias de la API son las de api/requirements.txt, ya revisadas en B1


## Imágenes de Docker de la API y el laboratorio (agregado en B21)

Cada imagen es oficial (Docker Hub, namespace `library`) y lleva etiqueta con versión; ninguna usa `latest`.

| Imagen | Versión fijada | Fuente oficial | Para qué se usa | Dónde |
|---|---|---|---|---|
| python | `3.13-slim-bookworm` (Python 3.13 sobre Debian 12) | [hub.docker.com/_/python](https://hub.docker.com/_/python) | Base de la imagen de la API | `api/Dockerfile` |
| postgres | `16` | [hub.docker.com/_/postgres](https://hub.docker.com/_/postgres) | Nodos de PostgreSQL del laboratorio y de las 3 computadoras | `db/lab/docker-compose.yml`, `db/nodo/compose.yml` |
| mongo | `7.0` | [hub.docker.com/_/mongo](https://hub.docker.com/_/mongo) | MongoDB de cada región | `db/lab/docker-compose.yml` |
| debian | `12-slim` | [hub.docker.com/_/debian](https://hub.docker.com/_/debian) | Contenedores `seguridad` y `vpn-centro` (ya registrada arriba por C10) | `infra/docker/` |

Las etiquetas fijan la versión mayor y menor, pero una etiqueta se puede volver a publicar con parches nuevos. Para fijar la imagen **exacta** se guarda su huella (`digest`) después de descargarla:

```powershell
docker pull python:3.13-slim-bookworm
docker image inspect python:3.13-slim-bookworm --format '{{index .RepoDigests 0}}'
```

y se escribe en el `Dockerfile` como `python:3.13-slim-bookworm@sha256:<huella>`.

**Verificación en Docker Hub.** Andrea abrió en `hub.docker.com` la página de las cuatro imágenes de la tabla (python, postgres, mongo y debian) y en todas vio la insignia «Docker Official Image» (comprobado el 2026-12-05). Además, la construcción de B21 en su computadora descargó `python:3.13-slim-bookworm` y el laboratorio ya había descargado `postgres:16` y `mongo:7.0`, así que esas etiquetas existen. No se anotó la huella (digest): las etiquetas se mueven con cada actualización de seguridad; para fijarla, `docker buildx imagetools inspect python:3.13-slim-bookworm`.
|python	|VERSION_PYTHON (3.12-slim)	|Imagen Docker	|Docker Hub, imagen oficial (library/python)	Base de api/Dockerfile	Imagen oficial; las dependencias de la API son las de api/requirements.txt, ya revisadas en B1
|------------|----------------|----------------|-----------------|
| fail2ban | 1.0.2-3ubuntu0.1 | Bloquear IP con intentos fallidos de SSH y de inicio de sesión en la API (VM de Azure) | Repositorio oficial de Ubuntu 24.04 | C16 |
| http | 1.6.0 | Cliente HTTP para consumir la API (JSON, token, tiempo límite); MockClient para pruebas sin red | pub.dev (paquete oficial del equipo de Dart) | C13 |
| sqflite | 2.4.6 | Caché local en SQLite en Android (datos para ver sin conexión) | pub.dev (Tekartik, el paquete de SQLite más usado en Flutter) | C14 |
| shared_preferences | 2.5.6 | Caché en web y escritorio, y sesión guardada (token y correo) | pub.dev (paquete oficial del equipo de Flutter) | C14 |
| mobile_scanner | 7.5.0 | Escanear etiquetas QR con la cámara (Android y web); pide el permiso y avisa si se niega | pub.dev (juliansteenbakker, el escáner de códigos más usado en Flutter) | C15 |
| qr_flutter | 4.1.0 | Dibujar la etiqueta QR de cada planta | pub.dev | C15 |

## cryptography (agregado en B18)

La API necesita AES-GCM y Ed25519, que la biblioteca estándar de Python no trae (`hashlib`, `hmac` y `secrets` solo dan resúmenes, HMAC y números aleatorios). Se eligió `cryptography` porque la mantiene el proyecto PyCA (Python Cryptographic Authority) y es la que usan otras herramientas conocidas, en lugar de implementar los algoritmos a mano o usar paquetes parecidos (por ejemplo `pycrypto`, abandonado).

| Comprobación | Resultado |
|---|---|
| Nombre exacto | `cryptography` (no `crypto`, `cryptograph` ni `python-cryptography`, que son otros paquetes) |
| Fuente | pypi.org/project/cryptography y github.com/pyca/cryptography |
| Versión fijada | 50.0.1 (la que se usó para desarrollar y probar en `api/`) |
| Instalación | Trae ruedas (`wheels`) ya compiladas; no pide compilador |
| `pip-audit` | Lo corre el CI en cada push (`requirements-dev.txt` incluye `requirements.txt`) |

**Verificado por Andrea en pypi.org:** la versión 50.0.1 existe, la publica «The Python Cryptographic Authority and individual contributors» (cryptography-dev@python.org), se subió el 2026-08-25 y no está marcada como retirada (`yanked: False`). Los datos salen de la dirección oficial https://pypi.org/pypi/cryptography/50.0.1/json y quedaron en `docs/evidencias/b18_firma_respaldo.txt`.
| lynis | 3.0.9 (apt de Ubuntu 24.04) | VM de Azure | Auditoría de hardening antes y después (C17) |
| auditd | apt de Ubuntu 24.04 | VM de Azure | Registro de auditoría de secretos, SSH, fail2ban, usuarios y Docker (C17) |
| debsums | apt de Ubuntu 24.04 | VM de Azure | Verificar que los archivos instalados no se alteraron (C17) |
| apt-show-versions | apt de Ubuntu 24.04 | VM de Azure | Inventario de versiones de paquetes (C17) |
| jasonish/suricata | 7.0 (Suricata 7.0.17) | Contenedor `ids-suricata` en la VM | IDS sobre `wg0` del centro (C17) |
| nicolaka/netshoot | latest (temporal) | Contenedor temporal | tcpdump y ping de diagnóstico; se borra al terminar (C17) |
| instrumentisto/nmap | latest, Nmap 7.98 (temporal) | Contenedor temporal en un nodo | Escaneo de prueba para el IDS (C17) |
