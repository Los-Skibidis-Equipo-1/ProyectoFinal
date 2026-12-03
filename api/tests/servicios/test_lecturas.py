"""Pruebas de las lecturas de una planta (plantas.servicios.lecturas).

PostgreSQL y MongoDB son falsos: se comprueba el orden de los pasos (primero
de quién es la planta, luego las lecturas), que la región y la persona son
las del token y que una planta ajena no llega a tocar MongoDB.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from plantas.dominio.excepciones import (
    NodoNoDisponible,
    PlantaNoEncontrada,
)
from plantas.servicios import lecturas as modulo
from plantas.servicios.lecturas import ServicioDeLecturas
from tests.fabricas import AHORA, PLANTA_ID, USUARIO_ID, hacer_planta
from tests.servicios.falsos import NodosFalsos

REGION = 3


class RepositorioFalso:
    def __init__(self):
        self.llamadas = []
        self.resultado = ["una lectura"]
        self.falla = None

    def lecturas_de_planta(self, *args):
        self.llamadas.append(args)
        if self.falla:
            raise self.falla
        return self.resultado


@pytest.fixture
def nodos():
    return NodosFalsos()


@pytest.fixture
def repositorio():
    return RepositorioFalso()


@pytest.fixture
def planta_de_la_persona(monkeypatch):
    consultas = []

    def obtener(cursor, region_id, planta_id, *, usuario_id=None):
        consultas.append((cursor, region_id, planta_id, usuario_id))
        return hacer_planta()

    monkeypatch.setattr(modulo, "obtener_planta", obtener)
    return consultas


@pytest.fixture
def servicio(nodos, repositorio):
    return ServicioDeLecturas(nodos, repositorio, ahora=lambda: AHORA)


def test_sin_rango_son_las_ultimas_24_horas_hasta_ahora(
    servicio, repositorio, planta_de_la_persona
):
    resultado = servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID)

    assert resultado == ["una lectura"]
    assert repositorio.llamadas == [
        (REGION, PLANTA_ID, AHORA - timedelta(hours=24), AHORA, 100)
    ]


def test_con_solo_hasta_son_las_24_horas_anteriores_a_ese_momento(
    servicio, repositorio, planta_de_la_persona
):
    hasta = datetime(2026, 11, 1, tzinfo=UTC)

    servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID, hasta=hasta)

    assert repositorio.llamadas[0][2:4] == (hasta - timedelta(hours=24), hasta)


def test_con_solo_desde_llega_hasta_ahora(
    servicio, repositorio, planta_de_la_persona
):
    desde = AHORA - timedelta(hours=3)

    servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID, desde=desde)

    assert repositorio.llamadas[0][2:4] == (desde, AHORA)


def test_el_rango_y_el_limite_que_se_piden_se_respetan(
    servicio, repositorio, planta_de_la_persona
):
    desde = AHORA - timedelta(days=2)
    hasta = AHORA - timedelta(days=1)

    servicio.de_la_planta(
        REGION, USUARIO_ID, PLANTA_ID, desde=desde, hasta=hasta, limite=7
    )

    assert repositorio.llamadas == [(REGION, PLANTA_ID, desde, hasta, 7)]


def test_primero_se_comprueba_la_planta_en_postgres_de_solo_lectura(
    servicio, nodos, planta_de_la_persona
):
    servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID)

    assert nodos.abiertas == [
        (REGION, {"usuario_id": USUARIO_ID, "solo_lectura": True})
    ]
    assert planta_de_la_persona == [
        (nodos.cursor, REGION, PLANTA_ID, USUARIO_ID)
    ]


def test_una_planta_ajena_o_inexistente_no_toca_mongodb(
    monkeypatch, servicio, repositorio
):
    monkeypatch.setattr(modulo, "obtener_planta", lambda *a, **k: None)

    with pytest.raises(PlantaNoEncontrada):
        servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID)

    assert repositorio.llamadas == []


def test_si_postgres_no_responde_no_se_consulta_mongodb(
    repositorio, planta_de_la_persona
):
    nodos = NodosFalsos(
        fallas={REGION: NodoNoDisponible(REGION, "PostgreSQL")}
    )
    servicio = ServicioDeLecturas(nodos, repositorio, ahora=lambda: AHORA)

    with pytest.raises(NodoNoDisponible):
        servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID)

    assert repositorio.llamadas == []


def test_si_mongodb_no_responde_el_error_sube_tal_cual(
    servicio, repositorio, planta_de_la_persona
):
    repositorio.falla = NodoNoDisponible(REGION, "MongoDB")

    with pytest.raises(NodoNoDisponible) as error:
        servicio.de_la_planta(REGION, USUARIO_ID, PLANTA_ID)

    assert error.value.servicio == "MongoDB"


def test_la_planta_se_busca_con_la_persona_del_token_no_con_otra(
    servicio, planta_de_la_persona
):
    otra = UUID(int=77)

    servicio.de_la_planta(REGION, otra, PLANTA_ID)

    assert planta_de_la_persona[0][3] == otra


def test_ahora_por_defecto_es_la_hora_real(
    nodos, repositorio, planta_de_la_persona
):
    antes = datetime.now(UTC)

    ServicioDeLecturas(nodos, repositorio).de_la_planta(
        REGION, USUARIO_ID, PLANTA_ID
    )

    hasta = repositorio.llamadas[0][3]
    assert antes <= hasta <= datetime.now(UTC)
    assert hasta.tzinfo is not None
