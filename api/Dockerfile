# Imagen de la API de plantas (B21, sobre la propuesta de Chris de C12).
#
# Construir (desde la raíz del repositorio):  docker compose build api
# La misma imagen sirve para los dos usos y solo cambia el comando de arranque:
#   - VM de Azure (infra/wireguard/azure/compose.yml): detrás de Caddy, usa el
#     CMD de abajo tal cual (solo 127.0.0.1, --root-path /api).
#   - Laboratorio / una sola computadora (docker-compose.yml): el compose
#     reemplaza el comando para escuchar en 0.0.0.0 dentro de su red.
#
# Imagen base oficial de Docker Hub (library/python), Debian 12 como las
# demás imágenes del proyecto. Para fijarla por completo, después de la
# primera descarga se puede agregar su huella (digest); ver docs/despliegue.md.
ARG PYTHON_IMAGEN=python:3.13-slim-bookworm

# --- Etapa 1: instala las dependencias en un entorno virtual aparte -------
FROM ${PYTHON_IMAGEN} AS construccion
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Solo requirements.txt: pytest, ruff, bandit, etc. no van en la imagen.
# Se copia primero para que la caché se reutilice si solo cambia el código.
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

# --- Etapa 2: imagen final, sin pip ni caché de instalación --------------
FROM ${PYTHON_IMAGEN}
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib
# Usuario sin privilegios: si alguien vulnera la API, no es root.
RUN groupadd --system --gid 10001 plantas \
    && useradd --system --uid 10001 --gid plantas --no-create-home \
        --shell /usr/sbin/nologin plantas \
    && mkdir -p /var/log/plantas \
    && chown plantas:plantas /var/log/plantas
COPY --from=construccion /opt/venv /opt/venv
# Solo el paquete: ni pruebas ni ejemplos entran a la imagen.
COPY --chown=root:root plantas /app/plantas
WORKDIR /app
USER plantas
EXPOSE 8000
# /salud no consulta bases de datos: solo dice que el proceso responde.
# Se consulta por 127.0.0.1 porque el proceso corre en esta misma red.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=3).status == 200 else 1)"]
# Arranque por defecto (el de Chris para Azure):
#   --factory: la aplicación se arma al arrancar con las variables de entorno
#     y falla de inmediato si falta una llave o es débil.
#   127.0.0.1: la API comparte la red de vpn-centro y solo Caddy le habla.
#   --root-path /api: Caddy la publica en https://<dominio>/api/...
#   --proxy-headers: la bitácora de accesos registra la IP real del cliente.
# Es el valor MÁS CERRADO a propósito: quien necesite otra cosa (el
# laboratorio) lo cambia a propósito en su compose, no al revés.
CMD ["uvicorn", "plantas.web.principal:crear_app_desde_entorno", "--factory", \
     "--host", "127.0.0.1", "--port", "8000", \
     "--root-path", "/api", \
     "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]
