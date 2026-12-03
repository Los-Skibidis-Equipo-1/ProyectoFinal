"""Credencial de dispositivo: con qué se identifica un sensor ante la API.

Un sensor (el simulador o un ESP32) no es una persona: no inicia sesión ni
tiene un token de 7 días. Tiene **una credencial propia que solo sirve para
mandar lecturas de ese sensor**::

    pl1.<región>.<sensor_id>.<firma>

La firma es un HMAC-SHA256 de ``dispositivo|v1|<región>|<sensor_id>`` con la
llave ``DISPOSITIVO_HMAC_KEY``. Por eso:

- **No hay nada que guardar**: la API la puede comprobar sin consultar una
  tabla, y la base no necesita una columna con secretos.
- **Cada sensor tiene la suya**: si se filtra la de un sensor, no sirve para
  otro, ni para otra región, ni para entrar como persona.
- **No se puede fabricar** sin la llave. Se compara en tiempo constante.
- **Se revoca desactivando el sensor** (``sensor.activo = false``): la API lo
  vuelve a comprobar en la base en cada lectura. Cambiar la llave invalida
  todas las credenciales a la vez.
- La llave debe ser **distinta** de ``JWT_SECRET`` y de ``CORREO_HMAC_KEY``:
  una llave por propósito.
- Todo error es el mismo ``TokenInvalido``: no dice si la forma, la región o
  la firma fallaron.

La credencial se entrega **una sola vez** a quien instala el sensor:

    python -m plantas.seguridad.dispositivos --region 2 --sensor <uuid>

Como una contraseña, no se anota en bitácoras ni en el repositorio.
"""

import argparse
import base64
import hashlib
import hmac
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ErrorPlantas,
    TokenInvalido,
)
from plantas.dominio.validaciones import validar_region, validar_uuid

VARIABLE_DE_LA_LLAVE = "DISPOSITIVO_HMAC_KEY"
PREFIJO = "pl1"
CLAVE_LARGO_MINIMO = 32
# Otras llaves de la API: la de los dispositivos no puede ser igual a ellas.
_OTRAS_LLAVES = ("JWT_SECRET", "CORREO_HMAC_KEY")
_PREFIJO_DE_EJEMPLO = "cambiar"
# pl1. + región + . + uuid (36) + . + firma (43): unos 85 caracteres.
CREDENCIAL_LARGO_MAXIMO = 128

_FORMA = re.compile(
    rf"{PREFIJO}\.([1-3])\.([0-9a-f]{{8}}-[0-9a-f]{{4}}-[0-9a-f]{{4}}-"
    r"[0-9a-f]{4}-[0-9a-f]{12})\.([A-Za-z0-9_-]{43})"
)


@dataclass(frozen=True)
class IdentidadDeDispositivo:
    """A quién pertenece una credencial ya verificada."""

    region_id: int
    sensor_id: UUID


class CredencialesDeDispositivo:
    """Emite y verifica credenciales de dispositivo.

    La llave vive en un atributo privado y no aparece en ``repr``.
    """

    def __init__(self, llave: str) -> None:
        if not isinstance(llave, str) or not llave:
            raise ConfiguracionInvalida(VARIABLE_DE_LA_LLAVE, "falta la llave")
        if len(llave) < CLAVE_LARGO_MINIMO:
            raise ConfiguracionInvalida(
                VARIABLE_DE_LA_LLAVE,
                f"debe tener al menos {CLAVE_LARGO_MINIMO} caracteres",
            )
        if llave.startswith(_PREFIJO_DE_EJEMPLO):
            raise ConfiguracionInvalida(
                VARIABLE_DE_LA_LLAVE,
                "sigue con el valor de ejemplo de .env.example",
            )
        self._llave = llave.encode("utf-8")

    @classmethod
    def desde_entorno(
        cls, entorno: Mapping[str, str]
    ) -> "CredencialesDeDispositivo":
        """Crea el servicio con ``DISPOSITIVO_HMAC_KEY``; falla si la llave
        falta, es débil o es igual a otra llave de la API."""
        llave = entorno.get(VARIABLE_DE_LA_LLAVE)
        servicio = cls(llave or "")
        for otra in _OTRAS_LLAVES:
            if llave == entorno.get(otra):
                raise ConfiguracionInvalida(
                    VARIABLE_DE_LA_LLAVE, f"debe ser distinta de {otra}"
                )
        return servicio

    def _firma(self, region_id: int, sensor_id: UUID) -> str:
        mensaje = f"dispositivo|v1|{region_id}|{sensor_id}".encode()
        resumen = hmac.new(self._llave, mensaje, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(resumen).decode("ascii").rstrip("=")

    def emitir(self, region_id: int, sensor_id: UUID | str) -> str:
        """La credencial de un sensor. Se entrega una sola vez."""
        region = validar_region(region_id)
        sensor = validar_uuid(sensor_id, "sensor_id")
        return f"{PREFIJO}.{region}.{sensor}.{self._firma(region, sensor)}"

    def verificar(self, credencial: object) -> IdentidadDeDispositivo:
        """Región y sensor de la credencial, o ``TokenInvalido`` por
        cualquier causa (sin decir cuál)."""
        if (
            not isinstance(credencial, str)
            or len(credencial) > CREDENCIAL_LARGO_MAXIMO
        ):
            raise TokenInvalido
        coincide = _FORMA.fullmatch(credencial)
        if coincide is None:
            raise TokenInvalido
        region = int(coincide.group(1))
        sensor = UUID(coincide.group(2))
        esperada = self._firma(region, sensor)
        if not hmac.compare_digest(
            esperada.encode("ascii"), coincide.group(3).encode("ascii")
        ):
            raise TokenInvalido
        return IdentidadDeDispositivo(region, sensor)

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


def main(
    argumentos: list[str] | None = None,
    entorno: Mapping[str, str] | None = None,
) -> int:
    """Imprime la credencial de un sensor (``python -m ...dispositivos``)."""
    analizador = argparse.ArgumentParser(
        prog="python -m plantas.seguridad.dispositivos",
        description="Emite la credencial de un sensor. Se entrega una sola "
        "vez y no se anota en ningún lado.",
    )
    analizador.add_argument("--region", type=int, required=True)
    analizador.add_argument("--sensor", required=True, help="sensor_id (UUID)")
    datos = analizador.parse_args(argumentos)
    try:
        servicio = CredencialesDeDispositivo.desde_entorno(
            os.environ if entorno is None else entorno
        )
        print(servicio.emitir(datos.region, datos.sensor))
    except (ErrorPlantas, ValueError) as error:
        print(f"No se pudo emitir: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
