"""Pruebas de integración de B16 contra un PostgreSQL de verdad.

Comprueban que las dos consultas de las gráficas funcionan con la cuenta
``plantas_reportes`` (la de solo lectura) sobre las tablas y vistas reales:
que traen lo esperado, que no traen el apodo y que esa cuenta no puede
escribir. Si no hay base configurada se SALTAN (así corre el CI).

Se corren como las de B9 (ver ``test_integracion_postgres.py``), y además::

    $env:PG_PASS_REPORTES = "<la de tu .env>"
"""

import os

import pytest

from plantas.datos import reportes
from plantas.datos.postgres import conectar
from tests.datos import test_integracion_postgres as base

# Las mismas fixtures que las de B9 (la base, el admin, la especie de prueba).
psycopg = base.psycopg
region = base.region
conexion = base.conexion
admin = base.admin
especie_id = base.especie_id

pytestmark = pytest.mark.skipif(
    not (
        os.environ.get("PLANTAS_PRUEBAS_PG")
        and os.environ.get("PG_PASS_REPORTES")
    ),
    reason="Define PLANTAS_PRUEBAS_PG y PG_PASS_REPORTES para probar contra "
    "un PostgreSQL real",
)


def poner_alerta(admin, planta_id, tipo, estado="pendiente"):
    admin.consultar(
        "INSERT INTO alerta (region_id, planta_id, tipo, mensaje, estado, "
        "fecha_atendida) VALUES (%s, %s, %s, 'prueba B16', %s, "
        "CASE WHEN %s = 'atendida' THEN now() END) RETURNING 1",
        (admin.region, planta_id, tipo, estado, estado),
    )


@pytest.fixture
def planta_con_alertas(conexion, admin, region, especie_id):
    usuario = base.un_usuario(admin)
    planta = base.una_planta(usuario, especie_id, apodo="Apodo secreto B16")
    base.guardar(conexion, region, usuario, planta)
    poner_alerta(admin, planta.planta_id, "humedad_baja")
    poner_alerta(admin, planta.planta_id, "humedad_baja", "atendida")
    poner_alerta(admin, planta.planta_id, "riego_pendiente")
    poner_alerta(admin, planta.planta_id, "humedad_alta")
    return planta


def test_las_dos_consultas_traen_la_planta_con_su_especie(
    planta_con_alertas, region
):
    plantas, _ = reportes.leer_region(region, os.environ)

    (suya,) = [
        p for p in plantas if p.planta_id == planta_con_alertas.planta_id
    ]
    assert suya.region_id == region
    assert suya.especie == "Prueba"
    assert (suya.humedad_ideal_min, suya.humedad_ideal_max) == (40.0, 70.0)
    assert suya.estatus == "activa"
    assert "Apodo secreto B16" not in repr(plantas)


def test_solo_vienen_las_alertas_de_riego_pendientes_y_atendidas(
    planta_con_alertas, region
):
    _, alertas = reportes.leer_region(region, os.environ)

    suyas = [a for a in alertas if a.planta_id == planta_con_alertas.planta_id]
    assert sorted((a.tipo, a.estado) for a in suyas) == [
        ("humedad_baja", "atendida"),
        ("humedad_baja", "pendiente"),
        ("riego_pendiente", "pendiente"),
    ]


def probar_sentencia(region, sql, parametros=()):
    """Ejecuta una sentencia con la cuenta de reportes y regresa el error
    que PostgreSQL le dio (o None si la dejó pasar)."""
    entorno = reportes.entorno_de_reportes(os.environ)
    conexion = conectar(region, entorno)
    try:
        cursor = conexion.cursor()
        try:
            cursor.execute(sql, parametros)
        except Exception as error:  # noqa: BLE001 (se devuelve para la prueba)
            return error
        return None
    finally:
        conexion.rollback()
        conexion.close()


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE especie SET humedad_ideal_min = 0",
        "DELETE FROM alerta",
        "INSERT INTO alerta (region_id, planta_id, tipo, mensaje) "
        "VALUES (1, gen_random_uuid(), 'humedad_baja', 'x')",
        "UPDATE planta SET estatus = 'fallecida'",
    ],
)
def test_la_cuenta_de_reportes_no_puede_escribir(
    planta_con_alertas, region, sql
):
    error = probar_sentencia(region, sql)

    assert error is not None
    assert getattr(error, "sqlstate", None) == "42501"  # permiso denegado


def test_la_cuenta_de_reportes_no_puede_leer_el_apodo_de_la_tabla(
    planta_con_alertas, region
):
    error = probar_sentencia(region, "SELECT apodo FROM planta")

    assert error is not None
    assert getattr(error, "sqlstate", None) == "42501"
