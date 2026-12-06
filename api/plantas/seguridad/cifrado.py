"""Cifrado de un dato con AES-256-GCM (B18).

Sirve para guardar un dato sensible de forma que, sin la llave, no se pueda
ni leer ni cambiar::

    c1.<base64url( nonce(12 bytes) + texto cifrado + etiqueta(16 bytes) )>

Por qué AES-GCM y no otro modo:

- **Cifra y autentica a la vez** (AEAD). Si alguien cambia un solo byte del
  token, la llave es otra o el contexto es otro, el descifrado falla con
  ``DescifradoFallido``; nunca devuelve basura. Con AES-CBC (como el respaldo
  de A17, en shell) hace falta un HMAC aparte.
- **El nonce es aleatorio y nuevo en cada cifrado** (12 bytes de
  ``os.urandom``): cifrar dos veces el mismo texto da dos tokens distintos.
  Con la misma llave, repetir un nonce rompe la seguridad de GCM; con 96 bits
  al azar la probabilidad de repetirse es despreciable para el volumen de
  este proyecto.
- **El contexto** (por ejemplo ``usuario.nombre``) viaja como *datos
  asociados*: no se guarda en el token, pero si se descifra con otro contexto
  falla. Evita copiar el cifrado de una columna a otra.

La llave son 32 bytes aleatorios en base64url, en la variable
``CIFRADO_LLAVE`` (nunca en el repositorio). Se crea con::

    python -m plantas.seguridad.cifrado generar-llave

Debe ser **distinta** de ``JWT_SECRET``, ``CORREO_HMAC_KEY`` y
``DISPOSITIVO_HMAC_KEY``: una llave por propósito.

Limitaciones (documentadas en docs/seguridad/criptografia.md): no hay
rotación automática de llaves y el token no dice con cuál llave se cifró.
"""

import argparse
import base64
import binascii
import os
import sys
from collections.abc import Mapping

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    DescifradoFallido,
    ErrorPlantas,
)

VARIABLE_DE_LA_LLAVE = "CIFRADO_LLAVE"
PREFIJO = "c1"
LLAVE_BYTES = 32
NONCE_BYTES = 12
ETIQUETA_BYTES = 16
# Tope del texto que se acepta cifrar: este módulo es para datos pequeños
# (un nombre, un teléfono), no para archivos.
TEXTO_BYTES_MAXIMO = 4096
_OTRAS_LLAVES = ("JWT_SECRET", "CORREO_HMAC_KEY", "DISPOSITIVO_HMAC_KEY")
_AAD_BASE = b"plantas|c1|"


def generar_llave() -> str:
    """Una llave nueva de 32 bytes aleatorios, en base64url sin relleno."""
    return _a_base64(os.urandom(LLAVE_BYTES))


def _a_base64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).decode("ascii").rstrip("=")


def _de_base64(texto: str) -> bytes:
    relleno = "=" * (-len(texto) % 4)
    return base64.b64decode(texto + relleno, altchars=b"-_", validate=True)


def _llave_desde_texto(texto: str) -> bytes:
    if not isinstance(texto, str) or not texto:
        raise ConfiguracionInvalida(VARIABLE_DE_LA_LLAVE, "falta la llave")
    try:
        llave = _de_base64(texto)
    except (binascii.Error, ValueError):
        raise ConfiguracionInvalida(
            VARIABLE_DE_LA_LLAVE,
            "no es base64url (créala con generar-llave)",
        ) from None
    if len(llave) != LLAVE_BYTES:
        raise ConfiguracionInvalida(
            VARIABLE_DE_LA_LLAVE,
            f"debe medir {LLAVE_BYTES} bytes (créala con generar-llave)",
        )
    return llave


