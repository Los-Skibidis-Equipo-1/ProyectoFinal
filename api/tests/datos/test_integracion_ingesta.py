"""Pruebas de integración de B15 contra un PostgreSQL de verdad.

Comprueban el criterio del issue #35 que solo se ve con la base real: una
lectura de humedad baja crea la alerta **por el trigger de A6**, sin que la
API inserte nada en ``alerta``. Se usa la ingesta de verdad (credencial,
PostgreSQL real, ``plantas_api``) y un MongoDB de mentira, porque aquí no se
prueba MongoDB. Si no hay base configurada se SALTAN (así corre el CI).

Se corren igual que las de B9 (ver tests/datos/test_integracion_postgres.py):
``PLANTAS_PRUEBAS_PG=1``, la región, la dirección de su nodo y las
contraseñas ``PG_PASS_API`` y ``PG_PASS_ADMIN``. Además hace falta que la
base tenga aplicados los triggers de A6 (db/05_triggers.sql).
"""

import os
from datetime import UTC, datetime, timedelta

import pytest

from plantas.datos.mongo import NodosMongo, RepositorioDeLecturas
from plantas.dominio.excepciones import PlantaInactiva, TokenInvalido
from plantas.seguridad.dispositivos import CredencialesDeDispositivo
from plantas.servicios.ingesta import ServicioDeIngesta
from plantas.servicios.nodos import Nodos
from tests.datos import test_integracion_postgres as base
from tests.datos.falsos_mongo import ControladorFalso

pytestmark = pytest.mark.skipif(
    not os.environ.get("PLANTAS_PRUEBAS_PG"),
    reason="Define PLANTAS_PRUEBAS_PG para probar contra un PostgreSQL real",
)

CREDENCIALES = CredencialesDeDispositivo("d" * 40)

# Las fixtures y ayudas de B9 se reutilizan tal cual.
psycopg = base.psycopg
region = base.region
conexion = base.conexion
admin = base.admin
especie_id = base.especie_id
un_usuario = base.un_usuario
una_planta = base.una_planta
guardar = base.guardar


@pytest.fixture
def mongo(region):
    controlador = ControladorFalso()
    entorno = {
        f"MONGO_{nombre}_HOST": f"mongo-{nombre.lower()}"
        for nombre in ("NORTE", "CENTRO", "SUR")
    }
    entorno["MONGO_PASS_API"] = "clave-de-mentira"
    return RepositorioDeLecturas(
        NodosMongo(entorno, controlador=controlador), esperar=lambda _: None
    )


@pytest.fixture
def ingesta(mongo):
    return ServicioDeIngesta(Nodos(), mongo, CREDENCIALES)


def un_sensor(admin, planta, tipo="humedad", activo=True):
    sensor_id = admin.consultar(
        "INSERT INTO sensor (region_id, planta_id, tipo, activo) "
        "VALUES (%s, %s, %s, %s) RETURNING sensor_id",
        (admin.region, planta.planta_id, tipo, activo),
    )[0][0]
    return sensor_id, CREDENCIALES.emitir(admin.region, sensor_id)


def alertas_de(admin, planta):
    return admin.consultar(
        "SELECT tipo, estado FROM alerta WHERE region_id = %s "
        "AND planta_id = %s ORDER BY fecha_generada, tipo",
        (admin.region, planta.planta_id),
    )


def humedad_de(admin, planta):
    return admin.consultar(
        "SELECT humedad_actual, fecha_ultima_lectura FROM planta "
        "WHERE region_id = %s AND planta_id = %s",
        (admin.region, planta.planta_id),
    )[0]


@pytest.fixture
def montaje(conexion, admin, region, especie_id):
    """Una persona con una planta (especie ideal: 40 a 70 %) y su sensor."""
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    sensor_id, credencial = un_sensor(admin, planta)
    return planta, sensor_id, credencial


def test_una_lectura_baja_crea_la_alerta_por_el_trigger(
    ingesta, admin, montaje
):
    planta, _, credencial = montaje

    resultado = ingesta.registrar(credencial, {"humedad_suelo_pct": 12})

    assert (resultado.guardada, resultado.planta_actualizada) == (True, True)
    assert float(humedad_de(admin, planta)[0]) == 12.0
    assert alertas_de(admin, planta) == [("humedad_baja", "pendiente")]


def test_una_lectura_normal_no_crea_alerta(ingesta, admin, montaje):
    planta, _, credencial = montaje

    ingesta.registrar(credencial, {"humedad_suelo_pct": 55})

    assert alertas_de(admin, planta) == []
    assert float(humedad_de(admin, planta)[0]) == 55.0


