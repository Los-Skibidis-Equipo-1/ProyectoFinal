"""Datos de PostgreSQL para las gráficas (B16).

Las gráficas se arman con la cuenta de reportes (``plantas_reportes``, grupo
``plantas_lectura``, A7), no con la de la API: esa cuenta **solo puede leer**
las vistas enmascaradas (``vw_planta_reporte`` no trae el apodo de la planta
ni la descripción de su ubicación) y las tablas ``alerta`` y ``especie``. No
puede escribir ni ver usuarios. La contraseña sale de ``PG_PASS_REPORTES``.

Cada nodo guarda solo la partición de su región, así que se consulta **cada
región por separado** y los resultados se juntan después. Toda consulta filtra
por ``region_id`` (igual que el resto de la capa de datos).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from plantas.datos.postgres import conexion_a, transaccion
from plantas.dominio.excepciones import ConfiguracionInvalida
from plantas.dominio.validaciones import validar_region

USUARIO_DE_REPORTES = "plantas_reportes"
VARIABLE_DE_LA_CONTRASENA = "PG_PASS_REPORTES"

# Alertas que piden regar: la humedad ya está baja o toca el riego.
TIPOS_DE_ALERTA_DE_RIEGO = ("humedad_baja", "riego_pendiente")

SQL_PLANTAS_PARA_REPORTE = (
    "SELECT p.planta_id, p.especie_id, e.nombre_comun, "
    "e.humedad_ideal_min, e.humedad_ideal_max, p.estatus, "
    "p.humedad_actual FROM vw_planta_reporte p "
    "JOIN especie e ON e.especie_id = p.especie_id "
    "WHERE p.region_id = %s ORDER BY p.planta_id"
)
SQL_ALERTAS_DE_RIEGO_PARA_REPORTE = (
    "SELECT planta_id, tipo, estado FROM alerta "
    "WHERE region_id = %s AND tipo IN ('humedad_baja', 'riego_pendiente') "
    "ORDER BY fecha_generada, alerta_id"
)


@dataclass(frozen=True)
class PlantaDeReporte:
    region_id: int
    planta_id: UUID
    especie_id: int
    especie: str
    humedad_ideal_min: float
    humedad_ideal_max: float
    estatus: str
    humedad_actual: float | None


@dataclass(frozen=True)
class AlertaDeReporte:
    region_id: int
    planta_id: UUID
    tipo: str
    estado: str


def entorno_de_reportes(entorno: Mapping[str, str]) -> dict[str, str]:
    """El entorno que ve ``conectar``: usuario y contraseña de reportes.

    Reutiliza la configuración de los nodos (dirección, puerto, base) y solo
    cambia la cuenta. Falla si falta ``PG_PASS_REPORTES``; nunca dice su valor.
    """
    contrasena = entorno.get(VARIABLE_DE_LA_CONTRASENA, "").strip()
    if not contrasena:
        raise ConfiguracionInvalida(
            VARIABLE_DE_LA_CONTRASENA, "falta o está vacía"
        )
    return {
        **entorno,
        "PG_USUARIO_API": USUARIO_DE_REPORTES,
        "PG_PASS_API": contrasena,
    }


def plantas_para_reporte(cursor: Any, region_id: int) -> list[PlantaDeReporte]:
    """Las plantas de una región con su especie y su rango ideal de humedad."""
    region = validar_region(region_id)
    cursor.execute(SQL_PLANTAS_PARA_REPORTE, (region,))
    return [
        PlantaDeReporte(
            region_id=region,
            planta_id=fila[0],
            especie_id=fila[1],
            especie=fila[2],
            humedad_ideal_min=float(fila[3]),
            humedad_ideal_max=float(fila[4]),
            estatus=fila[5],
            humedad_actual=None if fila[6] is None else float(fila[6]),
        )
        for fila in cursor.fetchall()
    ]


def alertas_de_riego_para_reporte(
    cursor: Any, region_id: int
) -> list[AlertaDeReporte]:
    """Las alertas de riego (pendientes y atendidas) de una región."""
    region = validar_region(region_id)
    cursor.execute(SQL_ALERTAS_DE_RIEGO_PARA_REPORTE, (region,))
    return [
        AlertaDeReporte(
            region_id=region, planta_id=fila[0], tipo=fila[1], estado=fila[2]
        )
        for fila in cursor.fetchall()
    ]


def leer_region(
    region_id: int,
    entorno: Mapping[str, str],
    *,
    controlador: Any = None,
) -> tuple[list[PlantaDeReporte], list[AlertaDeReporte]]:
    """Plantas y alertas de riego de una región, con la cuenta de reportes,
    en una transacción de solo lectura."""
    region = validar_region(region_id)
    with conexion_a(
        region, entorno_de_reportes(entorno), controlador=controlador
    ) as conexion:
        with transaccion(
            conexion, region_id=region, solo_lectura=True
        ) as cursor:
            return (
                plantas_para_reporte(cursor, region),
                alertas_de_riego_para_reporte(cursor, region),
            )
