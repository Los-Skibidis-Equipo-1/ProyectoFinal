"""CORS: qué páginas web pueden llamar a la API desde un navegador (B11).

El navegador manda la cabecera ``Origin`` y solo deja que una página lea la
respuesta si la API contesta con ``Access-Control-Allow-Origin`` igual a ese
origen. Aquí se decide a quién se le contesta así. Decisión del 2026-11-26:
**solo el origen de la web desplegada (el dominio de Azure) y ``localhost``
en desarrollo.**

Reglas:

- Los orígenes permitidos salen de ``CORS_ORIGENES`` (separados por comas) y
  se comparan **completos y exactos**: esquema, nombre y puerto. Nada de
  comodines ni de «cualquier subdominio».
- En producción deben ser ``https``. ``http`` solo se acepta para
  ``localhost`` y ``127.0.0.1``.
- ``localhost`` (cualquier puerto) se agrega únicamente si
  ``API_ENTORNO=desarrollo``. Sin esa variable la API se comporta como en
  producción.
- No se permiten credenciales de navegador (cookies): el token viaja en la
  cabecera ``Authorization`` que pone la app, así que no hace falta y un
  origen malicioso no puede aprovechar una sesión abierta.
- Solo se aceptan los métodos y cabeceras que la API usa.

CORS protege al usuario de **otras páginas web**; no es autenticación: un
programa o ``curl`` puede ignorarlo. La API sigue exigiendo el token.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

from plantas.dominio.excepciones import ConfiguracionInvalida

VARIABLE_DE_ORIGENES = "CORS_ORIGENES"
VARIABLE_DE_ENTORNO = "API_ENTORNO"
ENTORNO_DE_DESARROLLO = "desarrollo"

METODOS_PERMITIDOS = ("GET", "POST", "PATCH", "OPTIONS")
CABECERAS_PERMITIDAS = ("Authorization", "Content-Type")
# Cuánto puede recordar el navegador la respuesta de la consulta previa.
SEGUNDOS_EN_CACHE = 600

# Cualquier puerto de localhost, solo http.
PATRON_LOCALHOST = r"^http://(localhost|127\.0\.0\.1)(:\d{1,5})?$"

_ANFITRIONES_LOCALES = {"localhost", "127.0.0.1"}


@dataclass(frozen=True)
class ConfiguracionCors:
    """Orígenes aceptados. ``patron_localhost`` es ``None`` en producción."""

    origenes: tuple[str, ...]
    patron_localhost: str | None = None

    def permite(self, origen: str) -> bool:
        """Lo mismo que decide el middleware (se usa en las pruebas)."""
        if origen in self.origenes:
            return True
        return bool(
            self.patron_localhost and re.match(self.patron_localhost, origen)
        )


def validar_origen(origen: str) -> str:
    """Un origen es ``esquema://nombre[:puerto]``, sin ruta ni comodines."""
    texto = origen.strip()
    problema = None
    if "*" in texto:
        problema = "no se permiten comodines"
    else:
        try:
            partes = urlsplit(texto)
            puerto = partes.port
        except ValueError:
            problema = "no es una dirección válida"
        else:
            local = partes.hostname in _ANFITRIONES_LOCALES
            if partes.scheme not in ("http", "https") or not partes.hostname:
                problema = "debe ser http:// o https:// con un nombre"
            elif partes.scheme == "http" and not local:
                problema = "fuera de localhost debe ser https"
            elif (
                partes.path
                or partes.query
                or partes.fragment
                or partes.username
                or partes.password
            ):
                problema = "debe ser solo esquema, nombre y puerto"
            elif texto != texto.lower() or texto != (
                f"{partes.scheme}://{partes.netloc}"
            ):
                problema = "debe estar en minúsculas y sin diagonal final"
            elif puerto is not None and puerto == 0:
                problema = "el puerto no es válido"
    if problema:
        raise ConfiguracionInvalida(VARIABLE_DE_ORIGENES, problema)
    return texto


def configuracion_cors(entorno: Mapping[str, str]) -> ConfiguracionCors:
    """Lee ``CORS_ORIGENES`` y ``API_ENTORNO``. Falla al arrancar si algún
    origen es dudoso, en vez de dejar la API más abierta de lo que se quiso."""
    crudo = entorno.get(VARIABLE_DE_ORIGENES, "")
    origenes = tuple(
        dict.fromkeys(
            validar_origen(parte)
            for parte in crudo.split(",")
            if parte.strip()
        )
    )
    desarrollo = (
        entorno.get(VARIABLE_DE_ENTORNO, "").strip().lower()
        == ENTORNO_DE_DESARROLLO
    )
    return ConfiguracionCors(
        origenes=origenes,
        patron_localhost=PATRON_LOCALHOST if desarrollo else None,
    )
