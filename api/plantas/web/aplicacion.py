"""Fábrica de la aplicación FastAPI (B10).

``crear_app(servicios)`` arma la aplicación con los servicios que se le den;
las pruebas le pasan servicios falsos y producción le pasa los reales
(``servicios_desde_entorno``). Se arranca con::

    uvicorn plantas.web.principal:crear_app_desde_entorno --factory

Todas las llaves (``JWT_SECRET``, ``CORREO_HMAC_KEY``, contraseñas de la base)
salen del entorno (``.env``); ninguna está en el repositorio.
"""

import logging
import os
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from plantas.datos.mongo import NodosMongo, RepositorioDeLecturas
from plantas.seguridad.cifrado import VARIABLE_DE_LA_LLAVE as LLAVE_CIFRADO
from plantas.seguridad.cifrado import Cifrador
from plantas.seguridad.correo import CalculadoraDeHmac
from plantas.seguridad.dispositivos import (
    VARIABLE_DE_LA_LLAVE,
    CredencialesDeDispositivo,
)
from plantas.seguridad.limitador import LimitadorDeIntentos
from plantas.seguridad.tokens import ServicioDeTokens
from plantas.servicios.administracion import ServicioDeAdministracion
from plantas.servicios.cuentas import ServicioDeCuentas
from plantas.servicios.ingesta import ServicioDeIngesta
from plantas.servicios.jardin import ServicioDePlantas
from plantas.servicios.lecturas import ServicioDeLecturas
from plantas.servicios.nodos import Nodos
from plantas.web.accesos import registrar_accesos
from plantas.web.cors import (
    CABECERAS_PERMITIDAS,
    METODOS_PERMITIDOS,
    SEGUNDOS_EN_CACHE,
    ConfiguracionCors,
)
from plantas.web.errores import MENSAJE_413, registrar_manejadores
from plantas.web.rutas import router

registro = logging.getLogger(__name__)

VERSION = "0.1.0"
# Ninguna petición de la API necesita más de unos cientos de bytes; 64 KiB
# deja margen de sobra. Es un tope sobre la cabecera Content-Length: una
# petición «chunked» sin tamaño lo debe frenar el servidor de enfrente.
CUERPO_MAXIMO = 64 * 1024


@dataclass(frozen=True)
class Servicios:
    """Todo lo que las rutas necesitan, en un solo objeto."""

    cuentas: ServicioDeCuentas
    jardin: ServicioDePlantas
    administracion: ServicioDeAdministracion
    tokens: ServicioDeTokens
    # None solo en las pruebas que no tocan lecturas; en producción siempre
    # está (servicios_desde_entorno).
    lecturas: ServicioDeLecturas | None = None
    # None si no hay DISPOSITIVO_HMAC_KEY: la API arranca y /lecturas (POST)
    # responde 500 hasta que se configure (ver servicios_desde_entorno).
    ingesta: ServicioDeIngesta | None = None


def servicios_desde_entorno(
    entorno: Mapping[str, str] | None = None, *, controlador: object = None
) -> Servicios:
    """Los servicios reales. Falla al arrancar (``ConfiguracionInvalida``) si
    falta una llave o es débil, en vez de fallar en la primera petición."""
    datos = os.environ if entorno is None else entorno
    nodos = Nodos(datos, controlador=controlador)
    tokens = ServicioDeTokens.desde_entorno(datos)
    repositorio_de_lecturas = RepositorioDeLecturas(NodosMongo(datos))
    return Servicios(
        cuentas=ServicioDeCuentas(
            nodos,
            CalculadoraDeHmac.desde_entorno(datos),
            tokens,
            LimitadorDeIntentos.desde_entorno(datos),
        ),
        jardin=ServicioDePlantas(nodos, _cifrador_desde_entorno(datos)),
        administracion=ServicioDeAdministracion(nodos),
        tokens=tokens,
        # MongoDB se configura al primer uso: si falta una variable la API
        # arranca igual y solo falla esta consulta.
        lecturas=ServicioDeLecturas(nodos, repositorio_de_lecturas),
        ingesta=_ingesta_desde_entorno(datos, nodos, repositorio_de_lecturas),
    )


def _cifrador_desde_entorno(datos: Mapping[str, str]) -> Cifrador | None:
    """El cifrador de las notas (B18). Sin ``CIFRADO_LLAVE`` la API arranca,
    pero no guarda notas (nunca las guarda en texto) y se avisa; con una
    llave mala ni arranca."""
    if not datos.get(LLAVE_CIFRADO):
        registro.warning(
            "%s no está definida: no se podrán guardar notas de cuidado",
            LLAVE_CIFRADO,
        )
        return None
    return Cifrador.desde_entorno(datos)


def _ingesta_desde_entorno(
    datos: Mapping[str, str],
    nodos: Nodos,
    repositorio: RepositorioDeLecturas,
) -> ServicioDeIngesta | None:
    """La ingesta de sensores. Sin ``DISPOSITIVO_HMAC_KEY`` queda apagada
    (y se avisa); con una llave mala la API ni arranca."""
    if not datos.get(VARIABLE_DE_LA_LLAVE):
        registro.warning(
            "%s no está definida: la ingesta de sensores queda apagada",
            VARIABLE_DE_LA_LLAVE,
        )
        return None
    credenciales = CredencialesDeDispositivo.desde_entorno(datos)
    return ServicioDeIngesta(nodos, repositorio, credenciales)


