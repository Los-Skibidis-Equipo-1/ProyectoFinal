# Sistema casero de registro y cuidado de plantas con sensores

Una aplicación para llevar el cuidado de tus plantas sin que se te olvide nada. Registras tus plantas, anotas cuándo las riegas o las fertilizas, consultas qué necesita cada especie y recibes recordatorios y alertas. Con sensores de humedad y de ambiente, el sistema también avisa cuando una planta necesita agua. Está pensada para casas, departamentos, oficinas y patios de todo México.

Proyecto Integrador del Equipo 01 «Los Skibidis», Ingeniería en Sistemas Computacionales, UAA, 7.º semestre. Reúne cuatro materias: Ingeniería de Datos I, Seguridad en Sistemas de Cómputo, Programación de Dispositivos Móviles y Programación en Python.

## Equipo

| Integrante | GitHub | Componente que defiende |
|---|---|---|
| Alexa Yalee Sánchez Tejeda | [alexayalee](https://github.com/alexayalee) | Datos: esquema, fragmentación y réplica, MongoDB, datos sintéticos |
| Andrea Guadalupe Pérez Jiménez | [AndreaPrz28](https://github.com/AndreaPrz28) | Python y Seguridad (aplicación): API, análisis con pandas, roles, criptografía |
| Christopher Orlando Jáuregui Rangel | [chrisorJR09](https://github.com/chrisorJR09) | Flutter e infraestructura segura: app, VPN, SSH, firewall, detección de intrusos, integración continua |

## Tecnologías

- **Bases de datos:** PostgreSQL (datos de usuarios, plantas y cuidados) y MongoDB (lecturas de sensores).
- **API:** Python con FastAPI.
- **Aplicación:** Flutter, con una misma base de código para Android, web y Windows.
- **Infraestructura:** Docker y Docker Compose, con una VPN WireGuard entre los nodos.
- **Control de versiones:** Git y GitHub.

## Arquitectura general

El sistema corre en tres nodos, uno por computadora y todos en contenedores: Norte, Centro y Sur. Los datos personales de los usuarios y las lecturas de los sensores se reparten entre los nodos según la región del usuario. El catálogo de especies es igual en todos, porque cualquier nodo debe poder consultarlo. Los nodos se comunican por una VPN cifrada, y cada región se replica en otro nodo para que el sistema siga funcionando si uno se cae. La distribución exacta de los estados entre las regiones se está definiendo.

## Estructura del repositorio

| Carpeta | Contenido | Responsable |
|---|---|---|
| `db/` | Esquema SQL, procedimientos, triggers, roles y pruebas | Alexa |
| `api/` | API en Python, lógica del dominio y pruebas | Andrea |
| `app/` | Aplicación Flutter | Chris |
| `infra/` | VPN, SSH, firewall, contenedores y detección de intrusos | Chris |
| `docker-compose.yml` y complementos | La API y el proxy; el complemento de laboratorio y la propuesta para Azure (ver `docs/despliegue.md`) | Andrea |
| `docs/` | Documentación, bitácora de IA, registro de decisiones y evidencias | Todos |
| `.github/` | Integración continua y plantilla de pull requests | Chris |

## Cómo trabajamos

- Cada tarea es un issue con responsable, criterios de terminado y etiquetas, agrupadas por fases en los hitos del repositorio.
- Una rama por tarea, con nombre descriptivo: `feature/`, `fix/`, `docs/` o `test/`.
- Todo cambio entra por un pull request. Lo revisa otro integrante: Alexa revisa a Andrea, Andrea revisa a Chris y Chris revisa a Alexa.
- Si se usó IA, el commit termina con `IA: asistido` o `IA: generado y revisado`, y se anota en `docs/bitacora-ia.md`.
- No se suben contraseñas, llaves ni certificados. Las variables de configuración van en un archivo `.env` local, y `.env.example` muestra cuáles son.

## Requisitos

- Windows 10/11 con Docker Desktop abierto (Compose v2), Git, PowerShell y Python 3.10 o más nuevo.
- Unos 8 GB de RAM libres y 5 GB de disco. Puertos libres en `127.0.0.1`: 5441 a 5443, 27041 a 27043 y 8000.

## Cómo ejecutarlo (una sola computadora)

1. `powershell -ExecutionPolicy Bypass -File db\lab\crear_env.ps1` crea tu `.env` con contraseñas y llaves aleatorias (no se sube a git; si ya tienes uno, solo le agrega lo que falta). **Lee lo que imprime:** si dice que una variable «está vacía o con el valor de ejemplo», cámbiala a mano en `.env` (la API no arranca con `JWT_SECRET` de ejemplo). Si ya tienes el laboratorio levantado desde otro clon, usa **el mismo `.env`**: los contenedores y volúmenes tienen nombres fijos y con otra contraseña los nodos no te dejan entrar. Detalles: `docs/despliegue.md`, sección 2.
2. Nodos de datos: `powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1`
3. API: `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --build`
4. Espera a que `docker ps --filter name=plantas-api` muestre `(healthy)` (unos segundos; si dice `Restarting`, mira `docker logs plantas-api --tail 40` y la tabla de errores de `docs/despliegue.md`) y comprueba: `Invoke-RestMethod http://127.0.0.1:8000/salud`
5. Apagar: `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml down` y `docker compose -f db\lab\docker-compose.yml --env-file .env down`

Los pasos completos, los errores comunes y el despliegue en Azure están en `docs/despliegue.md`.

## Documentación

| Documento | De qué trata |
|---|---|
| `docs/despliegue.md` | Cómo levantar la API con Docker y en una sola computadora |
| `docs/red.md` | Red, VPN, VM de Azure, presupuesto y plan B |
| `docs/registro-decisiones.md` | Decisiones de diseño (D-01 en adelante) con sus alternativas |
| `docs/dependencias.md` | Paquetes e imágenes con su fuente oficial y versión fija |
| `docs/bitacora-ia.md` | Qué se hizo con ayuda de IA y cómo se verificó |
| `docs/seguridad/` | Seguridad: criptografía, bitácora de accesos, hackeo ético y sus evidencias |
| `docs/datos/` y `docs/evidencias/` | Requerimientos de datos y evidencias de las pruebas |
| `docs/app-api.md`, `docs/arquitectura-app.md` y `docs/pruebas-app.md` | Cómo la app usa la API, su arquitectura y sus pruebas |

## Estado

En desarrollo.

## Usar la app

| Plataforma | Dónde |
|---|---|
| **Web** | **https://skibidis-plantas.chilecentral.cloudapp.azure.com/** |
| **Android** (APK) | [Releases](https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/releases), archivo `skibidis-plantas-vX.Y.Z.apk` |
| **Windows** (app nativa) | [Releases](https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/releases), archivo `skibidis-plantas-windows-vX.Y.Z.zip` |

La API está en la misma dirección, bajo `/api` (por ejemplo, `/api/salud`).
Instalación, verificación de las descargas y cómo construir una versión nueva: [`docs/distribucion-app.md`](docs/distribucion-app.md).
En desarrollo. Cada componente tiene su responsable arriba; el avance de cada tarea está en los issues del repositorio y las evidencias de lo que ya se probó, en `docs/evidencias/`. La aplicación de Flutter está en `app/` (Android, web y Windows) y se conecta a la API por HTTPS; sus instrucciones están en `app/README.md`.

Las pruebas de la API se corren con `cd api` y `python -m pytest` (necesitan `pip install -r requirements-dev.txt`).
