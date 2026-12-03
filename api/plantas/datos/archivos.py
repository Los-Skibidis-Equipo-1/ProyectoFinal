"""Lectura y escritura de archivos JSON y CSV (B7).

Todo archivo se abre con ``with``: el administrador de contexto lo cierra
siempre, aunque la lectura falle a la mitad, y así no quedan archivos abiertos
ni bloqueados (en Windows un archivo abierto no se puede reemplazar).

Reglas que siguen todas las funciones:

- Codificación UTF-8. Al leer CSV se acepta también el BOM que agrega Excel.
- Los errores salen como excepciones de la aplicación, nunca como
  ``OSError`` o ``JSONDecodeError`` sueltos: el archivo no existe o no se
  puede usar (``ArchivoNoDisponible``, infraestructura), no cabe en memoria
  (``ArchivoDemasiadoGrande``) o su contenido está mal formado
  (``FormatoInvalido``). Los mensajes llevan el nombre del archivo, no la
  ruta completa.
- Se rechaza lo que no es JSON estándar (``NaN``, ``Infinity``) y los
  documentos tan anidados que agotan la pila de Python.
- Al escribir, el archivo se arma primero en un archivo temporal de la misma
  carpeta y después reemplaza al original de un solo paso. Si algo falla en
  medio, el archivo anterior queda intacto y el temporal se borra.
- Al escribir CSV se neutralizan las celdas que una hoja de cálculo
  interpretaría como fórmula (``=``, ``+``, ``-``, ``@``): inyección de
  fórmulas.
"""

import contextlib
import csv
import json
import os
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import IO, Any
from uuid import UUID

from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    FechaInvalida,
    FormatoInvalido,
    TipoDeDatoInvalido,
)

CODIFICACION = "utf-8"
# Con 100 000 lecturas un CSV pesa unos 12 MB: 50 MB deja margen de sobra.
TAMANO_MAXIMO_BYTES = 50 * 1024 * 1024
# Una celda que empieza así se puede tomar por fórmula en Excel o Calc.
PREFIJOS_DE_FORMULA = ("=", "+", "-", "@", "\t", "\r")

Ruta = str | Path


def _a_ruta(ruta: Ruta) -> Path:
    return Path(ruta)


def _comprobar_tamano(ruta: Path, maximo: int) -> None:
    """Rechaza el archivo si pesa más que ``maximo`` bytes."""
    try:
        tamano = ruta.stat().st_size
    except OSError as error:
        raise ArchivoNoDisponible(
            ruta.name, "no existe o no se puede leer"
        ) from error
    if tamano > maximo:
        raise ArchivoDemasiadoGrande(ruta.name, tamano, maximo)


def _rechazar_constante(texto: str) -> Any:
    """``json.load`` acepta NaN e Infinity; el JSON estándar no."""
    raise ValueError(f"constante no permitida en JSON: {texto}")


def _serializar(objeto: object) -> object:
    """Convierte a texto los tipos que ``json`` no conoce.

    - ``datetime``: ISO 8601 en UTC con ``Z``. Debe tener zona horaria.
    - ``date`` y ``UUID``: su texto.
    Cualquier otro tipo es un error del programa que llama.
    """
    if isinstance(objeto, datetime):
        if objeto.tzinfo is None:
            raise FechaInvalida(
                "La fecha no tiene zona horaria y no se puede guardar",
                "fecha",
                objeto,
            )
        texto = objeto.astimezone(UTC).isoformat()
        return texto.removesuffix("+00:00") + "Z"
    if isinstance(objeto, date):
        return objeto.isoformat()
    if isinstance(objeto, UUID):
        return str(objeto)
    raise TipoDeDatoInvalido(
        f"No se puede guardar un valor de tipo {type(objeto).__name__} "
        "en JSON",
        "dato",
        objeto,
    )


# ---------------------------------------------------------------------------
# JSON
# ---------------------------------------------------------------------------


