"""Firma digital de archivos con Ed25519 (B18).

Sirve para demostrar que un archivo (un respaldo de A17, un informe, un
reporte) **no cambió** desde que lo firmó su autor::

    firmar     archivo + llave PRIVADA  ->  archivo.firma
    verificar  archivo + firma + llave PÚBLICA  ->  correcto, o FirmaInvalida

Qué firma realmente: no el archivo entero sino ``plantas-firma-v1|`` seguido
de su SHA-256. Así se puede firmar un archivo grande leyéndolo por pedazos y
la firma de un archivo no vale para otro uso (prefijo de dominio).

Quién guarda qué:

- La llave **privada** (``.pem``) la guarda solo quien firma, **fuera del
  repositorio** (``*.pem`` está en ``.gitignore``). Se crea con permisos
  ``600`` y, si existe la variable ``FIRMA_LLAVE_CLAVE``, cifrada con esa
  contraseña.
- La llave **pública** sí se puede compartir y subir al repositorio: solo
  sirve para verificar.
- La firma (``.firma``, base64) viaja junto al archivo.

Todo fallo de verificación es el mismo ``FirmaInvalida``: archivo cambiado,
firma alterada o mal formada, o llave pública de otra persona.

Limitaciones (docs/seguridad/criptografia.md): no hay certificados ni
revocación; quien verifica debe obtener la llave pública por un canal de
confianza (en persona o por el repositorio revisado).
"""

import argparse
import base64
import binascii
import hashlib
import os
import sys
from collections.abc import Mapping
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    ConfiguracionInvalida,
    ErrorPlantas,
    FirmaInvalida,
)

VARIABLE_DE_LA_CLAVE = "FIRMA_LLAVE_CLAVE"
EXTENSION_DE_FIRMA = ".firma"
ARCHIVO_BYTES_MAXIMO = 512 * 1024 * 1024
CLAVE_LARGO_MINIMO = 12
_PREFIJO = b"plantas-firma-v1|"
_PEDAZO = 1024 * 1024
_FIRMA_BYTES = 64
_FIRMA_TEXTO_MAXIMO = 256


def _resumen(ruta: Path) -> bytes:
    """SHA-256 del archivo, leído por pedazos y con tope de tamaño."""
    try:
        tamano = ruta.stat().st_size
        if tamano > ARCHIVO_BYTES_MAXIMO:
            raise ArchivoDemasiadoGrande(
                ruta.name, tamano, ARCHIVO_BYTES_MAXIMO
            )
        resumen = hashlib.sha256()
        with ruta.open("rb") as archivo:
            while pedazo := archivo.read(_PEDAZO):
                resumen.update(pedazo)
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, error.strerror or "error") from (
            None
        )
    return resumen.digest()


def _leer(ruta: Path) -> bytes:
    try:
        return ruta.read_bytes()
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, error.strerror or "error") from (
            None
        )


def _clave_de_la_llave(entorno: Mapping[str, str]) -> bytes | None:
    clave = entorno.get(VARIABLE_DE_LA_CLAVE)
    if not clave:
        return None
    if len(clave) < CLAVE_LARGO_MINIMO:
        raise ConfiguracionInvalida(
            VARIABLE_DE_LA_CLAVE,
            f"debe tener al menos {CLAVE_LARGO_MINIMO} caracteres",
        )
    return clave.encode("utf-8")


def generar_par(
    ruta_privada: Path,
    ruta_publica: Path,
    entorno: Mapping[str, str] | None = None,
) -> None:
    """Crea el par de llaves Ed25519 en dos archivos PEM.

    No sobrescribe: si alguno existe, falla. Así no se pierde por accidente
    la llave con la que ya se firmó algo.
    """
    entorno = os.environ if entorno is None else entorno
    clave = _clave_de_la_llave(entorno)
    privada = Ed25519PrivateKey.generate()
    cifrado = (
        serialization.BestAvailableEncryption(clave)
        if clave
        else serialization.NoEncryption()
    )
    pem_privada = privada.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        cifrado,
    )
    pem_publica = privada.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    _escribir_nuevo(ruta_privada, pem_privada, 0o600)
    _escribir_nuevo(ruta_publica, pem_publica, 0o644)


def _escribir_nuevo(ruta: Path, contenido: bytes, permisos: int) -> None:
    try:
        descriptor = os.open(
            ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, permisos
        )
        with os.fdopen(descriptor, "wb") as archivo:
            archivo.write(contenido)
    except FileExistsError:
        raise ArchivoNoDisponible(
            ruta.name, "ya existe; no se sobrescribe"
        ) from None
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, error.strerror or "error") from (
            None
        )