async def _cabeceras_de_seguridad(
    peticion: Request, siguiente: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Cabeceras que endurecen toda respuesta: nada se guarda en caché (hay
    datos personales y tokens), el navegador no adivina el tipo y ningún
    otro sitio puede incrustar los recursos de la API (B19, ZAP 90004). Las
    peticiones CORS de la app web no se afectan: esa cabecera solo frena los
    usos sin CORS, como ``<img>`` o ``<script>`` de otro origen."""
    respuesta = await siguiente(peticion)
    respuesta.headers.setdefault("Cache-Control", "no-store")
    respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
    respuesta.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    return respuesta


async def _limitar_cuerpo(
    peticion: Request, siguiente: Callable[[Request], Awaitable[Response]]
) -> Response:
    """413 si la petición declara un cuerpo mayor al tope o un tamaño raro."""
    declarado = peticion.headers.get("content-length")
    if declarado is not None and (
        not (declarado.isascii() and declarado.isdigit())
        or int(declarado) > CUERPO_MAXIMO
    ):
        return JSONResponse({"detalle": MENSAJE_413, "campo": None}, 413)
    return await siguiente(peticion)


ETIQUETAS = [
    {"name": "sistema", "description": "Estado de la API."},
    {
        "name": "cuentas",
        "description": "Crear una cuenta, iniciar sesión y ver el perfil.",
    },
    {"name": "catálogo", "description": "Especies de plantas conocidas."},
    {"name": "plantas", "description": "Las plantas de la persona."},
    {
        "name": "cuidados",
        "description": "Riegos, podas y demás, y el recordatorio de riego.",
    },
    {
        "name": "lecturas",
        "description": "Lo que midieron los sensores de una planta.",
    },
    {
        "name": "ingesta",
        "description": "Los sensores mandan sus lecturas (con la credencial "
        "del sensor, no un token de persona).",
    },
    {"name": "alertas", "description": "Avisos que genera la base de datos."},
    {
        "name": "administración",
        "description": (
            "Solo rol `admin`, comprobado en la base de datos en cada llamada."
        ),
    },
]


_ESQUEMA_422 = {
    "title": "ErrorDeDatos",
    "type": "object",
    "description": (
        "Respuesta 422. Siempre trae `detalle`; `campo` si el error es de "
        "un solo campo; `errores` si falló la forma de la petición (campo y "
        "tipo de falla, nunca el valor enviado)."
    ),
    "properties": {
        "detalle": {"type": "string"},
        "campo": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "errores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "campo": {"type": "string"},
                    "tipo": {"type": "string"},
                },
                "required": ["campo", "tipo"],
            },
        },
    },
    "required": ["detalle"],
}


def _cambiar_422(documento: dict) -> None:
    """FastAPI documenta su 422 de fábrica (``detail`` con el valor
    enviado); el de esta API es otro (ver ``errores.py``). Se reemplaza para
    que el documento diga lo que de verdad responde la API."""
    esquemas = documento["components"]["schemas"]
    esquemas.pop("HTTPValidationError", None)
    esquemas.pop("ValidationError", None)
    esquemas["ErrorDeDatos"] = _ESQUEMA_422
    for operaciones in documento["paths"].values():
        for operacion in operaciones.values():
            if "422" in operacion["responses"]:
                operacion["responses"]["422"] = {
                    "description": "Datos no válidos",
                    "content": {
                        "application/json": {
                            "schema": {
                                "$ref": "#/components/schemas/ErrorDeDatos"
                            }
                        }
                    },
                }


def _documentar_422(app: FastAPI) -> None:
    original = app.openapi

    def openapi() -> dict:
        if app.openapi_schema is None:
            _cambiar_422(original())
        return app.openapi_schema  # type: ignore[return-value]

    app.openapi = openapi  # type: ignore[method-assign]


def crear_app(
    servicios: Servicios, cors: ConfiguracionCors | None = None
) -> FastAPI:
    app = FastAPI(
        title="API de cuidado de plantas",
        version=VERSION,
        summary="Registro y cuidado de plantas con sensores",
        description=(
            "API del Proyecto Integrador (Equipo 01, Los Skibidis). Se entra "
            "con `POST /sesion` y el token se manda en `Authorization: "
            "Bearer <token>`. Los errores siempre tienen la forma "
            '`{"detalle": "...", "campo": "..."}`; un 422 de '
            "formato además trae `errores` con el campo y el tipo de falla, "
            "nunca el valor enviado."
        ),
        openapi_tags=ETIQUETAS,
    )
    app.state.servicios = servicios
    app.middleware("http")(_limitar_cuerpo)
    app.middleware("http")(_cabeceras_de_seguridad)
    # La más de afuera de las nuestras: anota también un 413.
    app.middleware("http")(registrar_accesos)
    registrar_manejadores(app)
    app.include_router(router)
    _documentar_422(app)
    _poner_cors(app, ConfiguracionCors(origenes=()) if cors is None else cors)
    return app


def _poner_cors(app: FastAPI, cors: ConfiguracionCors) -> None:
    """Se agrega al final para que sea la capa de más afuera: así hasta un
    401 o un 413 llevan las cabeceras CORS y el navegador puede leerlos."""
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cors.origenes),
        allow_origin_regex=cors.patron_localhost,
        allow_credentials=False,
        allow_methods=list(METODOS_PERMITIDOS),
        allow_headers=list(CABECERAS_PERMITIDAS),
        max_age=SEGUNDOS_EN_CACHE,
    )
