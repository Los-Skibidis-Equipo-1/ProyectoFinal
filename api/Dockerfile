# B21 · Imagen de la API de plantas.
# Construir (desde la raíz del repositorio):  docker compose build api
# Imagen base oficial de Docker Hub (library/python), Debian 12 como las
# demás imágenes del proyecto. Para fijarla por completo, después de la
# primera descarga se puede agregar su huella (digest); ver README.
ARG PYTHON_IMAGEN=python:3.13-slim-bookworm

# --- Etapa 1: instala las dependencias en un entorno virtual aparte -------
FROM ${PYTHON_IMAGEN} AS construccion
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Solo requirements.txt: pytest, ruff, bandit, etc. no van en la imagen.
COPY requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt

# --- Etapa 2: imagen final, sin pip ni caché de instalación --------------
FROM ${PYTHON_IMAGEN}
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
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
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=3).status == 200 else 1)"]
# --factory: la aplicación se arma al arrancar con las variables de entorno
# y falla de inmediato si falta una llave o es débil.
CMD ["uvicorn", "plantas.web.principal:crear_app_desde_entorno", "--factory", "--host", "0.0.0.0", "--port", "8000"]