def cargar_privada(
    ruta: Path, entorno: Mapping[str, str] | None = None
) -> Ed25519PrivateKey:
    """Lee la llave privada; si está cifrada usa ``FIRMA_LLAVE_CLAVE``."""
    entorno = os.environ if entorno is None else entorno
    try:
        llave = serialization.load_pem_private_key(
            _leer(ruta), _clave_de_la_llave(entorno)
        )
    except (ValueError, TypeError):
        raise ConfiguracionInvalida(
            "llave_privada",
            f"{ruta.name} no es una llave Ed25519 legible "
            f"(¿falta {VARIABLE_DE_LA_CLAVE}?)",
        ) from None
    if not isinstance(llave, Ed25519PrivateKey):
        raise ConfiguracionInvalida(
            "llave_privada", f"{ruta.name} no es una llave Ed25519"
        )
    return llave


def cargar_publica(ruta: Path) -> Ed25519PublicKey:
    """Lee la llave pública (PEM)."""
    try:
        llave = serialization.load_pem_public_key(_leer(ruta))
    except ValueError:
        raise ConfiguracionInvalida(
            "llave_publica", f"{ruta.name} no es una llave pública legible"
        ) from None
    if not isinstance(llave, Ed25519PublicKey):
        raise ConfiguracionInvalida(
            "llave_publica", f"{ruta.name} no es una llave Ed25519"
        )
    return llave


def firmar_archivo(
    ruta: Path, llave: Ed25519PrivateKey, ruta_firma: Path | None = None
) -> Path:
    """Escribe ``<archivo>.firma`` (base64) y devuelve su ruta."""
    destino = ruta_firma or ruta.with_name(ruta.name + EXTENSION_DE_FIRMA)
    firma = llave.sign(_PREFIJO + _resumen(ruta))
    texto = base64.b64encode(firma) + b"\n"
    try:
        destino.write_bytes(texto)
    except OSError as error:
        raise ArchivoNoDisponible(
            destino.name, error.strerror or "error"
        ) from None
    return destino


def verificar_archivo(
    ruta: Path, ruta_firma: Path, llave: Ed25519PublicKey
) -> None:
    """No devuelve nada si la firma es correcta; si no, ``FirmaInvalida``."""
    texto = _leer(ruta_firma)
    if len(texto) > _FIRMA_TEXTO_MAXIMO:
        raise FirmaInvalida
    try:
        firma = base64.b64decode(texto.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise FirmaInvalida from None
    if len(firma) != _FIRMA_BYTES:
        raise FirmaInvalida
    try:
        llave.verify(firma, _PREFIJO + _resumen(ruta))
    except InvalidSignature:
        raise FirmaInvalida from None


def main(
    argumentos: list[str] | None = None,
    entorno: Mapping[str, str] | None = None,
) -> int:
    """Herramienta de línea de comandos (``python -m ...firmas``)."""
    analizador = argparse.ArgumentParser(
        prog="python -m plantas.seguridad.firmas",
        description="Firma y verifica archivos con Ed25519.",
    )
    sub = analizador.add_subparsers(dest="orden", required=True)
    par = sub.add_parser("generar-par", help="crea las dos llaves")
    par.add_argument("--privada", type=Path, required=True)
    par.add_argument("--publica", type=Path, required=True)
    firma = sub.add_parser("firmar", help="crea <archivo>.firma")
    firma.add_argument("archivo", type=Path)
    firma.add_argument("--privada", type=Path, required=True)
    verif = sub.add_parser("verificar", help="comprueba <archivo>.firma")
    verif.add_argument("archivo", type=Path)
    verif.add_argument("--publica", type=Path, required=True)
    verif.add_argument("--firma", type=Path, default=None)
    datos = analizador.parse_args(argumentos)
    try:
        if datos.orden == "generar-par":
            generar_par(datos.privada, datos.publica, entorno)
            print(
                f"Llaves creadas: {datos.privada.name} (SECRETA) y "
                f"{datos.publica.name} (pública)"
            )
        elif datos.orden == "firmar":
            destino = firmar_archivo(
                datos.archivo, cargar_privada(datos.privada, entorno)
            )
            print(f"Firma creada: {destino.name}")
        else:
            ruta_firma = datos.firma or datos.archivo.with_name(
                datos.archivo.name + EXTENSION_DE_FIRMA
            )
            verificar_archivo(
                datos.archivo, ruta_firma, cargar_publica(datos.publica)
            )
            print("Firma correcta: el archivo no cambió")
    except ErrorPlantas as error:
        print(f"No se pudo completar: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