def leer_json(ruta: Ruta, *, tamano_maximo: int = TAMANO_MAXIMO_BYTES):
    """Lee un archivo JSON y devuelve lo que contiene (lista, diccionario...).

    Lanza ``ArchivoNoDisponible``, ``ArchivoDemasiadoGrande`` o
    ``FormatoInvalido`` (no es UTF-8, no es JSON válido, trae NaN o
    Infinity, o está anidado en exceso).
    """
    ruta = _a_ruta(ruta)
    _comprobar_tamano(ruta, tamano_maximo)
    try:
        with ruta.open(encoding=CODIFICACION) as archivo:
            return json.load(archivo, parse_constant=_rechazar_constante)
    except json.JSONDecodeError as error:
        raise FormatoInvalido(
            f"{ruta.name} no es un JSON válido "
            f"(línea {error.lineno}, columna {error.colno})",
            "archivo",
            ruta.name,
        ) from error
    except UnicodeDecodeError as error:
        raise FormatoInvalido(
            f"{ruta.name} no está en UTF-8", "archivo", ruta.name
        ) from error
    except (ValueError, RecursionError) as error:
        # Constante no permitida (NaN) o documento demasiado anidado.
        raise FormatoInvalido(
            f"{ruta.name} no es un JSON estándar o está demasiado anidado",
            "archivo",
            ruta.name,
        ) from error
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, "no se pudo leer") from error


def escribir_json(ruta: Ruta, datos: object) -> None:
    """Guarda ``datos`` como JSON con sangría y acentos legibles.

    Reemplaza el archivo de forma atómica (ver la explicación del módulo).
    """
    ruta = _a_ruta(ruta)

    def volcar(archivo: IO[str]) -> None:
        json.dump(
            datos,
            archivo,
            ensure_ascii=False,
            indent=2,
            default=_serializar,
            allow_nan=False,
        )
        archivo.write("\n")

    try:
        _escribir_atomico(ruta, volcar)
    except ValueError as error:
        # allow_nan=False lanza ValueError con NaN o Infinity; json también
        # lo lanza con referencias circulares.
        raise TipoDeDatoInvalido(
            "Los datos no se pueden guardar como JSON (NaN, Infinity o "
            "referencias circulares)",
            "dato",
            None,
        ) from error
    except RecursionError as error:
        raise TipoDeDatoInvalido(
            "Los datos están demasiado anidados para guardarse",
            "dato",
            None,
        ) from error


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


def leer_csv(
    ruta: Ruta,
    *,
    columnas_requeridas: Iterable[str] = (),
    tamano_maximo: int = TAMANO_MAXIMO_BYTES,
) -> list[dict[str, str]]:
    """Lee un CSV con encabezado y devuelve una lista de diccionarios.

    Todos los valores salen como texto: convertirlos y validarlos es trabajo
    de quien conoce el significado de cada columna. Un archivo con solo el
    encabezado devuelve una lista vacía. Las líneas en blanco se ignoran, así
    que "la fila 3" es la tercera fila con datos, sin contar el encabezado.

    Lanza ``FormatoInvalido`` si el archivo está vacío, repite columnas, le
    faltan ``columnas_requeridas`` o alguna fila tiene más o menos celdas
    que el encabezado.
    """
    ruta = _a_ruta(ruta)
    _comprobar_tamano(ruta, tamano_maximo)
    try:
        # utf-8-sig quita el BOM que Excel agrega al guardar como UTF-8.
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            lector = csv.reader(archivo, strict=True)
            filas = list(lector)
    except UnicodeDecodeError as error:
        raise FormatoInvalido(
            f"{ruta.name} no está en UTF-8", "archivo", ruta.name
        ) from error
    except csv.Error as error:
        raise FormatoInvalido(
            f"{ruta.name} no es un CSV válido: {error}",
            "archivo",
            ruta.name,
        ) from error
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, "no se pudo leer") from error

    if not filas:
        raise FormatoInvalido(
            f"{ruta.name} está vacío: falta el encabezado",
            "archivo",
            ruta.name,
        )
    encabezado = [columna.strip() for columna in filas[0]]
    _comprobar_encabezado(ruta.name, encabezado, columnas_requeridas)

    resultado: list[dict[str, str]] = []
    numero = 0
    for fila in filas[1:]:
        if not fila:
            continue  # línea en blanco, por ejemplo al final del archivo
        numero += 1
        if len(fila) != len(encabezado):
            raise FormatoInvalido(
                f"En {ruta.name}, la fila {numero} tiene {len(fila)} "
                f"celdas y se esperaban {len(encabezado)}",
                "archivo",
                ruta.name,
            )
        resultado.append(dict(zip(encabezado, fila, strict=True)))
    return resultado


