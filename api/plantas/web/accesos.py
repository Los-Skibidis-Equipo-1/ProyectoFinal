"""Bitácora de accesos de la API (B13).

Cada petición deja **una línea JSON** en el registro ``plantas.accesos``:
cuándo, quién (si traía un token válido), qué ruta, con qué resultado y
cuánto tardó. Sirve para ver quién intentó entrar y no pudo, que es lo que
pide el issue, y para investigar un abuso después.

Lo que **nunca** se escribe (hay una prueba que lo comprueba):

- contraseñas ni el cuerpo de la petición;
- el token, la cabecera ``Authorization`` ni ninguna otra cabecera;
- la cadena de consulta (``?algo=...``) ni los valores de los parámetros de
  la ruta: se anota la **plantilla** (``/plantas/{planta_id}``);
- el correo en claro: en el registro y el inicio de sesión se anota una
  huella (los primeros 12 caracteres de su HMAC), que permite ver que
  alguien insiste con la misma cuenta sin guardar el correo.

Una línea de la bitácora no se puede falsificar con un salto de línea: todo
va dentro de ``json.dumps`` y sus caracteres de control quedan escapados.

Dónde se escribe: si existe la variable ``API_BITACORA_ACCESOS`` (ruta de un
archivo), en ese archivo, con permisos 600 y rotación (5 archivos de hasta
5 MiB); si no, en la salida de errores del proceso (``docker logs``). Ver
``configurar_bitacora``.

La dirección que se anota es la del par que se conectó. Detrás de un proxy
(Azure) será la del proxy hasta que se decida en qué confiar de
``X-Forwarded-For``; no se lee esa cabecera porque cualquiera puede
inventarla.
"""

import json
import logging
import os
import time
import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import Request, Response

from plantas.dominio.excepciones import ConfiguracionInvalida

NOMBRE_DEL_REGISTRO = "plantas.accesos"
VARIABLE_DEL_ARCHIVO = "API_BITACORA_ACCESOS"
CABECERA_DE_LA_PETICION = "X-Id-Peticion"
BYTES_POR_ARCHIVO = 5 * 1024 * 1024
ARCHIVOS_ANTERIORES = 5
# Lo que se anota de una ruta que no existe (alguien buscando rutas): poco y
# recortado, para que un atacante no llene la bitácora a su gusto.
LARGO_DE_RUTA_PEDIDA = 100
LARGO_DE_HUELLA = 12

registro = logging.getLogger(NOMBRE_DEL_REGISTRO)


def _evento(metodo: str, ruta: str, estado: int) -> str | None:
    """Nombre corto de lo que más importa revisar, o ``None``."""
    if metodo == "POST" and ruta == "/sesion":
        return "sesion_iniciada" if estado < 400 else "sesion_fallida"
    if metodo == "POST" and ruta == "/registro":
        return "registro_creado" if estado < 400 else "registro_rechazado"
    if estado == 401:
        return "token_rechazado"
    if estado == 403:
        return "acceso_denegado"
    return None


def _nivel(estado: int) -> int:
    if estado >= 500:
        return logging.ERROR
    if estado in (401, 403, 413):
        return logging.WARNING
    return logging.INFO


def _ruta(peticion: Request) -> tuple[str, str | None]:
    """(plantilla de la ruta, ruta pedida si no hubo coincidencia)."""
    ruta = peticion.scope.get("route")
    plantilla = getattr(ruta, "path", None)
    if isinstance(plantilla, str):
        return plantilla, None
    return "(sin ruta)", peticion.url.path[:LARGO_DE_RUTA_PEDIDA]


def _anotar(
    peticion: Request, estado: int, inicio: float, id_peticion: str
) -> None:
    metodo = peticion.method
    ruta, ruta_pedida = _ruta(peticion)
    estado_de_la_peticion = peticion.state
    datos: dict[str, object] = {
        "momento": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "id_peticion": id_peticion,
        "metodo": metodo,
        "ruta": ruta,
        "estado": estado,
        "resultado": (
            "ok" if estado < 400 else "rechazado" if estado < 500 else "error"
        ),
        "duracion_ms": round((time.perf_counter() - inicio) * 1000, 1),
        "cliente": peticion.client.host if peticion.client else None,
    }
    if ruta_pedida is not None:
        datos["ruta_pedida"] = ruta_pedida
    evento = _evento(metodo, ruta, estado)
    if evento is not None:
        datos["evento"] = evento
    usuario_id = getattr(estado_de_la_peticion, "usuario_id", None)
    if usuario_id is not None:
        datos["usuario_id"] = str(usuario_id)
        datos["region_id"] = getattr(estado_de_la_peticion, "region_id", None)
    huella = getattr(estado_de_la_peticion, "huella_correo", None)
    if huella is not None:
        datos["huella_correo"] = huella
    registro.log(
        _nivel(estado),
        json.dumps(datos, ensure_ascii=True, separators=(",", ":")),
    )


async def registrar_accesos(
    peticion: Request, siguiente: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Middleware: una línea en la bitácora por petición, también si falla."""
    inicio = time.perf_counter()
    id_peticion = uuid.uuid4().hex
    try:
        respuesta = await siguiente(peticion)
    except Exception:
        # Un error que nadie atrapó: se anota como 500 y sigue su camino al
        # manejador general (que contesta «Error interno»).
        _anotar(peticion, 500, inicio, id_peticion)
        raise
    respuesta.headers[CABECERA_DE_LA_PETICION] = id_peticion
    _anotar(peticion, respuesta.status_code, inicio, id_peticion)
    return respuesta


class _ArchivoPrivado(RotatingFileHandler):
    """Archivo rotativo que se crea siempre con permisos 600 (solo el dueño),
    también cada archivo nuevo después de una rotación."""

    def _open(self):  # noqa: ANN202 (firma de la clase base)
        descriptor = os.open(
            self.baseFilename,
            os.O_WRONLY | os.O_CREAT | os.O_APPEND,
            0o600,
        )
        return os.fdopen(
            descriptor, self.mode, encoding=self.encoding, errors=self.errors
        )


def _quitar_nuestros_manejadores() -> None:
    for manejador in list(registro.handlers):
        if getattr(manejador, "_de_la_bitacora", False):
            registro.removeHandler(manejador)
            manejador.close()


def configurar_bitacora(entorno: Mapping[str, str]) -> None:
    """Dirige la bitácora al archivo de ``API_BITACORA_ACCESOS`` o, si no se
    puso, a la salida de errores. Se puede llamar varias veces: reemplaza lo
    que había. Si el archivo no se puede abrir, la API no arranca
    (``ConfiguracionInvalida``): mejor eso que correr sin bitácora."""
    _quitar_nuestros_manejadores()
    ruta = entorno.get(VARIABLE_DEL_ARCHIVO, "").strip()
    manejador: logging.Handler
    if ruta:
        destino = Path(ruta)
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            manejador = _ArchivoPrivado(
                destino,
                maxBytes=BYTES_POR_ARCHIVO,
                backupCount=ARCHIVOS_ANTERIORES,
                encoding="utf-8",
            )
        except OSError:
            raise ConfiguracionInvalida(
                VARIABLE_DEL_ARCHIVO, "no se puede escribir en ese archivo"
            ) from None
    else:
        manejador = logging.StreamHandler()
    manejador.setFormatter(logging.Formatter("%(message)s"))
    manejador._de_la_bitacora = True  # type: ignore[attr-defined]
    registro.addHandler(manejador)
    registro.setLevel(logging.INFO)
    # Que no suba al registro general: saldría dos veces.
    registro.propagate = False
