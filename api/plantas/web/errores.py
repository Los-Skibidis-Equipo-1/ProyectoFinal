"""Traducción de errores a respuestas HTTP (B10).

Reglas:

- Todas las respuestas de error tienen la misma forma:
  ``{"detalle": "...", "campo": "..."}``.
- **Nunca se repite lo que mandó el cliente.** FastAPI, por defecto, incluye
  el valor recibido en el 422 (una contraseña mal formada saldría en la
  respuesta y en los registros). Aquí solo se dice qué campo falló y el tipo
  de falla.
- Los errores de infraestructura y los inesperados dicen lo mismo de siempre
  («servicio no disponible» o «error interno») y el detalle va al registro
  del servidor, sin datos personales.
- Credenciales malas y token malo: 401 con el mismo texto sea cual sea la
  causa.
"""

import logging
import re

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from plantas.dominio.excepciones import (
    AccesoDenegado,
    AlertaNoEncontrada,
    CorreoYaRegistrado,
    DemasiadosIntentos,
    DirectorioNoDisponible,
    ErrorDeAutenticacion,
    ErrorDeInfraestructura,
    ErrorDeNegocio,
    ErrorDeValidacion,
    ErrorPlantas,
    LecturaNoGuardada,
    NodoNoDisponible,
    PlantaInactiva,
    PlantaNoEncontrada,
    UsuarioNoEncontrado,
)

registro = logging.getLogger("plantas.web")

MENSAJE_401 = "Credenciales inválidas o sesión vencida"
MENSAJE_503 = "El servicio no está disponible por ahora; intenta de nuevo"
MENSAJE_500 = "Error interno"
MENSAJE_403 = "No tienes permiso para hacer esto"
MENSAJE_429 = (
    "Demasiados intentos; espera unos minutos antes de volver a probar"
)
MENSAJE_413 = "El cuerpo de la petición es demasiado grande"
MENSAJE_422 = "Los datos enviados no son válidos"


def _respuesta(
    estado: int,
    detalle: str,
    campo: str | None = None,
    cabeceras: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        {"detalle": detalle, "campo": campo},
        status_code=estado,
        headers=cabeceras,
    )


# Algunos mensajes del dominio terminan con "(recibido: <valor>)", útil en
# los registros y en las pruebas pero que aquí repetiría lo que mandó el
# cliente. Se quita ese paréntesis y queda el resto del mensaje.
_PATRON_RECIBIDO = re.compile(r"\s*\(recibido: .*\)")


def _campo_de(error: ErrorDeValidacion) -> str | None:
    campo = getattr(error, "campo", None)
    return campo if isinstance(campo, str) else None


async def _validacion_del_dominio(
    _: Request, error: ErrorDeValidacion
) -> JSONResponse:
    mensaje = _PATRON_RECIBIDO.sub("", str(error))
    return _respuesta(422, mensaje, _campo_de(error))


async def _no_encontrado(_: Request, error: ErrorDeNegocio) -> JSONResponse:
    # Una planta o alerta ajena responde igual que una inexistente.
    return _respuesta(404, "No se encontró lo que pides")


async def _prohibido(_: Request, error: AccesoDenegado) -> JSONResponse:
    return _respuesta(403, MENSAJE_403)


async def _conflicto(_: Request, error: ErrorDeNegocio) -> JSONResponse:
    return _respuesta(409, str(error))


async def _autenticacion(
    _: Request, error: ErrorDeAutenticacion
) -> JSONResponse:
    return _respuesta(
        401, MENSAJE_401, cabeceras={"WWW-Authenticate": "Bearer"}
    )


async def _demasiados_intentos(
    _: Request, error: DemasiadosIntentos
) -> JSONResponse:
    return _respuesta(
        429, MENSAJE_429, cabeceras={"Retry-After": str(error.espera_segundos)}
    )


async def _no_disponible(
    _: Request, error: ErrorDeInfraestructura
) -> JSONResponse:
    registro.warning("Servicio no disponible (%s)", type(error).__name__)
    return _respuesta(503, MENSAJE_503, cabeceras={"Retry-After": "5"})


async def _infraestructura(
    _: Request, error: ErrorDeInfraestructura
) -> JSONResponse:
    registro.error("Error de infraestructura (%s)", type(error).__name__)
    return _respuesta(500, MENSAJE_500)


async def _inesperado(_: Request, error: Exception) -> JSONResponse:
    registro.error("Error inesperado (%s)", type(error).__name__)
    return _respuesta(500, MENSAJE_500)


async def _entrada_invalida(
    _: Request, error: RequestValidationError
) -> JSONResponse:
    """422 sin el valor recibido: solo el campo y el tipo de falla."""
    problemas = []
    for problema in error.errors():
        ubicacion = [
            str(parte) for parte in problema["loc"] if parte != "body"
        ]
        problemas.append(
            {"campo": ".".join(ubicacion), "tipo": str(problema["type"])}
        )
    return JSONResponse(
        {"detalle": MENSAJE_422, "campo": None, "errores": problemas},
        status_code=422,
    )


def registrar_manejadores(app: FastAPI) -> None:
    """Instala la traducción de errores. De lo más específico a lo general."""
    app.add_exception_handler(RequestValidationError, _entrada_invalida)
    app.add_exception_handler(ErrorDeValidacion, _validacion_del_dominio)
    app.add_exception_handler(PlantaNoEncontrada, _no_encontrado)
    app.add_exception_handler(AlertaNoEncontrada, _no_encontrado)
    app.add_exception_handler(UsuarioNoEncontrado, _no_encontrado)
    app.add_exception_handler(AccesoDenegado, _prohibido)
    app.add_exception_handler(PlantaInactiva, _conflicto)
    app.add_exception_handler(CorreoYaRegistrado, _conflicto)
    app.add_exception_handler(ErrorDeAutenticacion, _autenticacion)
    app.add_exception_handler(DemasiadosIntentos, _demasiados_intentos)
    app.add_exception_handler(NodoNoDisponible, _no_disponible)
    app.add_exception_handler(DirectorioNoDisponible, _no_disponible)
    # El sensor debe reintentar: la lectura no quedó guardada.
    app.add_exception_handler(LecturaNoGuardada, _no_disponible)
    app.add_exception_handler(ErrorDeInfraestructura, _infraestructura)
    app.add_exception_handler(ErrorPlantas, _inesperado)
    app.add_exception_handler(Exception, _inesperado)