def _comprobar_encabezado(
    nombre: str, encabezado: Sequence[str], requeridas: Iterable[str]
) -> None:
    if len(set(encabezado)) != len(encabezado):
        raise FormatoInvalido(
            f"El encabezado de {nombre} repite columnas",
            "archivo",
            nombre,
        )
    faltantes = [c for c in requeridas if c not in encabezado]
    if faltantes:
        raise FormatoInvalido(
            f"A {nombre} le faltan las columnas: {', '.join(faltantes)}",
            "archivo",
            nombre,
        )


def _celda(valor: object, *, proteger_formulas: bool) -> str:
    """Texto de una celda: vacío para ``None`` y ISO para fechas."""
    if valor is None:
        return ""
    if isinstance(valor, datetime | date | UUID):
        # Misma forma que en JSON, para que ambos formatos se parezcan.
        texto = _serializar(valor)
        return str(texto)
    texto = str(valor)
    # Solo se protege el texto. Un número negativo (-5.0) no es fórmula.
    if (
        proteger_formulas
        and isinstance(valor, str)
        and texto.startswith(PREFIJOS_DE_FORMULA)
    ):
        return "'" + texto
    return texto


def escribir_csv(
    ruta: Ruta,
    filas: Iterable[Mapping[str, object]],
    columnas: Sequence[str],
    *,
    proteger_formulas: bool = True,
) -> None:
    """Guarda ``filas`` en un CSV con ``columnas`` como encabezado.

    ``None`` se guarda como celda vacía. Una fila con una clave que no está
    en ``columnas`` es un error (``FormatoInvalido``). Con
    ``proteger_formulas`` (lo normal), el texto que empieza con ``=``, ``+``,
    ``-``, ``@``, tabulador o retorno de carro se guarda con un apóstrofo
    delante para que Excel no lo ejecute.
    """
    ruta = _a_ruta(ruta)
    columnas = list(columnas)
    if len(set(columnas)) != len(columnas):
        raise FormatoInvalido(
            "Las columnas del CSV no pueden repetirse", "columnas", columnas
        )

    def volcar(archivo: IO[str]) -> None:
        escritor = csv.writer(archivo)
        escritor.writerow(columnas)
        for posicion, fila in enumerate(filas, start=1):
            sobrantes = [clave for clave in fila if clave not in columnas]
            if sobrantes:
                raise FormatoInvalido(
                    f"La fila {posicion} trae columnas que no están en el "
                    f"encabezado: {', '.join(map(str, sobrantes))}",
                    "columnas",
                    sobrantes,
                )
            escritor.writerow(
                [
                    _celda(fila.get(c), proteger_formulas=proteger_formulas)
                    for c in columnas
                ]
            )

    _escribir_atomico(ruta, volcar, newline="")


# ---------------------------------------------------------------------------
# Escritura atómica
# ---------------------------------------------------------------------------


def _escribir_atomico(
    ruta: Path,
    escribir: Callable[[IO[str]], None],
    *,
    newline: str | None = None,
) -> None:
    """Escribe con ``escribir`` en un temporal y lo mueve sobre ``ruta``.

    Si ``escribir`` o el movimiento fallan, el archivo anterior no se toca y
    el temporal se borra (``finally``). El temporal se crea en la misma
    carpeta para que el reemplazo sea de un solo paso (``os.replace``) y con
    permisos solo para quien lo creó.
    """
    temporal: Path | None = None
    terminado = False
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding=CODIFICACION,
            newline=newline,
            dir=ruta.parent,
            prefix=f".{ruta.name}.",
            suffix=".tmp",
            delete=False,
        ) as archivo:
            temporal = Path(archivo.name)
            escribir(archivo)
        os.replace(temporal, ruta)
        terminado = True
    except OSError as error:
        raise ArchivoNoDisponible(ruta.name, "no se pudo escribir") from error
    finally:
        if not terminado and temporal is not None:
            with contextlib.suppress(OSError):
                temporal.unlink()
