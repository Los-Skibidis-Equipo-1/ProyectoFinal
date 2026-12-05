# Despliegue con Docker Compose (B21)

Cómo se levanta la API y, en una sola computadora, todo el sistema. Los
archivos son:

| Archivo | Para qué |
|---|---|
| `api/Dockerfile` y `api/.dockerignore` | Imagen de la API (Python 3.13, usuario sin privilegios) |
| `docker-compose.yml` | La API y, con el perfil `proxy`, el proxy HTTPS |
| `docker-compose.laboratorio.yml` | Conecta la API a los 6 contenedores de `db/lab/` (una sola computadora) |
| `docker-compose.azure.yml` | **Propuesta sin probar** para la VM de Azure (sección 4) |
| `.env.example` | Todas las variables, con valores de mentira |

Los nodos de datos **no** están en el compose de la raíz: cada nodo corre su
propio compose en la computadora de su responsable (`db/nodo/compose.yml`,
A10). Para trabajar todo en una computadora (laboratorio y plan B de E3) se
usa `db/lab/`.

## 1. Requisitos

- Windows 10/11 con **Docker Desktop** abierto (con WSL 2). Compose **2.24 o
  más nuevo** (`docker compose version`).
- **Git** y **PowerShell**.
- **Python 3.10 o más nuevo** en la computadora (solo lo usa `iniciar_lab.ps1`
  para generar datos y para crear tus llaves).
- Unos 8 GB de RAM libres y 5 GB de disco para las imágenes y los datos.
- Puertos libres en `127.0.0.1`: 5441 a 5443 (PostgreSQL), 27041 a 27043
  (MongoDB) y 8000 (la API).

## 2. Una computadora, todo el sistema (laboratorio)

Sigue los pasos en orden, en PowerShell, desde la carpeta del repositorio.

1. **Crea tu `.env`**: `Copy-Item .env.example .env`. El archivo `.env` no se
   sube a git (está en `.gitignore`); nunca lo pegues en un chat.
2. **Ponle valores reales.** Abre `.env` y cambia **todos** los
   `cambiar_...`:
   - Contraseñas (`POSTGRES_PASSWORD`, `PG_PASS_ADMIN`, `PG_PASS_API`,
     `PG_PASS_REPORTES`, `PG_PASS_REPLICA`, `MONGO_INITDB_ROOT_PASSWORD`,
     `MONGO_PASS_API`): una distinta cada una.
   - Llaves (`JWT_SECRET`, `CORREO_HMAC_KEY`, `DISPOSITIVO_HMAC_KEY`): las
     tres **distintas** entre sí y de 32 caracteres o más. Una forma de crear
     cada una:
     ```powershell
     python -c "import secrets; print(secrets.token_urlsafe(48))"
     ```
   - Los nombres de los nodos se quedan como en `.env.example`
     (`NODO_NORTE_HOST=pg-norte`, `MONGO_NORTE_HOST=mongo-norte`, etc.).
     Las líneas `#API_NODO_...` y `#API_MONGO_...` se quedan **comentadas**:
     son para cuando la API corre directo en Windows, no en Docker.
   - `API_ENTORNO=desarrollo` si vas a probar con una página web local.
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
| `network plantas-lab declared as external, but could not be found` | No se levantó el laboratorio | Corre el paso 3 primero |
| `/salud` no responde pero el contenedor está `healthy` | Usaste `localhost` | Usa `127.0.0.1` |
| `Connection refused` a `pg-norte` en el log | Los nodos aún no terminan de arrancar | Espera a que `docker ps` los muestre `healthy` |
| `unknown tag !reset` | Compose antiguo | Actualiza Docker Desktop |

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

## 4. Servidor de Azure (propuesta, pendiente de Chris)

En la VM (C21) deben correr la API, el proxy, la web de Flutter y la VPN
(`infra/wireguard/azure/compose.yml`). Dos cosas dependen de Chris y por eso
esta sección es una **propuesta sin probar**:

1. **Cómo llega la API a los nodos (C9).** Los nodos están en la VPN
   (`10.10.0.2` a `.4`) y el túnel vive dentro del contenedor `vpn-centro`,
   no en la VM. `docker-compose.azure.yml` propone que la API comparta la red
   de ese contenedor (`network_mode: "container:vpn-centro"`), como ya hace
   `db/nodo/compose.yml` con `seguridad`. En el `.env` de la VM los hosts son
   las IP de la VPN (`NODO_NORTE_HOST=10.10.0.2`, `MONGO_NORTE_HOST=10.10.0.2`,
   etc.).
2. **El proxy y el firewall (C12 y C11).** El perfil `proxy` apunta a
   `infra/proxy/nginx.conf`, que todavía no existe. Cuando exista, el firewall
   de C11 y el NSG de Azure deben dejar entrar **443** (hoy el NSG de
   `docs/red.md` solo abre 22 para el administrador, 443 y 51820/udp; el 80 no
   está abierto, así que el proxy debe responder solo por HTTPS) y el proxy
   debe llegar a la API.
3. **Memoria de la VM.** La VM (`Standard_B2ats_v2`) tiene 1 GiB de RAM más
   2 GiB de swap (`docs/red.md`, sección 7). La API, el proxy y la VPN deben
   caber ahí: con la imagen de Python y uvicorn de un solo proceso conviene
   medir con `docker stats` antes de la evaluación; si falta memoria, se
   cambia el tamaño de la VM (costo en créditos: avisar al equipo).

Pasos previstos cuando Chris confirme:

```bash
# En la VM, con vpn-centro ya arriba y el .env con valores reales
docker compose -f docker-compose.yml -f docker-compose.azure.yml up -d --build api
docker compose --profile proxy up -d proxy
```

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
  con la API sin pasar por el proxy HTTPS.
- **¿Qué falta para `docker compose up` «en una máquina limpia»?** Los nodos
  de datos necesitan sus scripts de instalación (`iniciar_lab.ps1`), por eso el
  laboratorio son dos comandos y no uno.