def test_una_lectura_alta_crea_la_alerta_de_humedad_alta(
    ingesta, admin, montaje
):
    planta, _, credencial = montaje

    ingesta.registrar(credencial, {"humedad_suelo_pct": 95})

    assert alertas_de(admin, planta) == [("humedad_alta", "pendiente")]


def test_otra_lectura_baja_no_repite_la_alerta(ingesta, admin, montaje):
    planta, _, credencial = montaje
    ahora = datetime.now(UTC)

    ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 12, "timestamp": ahora - timedelta(minutes=2)},
    )
    ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 9, "timestamp": ahora - timedelta(minutes=1)},
    )

    assert alertas_de(admin, planta) == [("humedad_baja", "pendiente")]
    assert float(humedad_de(admin, planta)[0]) == 9.0


def test_al_volver_a_lo_normal_el_trigger_atiende_la_alerta(
    ingesta, admin, montaje
):
    planta, _, credencial = montaje
    ahora = datetime.now(UTC)

    ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 12, "timestamp": ahora - timedelta(minutes=2)},
    )
    ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 60, "timestamp": ahora - timedelta(minutes=1)},
    )

    assert alertas_de(admin, planta) == [("humedad_baja", "atendida")]


def test_una_lectura_atrasada_no_pisa_a_la_ultima(ingesta, admin, montaje):
    planta, _, credencial = montaje
    ahora = datetime.now(UTC)
    ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 60, "timestamp": ahora - timedelta(minutes=1)},
    )

    resultado = ingesta.registrar(
        credencial,
        {"humedad_suelo_pct": 5, "timestamp": ahora - timedelta(hours=1)},
    )

    assert resultado.guardada is True
    assert resultado.planta_actualizada is False
    assert float(humedad_de(admin, planta)[0]) == 60.0
    assert alertas_de(admin, planta) == []


def test_repetir_la_misma_lectura_no_cambia_nada(ingesta, admin, montaje):
    planta, _, credencial = montaje
    cuerpo = {
        "humedad_suelo_pct": 12,
        "timestamp": datetime.now(UTC) - timedelta(minutes=1),
    }
    ingesta.registrar(credencial, cuerpo)

    otra = ingesta.registrar(credencial, cuerpo)

    assert (otra.guardada, otra.planta_actualizada) == (False, False)
    assert alertas_de(admin, planta) == [("humedad_baja", "pendiente")]


def test_una_lectura_de_ambiente_no_toca_la_planta(
    ingesta, admin, conexion, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    _, credencial = un_sensor(admin, planta, tipo="ambiente")

    resultado = ingesta.registrar(
        credencial, {"temperatura_c": 30, "humedad_relativa_pct": 20}
    )

    assert resultado.guardada is True
    assert resultado.planta_actualizada is False
    assert humedad_de(admin, planta) == (None, None)
    assert alertas_de(admin, planta) == []


def test_un_sensor_desactivado_ya_no_puede_mandar_lecturas(
    ingesta, admin, montaje
):
    planta, sensor_id, credencial = montaje
    admin.consultar(
        "UPDATE sensor SET activo = false WHERE region_id = %s "
        "AND sensor_id = %s RETURNING 1",
        (admin.region, sensor_id),
    )

    with pytest.raises(TokenInvalido):
        ingesta.registrar(credencial, {"humedad_suelo_pct": 5})

    assert humedad_de(admin, planta) == (None, None)
    assert alertas_de(admin, planta) == []


def test_una_planta_que_ya_no_esta_activa_rechaza_la_lectura(
    ingesta, admin, montaje
):
    planta, _, credencial = montaje
    admin.consultar(
        "UPDATE planta SET estatus = 'fallecida' WHERE region_id = %s "
        "AND planta_id = %s RETURNING 1",
        (admin.region, planta.planta_id),
    )

    with pytest.raises(PlantaInactiva):
        ingesta.registrar(credencial, {"humedad_suelo_pct": 5})

    assert alertas_de(admin, planta) == []


def test_un_sensor_que_no_existe_se_ve_igual_que_una_credencial_mala(
    ingesta, admin, region
):
    inexistente = CREDENCIALES.emitir(
        region, "99999999-9999-9999-9999-999999999999"
    )

    with pytest.raises(TokenInvalido):
        ingesta.registrar(inexistente, {"humedad_suelo_pct": 5})


def test_la_credencial_de_otra_region_no_abre_este_sensor(
    ingesta, admin, region, montaje
):
    """La credencial va firmada con su región: cambiarla invalida la firma."""
    _, sensor_id, credencial = montaje
    otra_region = 1 if region != 1 else 2
    prefijo, _, resto = credencial.partition(f".{region}.")
    falsa = f"{prefijo}.{otra_region}.{resto}"

    with pytest.raises(TokenInvalido):
        ingesta.registrar(falsa, {"humedad_suelo_pct": 5})
