"""Punto de arranque de la API: ``uvicorn ... --factory`` (ver aplicacion)."""

from fastapi import FastAPI

from plantas.web.aplicacion import crear_app, servicios_desde_entorno


def crear_app_desde_entorno() -> FastAPI:
    return crear_app(servicios_desde_entorno())
