"""Guardar y cargar lecturas de sensores en archivos JSON y CSV (B7).

Usa ``archivos.py`` para tocar el disco y ``LecturaSensor`` (B4) para validar
cada lectura. Así los archivos pasan por las mismas reglas que cualquier otro
dato: una humedad de 150 % o una fecha sin zona horaria se rechazan igual
venga de un sensor, de un CSV o de un JSON.

Una fila mala no tira el archivo completo (es el patrón de
``procesar_lecturas_humedad``, B2): se anota su posición y el motivo, y se
sigue con las demás. Lo que sí tira el archivo completo es que esté mal
construido (no es JSON, el CSV no tiene las columnas), porque entonces no se
puede confiar en ninguna fila.

Formato del archivo (ver ``api/ejemplos/``):

- JSON: una lista de documentos, con la misma forma que en MongoDB.
- CSV: una fila por lectura con las columnas de ``COLUMNAS_LECTURAS``. Las
  medidas que no aplican al tipo van vacías.
- ``timestamp`` en ISO 8601 y **con zona horaria** (``2026-11-27T12:00:00Z``).
  Un archivo no es MongoDB: no se supone que sus fechas estén en UTC.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from plantas.datos.archivos import (
    Ruta,
    escribir_csv,
    escribir_json,
    leer_csv,
    leer_json,
)
from plantas.dominio.excepciones import (
    ErrorDeValidacion,
    FechaInvalida,
    FormatoInvalido,
)
from plantas.dominio.lecturas import LecturaSensor

COLUMNAS_LECTURAS = (
    "sensor_id",
    "planta_id",
    "region_id",
    "tipo",
    "timestamp",
    "humedad_suelo_pct",
    "temperatura_c",
    "humedad_relativa_pct",
)
# Las que toda lectura necesita; las medidas dependen del tipo.
COLUMNAS_OBLIGATORIAS = COLUMNAS_LECTURAS[:5]


@dataclass
class ResultadoCarga:
    """Resumen de cargar un archivo: las lecturas buenas y las rechazadas."""

    lecturas: list[LecturaSensor] = field(default_factory=list)
    errores: list[tuple[int, str]] = field(default_factory=list)
    procesadas: int = 0


def _fecha_con_zona(valor: object) -> object:
    """Convierte el texto ISO 8601 a ``datetime`` y exige zona horaria.

    Lo que no es texto se devuelve igual para que la lectura lo rechace con
    su propio mensaje.
    """
    if not isinstance(valor, str):
        return valor
    try:
        fecha = datetime.fromisoformat(valor.strip())
    except ValueError as error:
        raise FechaInvalida(
            "timestamp debe ser una fecha ISO 8601, por ejemplo "
            f"2026-11-27T12:00:00Z (recibido: {valor!r})",
            "timestamp",
            valor,
        ) from error
    if fecha.tzinfo is None:
        raise FechaInvalida(
            "timestamp debe incluir la zona horaria, por ejemplo "
            "2026-11-27T12:00:00Z",
            "timestamp",
            valor,
        )
    return fecha


def _crear_lectura(documento: Mapping[str, object]) -> LecturaSensor:
    """Valida un documento de archivo y crea la lectura del tipo correcto."""
    listo = dict(documento)
    listo["timestamp"] = _fecha_con_zona(listo.get("timestamp"))
    return LecturaSensor.desde_documento(listo)


def _cargar(documentos: Iterable[object]) -> ResultadoCarga:
    """``try``/``except``/``else``/``finally`` sobre cada documento."""
    resultado = ResultadoCarga()
    for posicion, documento in enumerate(documentos, start=1):
        try:
            if not isinstance(documento, Mapping):
                raise FormatoInvalido(
                    "Cada lectura debe ser un objeto con campos, no "
                    f"{type(documento).__name__}",
                    "lectura",
                    documento,
                )
            lectura = _crear_lectura(documento)
        except ErrorDeValidacion as error:
            resultado.errores.append((posicion, error.mensaje))
        else:
            resultado.lecturas.append(lectura)
        finally:
            resultado.procesadas += 1
    return resultado


# --- JSON -------------------------------------------------------------------


def guardar_lecturas_json(
    ruta: Ruta, lecturas: Iterable[LecturaSensor]
) -> None:
    """Guarda las lecturas como una lista de documentos JSON."""
    escribir_json(ruta, [lectura.a_documento() for lectura in lecturas])


def cargar_lecturas_json(ruta: Ruta) -> ResultadoCarga:
    """Carga lecturas desde un JSON que es una lista de documentos."""
    datos = leer_json(ruta)
    if not isinstance(datos, list):
        raise FormatoInvalido(
            "El archivo debe contener una lista de lecturas",
            "archivo",
            type(datos).__name__,
        )
    return _cargar(datos)


# --- CSV --------------------------------------------------------------------


def guardar_lecturas_csv(
    ruta: Ruta, lecturas: Iterable[LecturaSensor]
) -> None:
    """Guarda las lecturas en un CSV: una fila por lectura."""
    filas = [lectura.a_documento() for lectura in lecturas]
    escribir_csv(ruta, filas, COLUMNAS_LECTURAS)


def cargar_lecturas_csv(ruta: Ruta) -> ResultadoCarga:
    """Carga lecturas desde un CSV con las columnas de ``COLUMNAS_LECTURAS``.

    Las celdas vacías se toman como «sin dato»: a una lectura de humedad le
    sobran las celdas de temperatura, y a una de ambiente le sobra la de
    humedad del suelo.
    """
    filas = leer_csv(ruta, columnas_requeridas=COLUMNAS_OBLIGATORIAS)
    documentos = [
        {
            columna: valor.strip()
            for columna, valor in fila.items()
            if valor.strip() != ""
        }
        for fila in filas
    ]
    return _cargar(documentos)
