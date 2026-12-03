"""Genera ``docs/openapi.json``, la documentación de la API (B12).

El documento sale **del código**: FastAPI lo arma con las rutas, los
esquemas y las descripciones que ya están escritos, así que no se edita a
mano. No necesita base de datos ni llaves: arma la aplicación con servicios
vacíos, que solo hacen falta al atender una petición.

Uso, desde ``api/``::

    python -m plantas.web.openapi ../docs/openapi.json            # escribe
    python -m plantas.web.openapi ../docs/openapi.json --revisar  # compara

``--revisar`` no escribe nada: termina con error si el archivo no coincide
con lo que genera el código hoy (se olvidó regenerarlo).
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from plantas.web.aplicacion import Servicios, crear_app


def construir_documento() -> dict[str, Any]:
    """El documento OpenAPI de la aplicación actual."""
    vacios = Servicios(
        cuentas=None,  # type: ignore[arg-type]
        jardin=None,  # type: ignore[arg-type]
        administracion=None,  # type: ignore[arg-type]
        tokens=None,  # type: ignore[arg-type]
    )
    return crear_app(vacios).openapi()


def a_texto(documento: dict[str, Any]) -> str:
    """JSON legible y siempre en el mismo orden (los cambios se ven en git)."""
    return (
        json.dumps(documento, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n"
    )


def main(argumentos: list[str] | None = None) -> int:
    lector = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    lector.add_argument("destino", type=Path, help="ruta de openapi.json")
    lector.add_argument(
        "--revisar",
        action="store_true",
        help="no escribe: falla si el archivo no está al día",
    )
    datos = lector.parse_args(argumentos)

    texto = a_texto(construir_documento())
    if datos.revisar:
        actual = (
            datos.destino.read_text(encoding="utf-8")
            if datos.destino.exists()
            else None
        )
        if actual != texto:
            print(
                f"{datos.destino} no está al día; regenéralo sin --revisar",
                file=sys.stderr,
            )
            return 1
        print(f"{datos.destino} está al día")
        return 0

    datos.destino.parent.mkdir(parents=True, exist_ok=True)
    datos.destino.write_text(texto, encoding="utf-8", newline="\n")
    print(f"Escrito {datos.destino} ({len(texto)} caracteres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
