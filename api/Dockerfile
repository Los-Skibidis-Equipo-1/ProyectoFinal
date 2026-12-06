# Imagen de la API (B10 en adelante) para correr en la VM de Azure detrás de Caddy (C12).
# Propuesta de Chris para revisión de Andrea (responsable de la API).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg

WORKDIR /app

# Dependencias primero (se reutilizan en la caché si solo cambia el código).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY plantas ./plantas

# La API no corre como root.
RUN useradd --create-home --uid 10001 api
USER api

# Solo escucha en 127.0.0.1: comparte la red de vpn-centro y únicamente Caddy le habla.
# --root-path /api: Caddy la publica en https://<dominio>/api/...
# --proxy-headers: la bitácora de accesos registra la IP real del cliente que manda Caddy.
EXPOSE 8000
CMD ["uvicorn", "plantas.web.principal:crear_app_desde_entorno", "--factory", \
     "--host", "127.0.0.1", "--port", "8000", \
     "--root-path", "/api", \
     "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]
