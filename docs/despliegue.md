# Despliegue con Docker Compose (B21)

Cómo se levanta la API y, en una sola computadora, todo el sistema. Los
archivos son:

| Archivo | Para qué |
|---|---|
| `api/Dockerfile` y `api/.dockerignore` | Imagen de la API (Python 3.13, usuario sin privilegios). **La misma imagen** sirve en el laboratorio y en Azure |
| `docker-compose.yml` | La API para una computadora (puerto solo en `127.0.0.1`) |
| `docker-compose.laboratorio.yml` | Conecta la API a los 6 contenedores de `db/lab/` (una sola computadora) |
| `db/lab/crear_env.ps1` | Crea o completa tu `.env` con contraseñas y llaves aleatorias |
| `infra/wireguard/azure/compose.yml` | **La VM de Azure** (Chris, C12): VPN, firewall, proxy HTTPS (Caddy) y esta misma imagen de la API. Sección 4 |
| `.env.example` | Todas las variables, con valores de mentira |

Los nodos de datos **no** están en el compose de la raíz: cada nodo corre su
propio compose en la computadora de su responsable (`db/nodo/compose.yml`,
A10). Para trabajar todo en una computadora (laboratorio y plan B de E3) se
usa `db/lab/`.

## 1. Requisitos

- Windows 10/11 con **Docker Desktop** abierto (con WSL 2). Se usa Compose v2:
  el comando es `docker compose` (con espacio); se comprueba con
  `docker compose version`.
- **Git** y **PowerShell**.
- **Python 3.10 o más nuevo** en la computadora (solo lo usa `iniciar_lab.ps1`
  para generar datos y para crear tus llaves).
- Unos 8 GB de RAM libres y 5 GB de disco para las imágenes y los datos.
- Puertos libres en `127.0.0.1`: 5441 a 5443 (PostgreSQL), 27041 a 27043
  (MongoDB) y 8000 (la API).

## 2. Una computadora, todo el sistema (laboratorio)

Sigue los pasos en orden, en PowerShell, desde la carpeta del repositorio.

1. **Crea tu `.env`** con contraseñas y llaves aleatorias (no muestra los
   valores y no se sube a git):
   ```powershell
   powershell -ExecutionPolicy Bypass -File db\lab\crear_env.ps1
   ```
   - Si **no** tenías `.env`, lo crea completo desde `.env.example`.
   - Si **ya** tenías uno, no cambia nada de lo que tiene (cambiar la
     contraseña de una base que ya existe la deja inservible) y solo agrega lo
     que le falta a la API en Docker, como `CIFRADO_LLAVE`.
   - `-Forzar` lo reemplaza entero (deja antes una copia en `.env.bak`).
   - `CIFRADO_LLAVE` es la llave que cifra las notas de los cuidados (B18). Si
     se pierde, las notas ya guardadas no se pueden leer: **guarda una copia
     privada**. Si la dejas vacía, la API arranca pero se niega a guardar notas.
2. **Revisa el `.env`** (opcional) si quieres cambiar algo a mano:
   - Los nombres de los nodos se quedan como en `.env.example`
     (`NODO_NORTE_HOST=pg-norte`, `MONGO_NORTE_HOST=mongo-norte`, etc.).
     Las líneas `#API_NODO_...` y `#API_MONGO_...` se quedan **comentadas**:
     son para cuando la API corre directo en Windows, no en Docker.
   - `API_ENTORNO=desarrollo` si vas a probar con una página web local.
   - Si prefieres crear a mano una llave, por ejemplo la del JWT:
     `python -c "import secrets; print(secrets.token_urlsafe(48))"`. La de las
     notas **no** se crea así: desde `api\` y con el entorno virtual activo,
     `python -m plantas.seguridad.cifrado generar-llave`.
3. **Levanta los nodos de datos** (unos 3 minutos; con `-Datos` unos 5 más):
   ```powershell
   powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1
   ```
   Al final debe decir que todo salió bien y deja evidencias en
   `docs\evidencias\`.
4. **Levanta la API:**
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --build
   ```
   La primera vez descarga la imagen de Python y construye la API (1 a 3
   minutos).