class Cifrador:
    """Cifra y descifra textos con una llave AES-256.

    La llave vive en un atributo privado y no aparece en ``repr``.
    """

    def __init__(self, llave: str) -> None:
        self._aes = AESGCM(_llave_desde_texto(llave))

    @classmethod
    def desde_entorno(cls, entorno: Mapping[str, str]) -> "Cifrador":
        """Crea el cifrador con ``CIFRADO_LLAVE``; falla si falta, es débil
        o es igual a otra llave de la API."""
        llave = entorno.get(VARIABLE_DE_LA_LLAVE, "")
        servicio = cls(llave)
        for otra in _OTRAS_LLAVES:
            if llave == entorno.get(otra):
                raise ConfiguracionInvalida(
                    VARIABLE_DE_LA_LLAVE, f"debe ser distinta de {otra}"
                )
        return servicio

    def cifrar(self, texto: str, contexto: str) -> str:
        """El token ``c1.…`` de un texto. Cada llamada da un token nuevo."""
        if not isinstance(texto, str):
            raise TypeError("el texto a cifrar debe ser str")
        datos = texto.encode("utf-8")
        if len(datos) > TEXTO_BYTES_MAXIMO:
            raise ValueError(
                f"el texto pasa de {TEXTO_BYTES_MAXIMO} bytes; este módulo "
                "es para datos pequeños"
            )
        nonce = os.urandom(NONCE_BYTES)
        cifrado = self._aes.encrypt(nonce, datos, _aad(contexto))
        return f"{PREFIJO}.{_a_base64(nonce + cifrado)}"

    def descifrar(self, token: object, contexto: str) -> str:
        """El texto original, o ``DescifradoFallido`` por cualquier causa
        (token alterado, llave o contexto distintos, formato inválido), sin
        decir cuál."""
        maximo = (
            len(PREFIJO)
            + 1
            + ((NONCE_BYTES + TEXTO_BYTES_MAXIMO + ETIQUETA_BYTES) * 4) // 3
            + 4
        )
        if (
            not isinstance(token, str)
            or len(token) > maximo
            or not token.startswith(f"{PREFIJO}.")
        ):
            raise DescifradoFallido
        try:
            crudo = _de_base64(token[len(PREFIJO) + 1 :])
        except (binascii.Error, ValueError):
            raise DescifradoFallido from None
        if len(crudo) < NONCE_BYTES + ETIQUETA_BYTES:
            raise DescifradoFallido
        nonce, cifrado = crudo[:NONCE_BYTES], crudo[NONCE_BYTES:]
        try:
            datos = self._aes.decrypt(nonce, cifrado, _aad(contexto))
            return datos.decode("utf-8")
        except (InvalidTag, UnicodeDecodeError):
            raise DescifradoFallido from None

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"


def _aad(contexto: str) -> bytes:
    if not isinstance(contexto, str) or not contexto:
        raise ValueError("el contexto no puede ir vacío")
    return _AAD_BASE + contexto.encode("utf-8")


def main(
    argumentos: list[str] | None = None,
    entorno: Mapping[str, str] | None = None,
    entrada: str | None = None,
) -> int:
    """Herramienta de línea de comandos (``python -m ...cifrado``).

    El texto se lee de la entrada estándar (no como argumento, para que no
    quede en el historial de la terminal).
    """
    analizador = argparse.ArgumentParser(
        prog="python -m plantas.seguridad.cifrado",
        description="Cifrado AES-256-GCM de un texto pequeño.",
    )
    sub = analizador.add_subparsers(dest="orden", required=True)
    sub.add_parser("generar-llave", help="imprime una llave nueva")
    for nombre in ("cifrar", "descifrar"):
        orden = sub.add_parser(nombre, help=f"{nombre} el texto de stdin")
        orden.add_argument("--contexto", required=True)
    datos = analizador.parse_args(argumentos)
    try:
        if datos.orden == "generar-llave":
            print(generar_llave())
            return 0
        cifrador = Cifrador.desde_entorno(
            os.environ if entorno is None else entorno
        )
        texto = (sys.stdin.read() if entrada is None else entrada).strip()
        if datos.orden == "cifrar":
            print(cifrador.cifrar(texto, datos.contexto))
        else:
            print(cifrador.descifrar(texto, datos.contexto))
    except (ErrorPlantas, ValueError) as error:
        print(f"No se pudo completar: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
