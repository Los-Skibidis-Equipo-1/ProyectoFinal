"""HMAC del correo para el directorio (B10, D-01 sección 6).

El directorio (``directorio_correo``) dice en qué región vive cada usuario,
pero **no guarda el correo**: guarda su HMAC-SHA256. Así, quien viera esa
tabla (o su copia en los otros nodos) no obtiene una lista de correos, y
tampoco puede calcular el HMAC de un correo que adivine sin la llave.

El HMAC se calcula sobre el correo ya normalizado (sin espacios a los lados y
en minúsculas, la misma forma en que se guarda en ``usuario.correo``), así
``"  Ana@Correo.COM "`` y ``"ana@correo.com"`` dan el mismo resultado.

La llave sale de ``CORREO_HMAC_KEY`` en ``.env`` y nunca se sube al
repositorio. Si la llave cambia, ningún HMAC guardado vuelve a coincidir y
nadie podría iniciar sesión, por eso se trata como un dato que no se rota
sin migrar el directorio.
"""

import hashlib
import hmac
from collections.abc import Mapping

from plantas.dominio.excepciones import ConfiguracionInvalida
from plantas.dominio.validaciones import validar_correo

VARIABLE_DE_LA_LLAVE = "CORREO_HMAC_KEY"
CLAVE_LARGO_MINIMO = 32
# El valor de ejemplo de .env.example empieza así y nunca debe usarse.
_PREFIJO_DE_EJEMPLO = "cambiar"
# Largo del HMAC-SHA256 en hexadecimal (el CHECK de directorio_correo).
LARGO_DEL_HMAC = 64


def _validar_llave(llave: object) -> bytes:
    if not isinstance(llave, str) or not llave.strip():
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
    return llave.encode("utf-8")


class CalculadoraDeHmac:
    """Calcula el HMAC de los correos con la llave de ``CORREO_HMAC_KEY``.

    La llave queda en un atributo privado y no aparece en ``repr``.
    """

    def __init__(self, llave: str) -> None:
        self._llave = _validar_llave(llave)

    @classmethod
    def desde_entorno(cls, entorno: Mapping[str, str]) -> "CalculadoraDeHmac":
        """Crea la calculadora con la llave de ``CORREO_HMAC_KEY``.

        Se le pasa ``os.environ``; así las pruebas no tocan el entorno real.
        """
        return cls(entorno.get(VARIABLE_DE_LA_LLAVE, ""))

    def calcular(self, correo: str) -> str:
        """HMAC-SHA256 del correo normalizado, en 64 caracteres hexadecimales.

        Lanza ``ErrorDeValidacion`` si lo que llega no es un correo válido.
        """
        normalizado = validar_correo(correo)
        return hmac.new(
            self._llave, normalizado.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def __repr__(self) -> str:
        return "CalculadoraDeHmac(algoritmo='HMAC-SHA256')"