5. **Comprueba que está viva** (usa `127.0.0.1`, no `localhost`):
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml ps
   Invoke-RestMethod http://127.0.0.1:8000/salud
   ```
   `ps` debe mostrar `plantas-api` en `healthy` y `/salud` responde un JSON
   con el estado. La documentación interactiva de la API está en
   `http://127.0.0.1:8000/docs`.
6. **Apagar:**
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml down
   docker compose -f db\lab\docker-compose.yml --env-file .env down
   ```
   (Agrega `-v` al segundo solo si quieres **borrar** los datos del laboratorio.)

### Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `required variable JWT_SECRET is missing a value` | Falta esa variable en `.env` | Agrégala (el mensaje dice cuál) |
| `plantas-api` reinicia sin parar; `docker logs plantas-api` dice «Configuración inválida en …» | Una llave es débil, igual a otra o sigue con el valor de ejemplo | Cambia la que diga el mensaje (nunca muestra su valor) |
| `password authentication failed for user "postgres"` al correr `iniciar_lab.ps1` (prueba A11) | Hay un laboratorio de otro clon y el `.env` de este es distinto: la contraseña quedó guardada en el volumen | Copia el `.env` del clon original a este, o usa solo ese clon. No uses `down -v` si no quieres borrar los datos |
| `Invoke-RestMethod` dice «la conexión se cerró inesperadamente» | La API aún arranca o está reiniciando | Espera a `(healthy)` en `docker ps`; si dice `Restarting`, lee `docker logs plantas-api --tail 40` |
| `network plantas-lab declared as external, but could not be found` | No se levantó el laboratorio | Corre el paso 3 primero |
| `/salud` no responde pero el contenedor está `healthy` | Usaste `localhost` | Usa `127.0.0.1` |
| `Connection refused` a `pg-norte` en el log | Los nodos aún no terminan de arrancar | Espera a que `docker ps` los muestre `healthy` |
| `/salud` responde en el contenedor pero no desde Windows | El comando de la API volvió a `127.0.0.1` | En `docker-compose.yml` el `command` debe tener `--host 0.0.0.0` (el puerto sigue cerrado hacia afuera por el `127.0.0.1:` de `ports`) |

## 3. Qué trae la imagen de la API y por qué

- **Imagen base oficial** `python:3.13-slim-bookworm` (Docker Hub,
  `library/python`), Debian 12 como las otras imágenes del proyecto. Está
  registrada en `docs/dependencias.md`.
- **Dos etapas**: en la primera se instalan las dependencias de
  `requirements.txt` (versiones fijas, verificadas en B1); la imagen final
  solo recibe el entorno ya instalado y el paquete `plantas/`. No lleva pruebas,
  `pytest`, `ruff`, `bandit`, ejemplos ni el `.env`.
- **Usuario sin privilegios** (`plantas`, uid 10001): un fallo de la API no
  da acceso de administrador dentro del contenedor.
- **Un solo Dockerfile para dos usos.** El arranque por defecto es el de
  Chris para Azure (`--host 127.0.0.1 --root-path /api --proxy-headers`): lo
  más cerrado posible. El laboratorio lo cambia a propósito con `command:` en
  `docker-compose.yml` (`--host 0.0.0.0`, sin `--root-path` ni
  `--proxy-headers`: sin proxy, esa cabecera la podría falsificar cualquiera).
  Así, si alguien olvida el `command`, el error es «no responde» y no «quedó
  abierta a la red».
- **Compose agrega**: sistema de archivos de solo lectura (solo se escribe en
  `/tmp` y en el volumen de la bitácora de accesos), `cap_drop: ALL`,
  `no-new-privileges` y el puerto publicado solo en `127.0.0.1`.
- **Secretos**: ninguno está en la imagen ni en el repositorio. Compose los
  toma de `.env` y le pasa a la API **solo** las que necesita (no recibe las
  contraseñas de administración ni las de reportes ni la de MongoDB root).
  Si falta una llave obligatoria, `docker compose` ni arranca y la API falla
  al iniciar, no en la primera petición.
- **Salud**: el `HEALTHCHECK` consulta `/salud`, que no toca las bases de
  datos; solo dice que el proceso responde.

## 4. Servidor de Azure (lo arma Chris, C12)

La VM no usa los compose de la raíz. Usa `infra/wireguard/azure/compose.yml`,
que levanta tres contenedores en **la misma red** (la de `vpn-centro`):

| Contenedor | Qué hace |
|---|---|
| `vpn-centro` | Centro de la VPN y firewall (C9, C11). Publica solo 443/tcp y 51820/udp |
| `api` | Esta misma imagen (`api/Dockerfile`), con las variables de `/etc/skibidis/api.env` |
| `proxy-https` | Caddy: HTTPS en el 443 y le pasa `/api/*` a la API en `127.0.0.1:8000` |

Por eso el `CMD` del Dockerfile escucha solo en `127.0.0.1`: en esa red solo
Caddy le habla, y desde la VPN y el firewall nadie más llega al 8000.

Lo que hizo B21 para esto:

- **Una sola imagen.** Se unió la propuesta de Chris con la de B21 (dos
  etapas, `HEALTHCHECK`, `MPLBACKEND=Agg`, sin pip en la imagen final). El
  compose de Azure no cambió: sigue construyendo `api/` y usando el `CMD`.
- **`CIFRADO_LLAVE` en `api.env.ejemplo`.** Sin ella la API de Azure arranca
  pero no guarda notas. La llave real se crea y se pega en `/etc/skibidis/api.env`
  (permisos 600), nunca en el chat ni en el repositorio.

Pendiente en la VM, que la IA no pudo probar:

1. **Construir y levantar** con `sudo docker compose up -d --build` desde
   `infra/wireguard/azure` (lo hace Chris, C21) y comprobar `docker ps` con la
   API en `healthy`.
2. **Memoria.** La VM (`Standard_B2ats_v2`) tiene 1 GiB de RAM más 2 GiB de
   swap (`docs/red.md`, sección 7) para VPN, Caddy y la API. Medir con
   `docker stats` antes de la evaluación; si falta memoria, se cambia el
   tamaño de la VM (cuesta créditos: avisar al equipo).
3. **Variables.** `api.env` usa `API_NODO_<NOMBRE>_HOST` (IP de la VPN, p. ej.
   `10.10.0.2`); el código las lee primero y, si faltan, usa `NODO_<NOMBRE>_HOST`
   (lo que usa el laboratorio).

## 5. Cómo se defiende

- **¿Por qué la API no está dentro de los nodos?** Cada nodo es de una
  persona y de una región; la API es una sola, atiende a todas las regiones y
  decide a qué nodo ir por la región que trae el token.
- **¿Por qué no `env_file: .env`?** Entregaría a la API las contraseñas de
  administración de PostgreSQL y la de root de MongoDB. Con la lista de
  `environment:` la API solo tiene lo mínimo.
- **¿Por qué dos etapas?** La imagen final es más pequeña y no tiene pip ni
  compiladores que un atacante podría usar.
- **¿Por qué el puerto 8000 solo en `127.0.0.1`?** Nadie de fuera debe hablar
  con la API sin pasar por el proxy HTTPS. En Azure lo garantiza la red
  compartida con Caddy; en el laboratorio, el `127.0.0.1:` del `ports`.
- **¿Qué falta para `docker compose up` «en una máquina limpia»?** Los nodos
  de datos necesitan sus scripts de instalación (`iniciar_lab.ps1`), por eso el
  laboratorio son dos comandos y no uno.
