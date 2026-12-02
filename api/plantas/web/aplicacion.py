"""Fábrica de la aplicación FastAPI (B10).

``crear_app(servicios)`` arma la aplicación con los servicios que se le den;
las pruebas le pasan servicios falsos y producción le pasa los reales
(``servicios_desde_entorno``). Se arranca con::

    uvicorn plantas.web.principal:crear_app_desde_entorno --factory

Todas las llaves (``JWT_SECRET``, ``CORREO_HMAC_KEY``, contraseñas de la base)
salen del entorno (``.env``); ninguna está en el repositorio.
"""

import os
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from fastapi import FastAPI, Request, Response

from plantas.seguridad.correo import CalculadoraDeHmac
from plantas.seguridad.tokens import ServicioDeTokens
from plantas.servicios.cuentas import ServicioDeCuentas
from plantas.servicios.jardin import ServicioDePlantas
from plantas.servicios.nodos import Nodos
from plantas.web.errores import registrar_manejadores
from plantas.web.rutas import router

VERSION = "0.1.0"


@dataclass(frozen=True)
class Servicios:
    """Todo lo que las rutas necesitan, en un solo objeto."""

    cuentas: ServicioDeCuentas
    jardin: ServicioDePlantas
    tokens: ServicioDeTokens


def servicios_desde_entorno(
    entorno: Mapping[str, str] | None = None, *, controlador: object = None
) -> Servicios:
    """Los servicios reales. Falla al arrancar (``ConfiguracionInvalida``) si
    falta una llave o es débil, en vez de fallar en la primera petición."""
    datos = os.environ if entorno is None else entorno
    nodos = Nodos(datos, controlador=controlador)
    tokens = ServicioDeTokens.desde_entorno(datos)
    return Servicios(
        cuentas=ServicioDeCuentas(
            nodos, CalculadoraDeHmac.desde_entorno(datos), tokens
        ),
        jardin=ServicioDePlantas(nodos),
        tokens=tokens,
    )


async def _cabeceras_de_seguridad(
    peticion: Request, siguiente: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Cabeceras que endurecen toda respuesta: nada se guarda en caché (hay
    datos personales y tokens) y el navegador no adivina el tipo."""
    respuesta = await siguiente(peticion)
    respuesta.headers.setdefault("Cache-Control", "no-store")
    respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
    return respuesta


def crear_app(servicios: Servicios) -> FastAPI:
    app = FastAPI(
        title="API de cuidado de plantas",
        version=VERSION,
        summary="Registro y cuidado de plantas con sensores",
        description=(
            "API del Proyecto Integrador (Equipo 01, Los Skibidis). Se entra "
            "con `POST /sesion` y el token se manda en `Authorization: "
            "Bearer <token>`."
        ),
    )
    app.state.servicios = servicios
    app.middleware("http")(_cabeceras_de_seguridad)
    registrar_manejadores(app)
    app.include_router(router)
    return app
