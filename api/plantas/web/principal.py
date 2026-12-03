"""Punto de arranque de la API: ``uvicorn ... --factory`` (ver aplicacion)."""

import os

from fastapi import FastAPI

from plantas.web.aplicacion import crear_app, servicios_desde_entorno
from plantas.web.cors import configuracion_cors


def crear_app_desde_entorno() -> FastAPI:
    return crear_app(servicios_desde_entorno(), configuracion_cors(os.environ))
