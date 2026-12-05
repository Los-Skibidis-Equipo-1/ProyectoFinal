"""Pruebas de plantas, cuidados y alertas (plantas.servicios.jardin).

Repositorio y nodos falsos: se comprueba que cada operación abre la
transacción en la región correcta, con el usuario del token, que una planta
ajena se trata como inexistente y que un dato malo no abre ninguna conexión.
"""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest

from plantas.dominio.excepciones import (
    ErrorDeValidacion,
    PlantaNoEncontrada,
)
from plantas.seguridad.cifrado import Cifrador, generar_llave
from plantas.servicios import jardin as modulo
from plantas.servicios.jardin import ServicioDePlantas
from tests.fabricas import PLANTA_ID, USUARIO_ID, hacer_cuidado, hacer_planta
from tests.servicios.falsos import NodosFalsos

REGION = 2


class Repositorio:
    def __init__(self, monkeypatch, planta=None):
        self.llamadas = []
        self.planta = planta
        self.resultados = {}
        for nombre in (
            "atender_alerta",
            "cambiar_estatus_planta",
            "insertar_planta",
            "listar_alertas",
            "listar_cuidados",
            "listar_especies",
            "listar_plantas",
            "obtener_planta",
            "proximo_riego",
            "registrar_cuidado",
        ):
            monkeypatch.setattr(modulo, nombre, self._hacer(nombre))

    def _hacer(self, nombre):
        def funcion(cursor, *args, **kwargs):
            self.llamadas.append((nombre, args, kwargs))
            if nombre == "obtener_planta":
                return self.planta
            if nombre == "registrar_cuidado":
                return UUID(int=99)
            return self.resultados.get(nombre)

        return funcion

    def nombres(self):
        return [nombre for nombre, _, _ in self.llamadas]

    def llamada(self, nombre):
        return next(c for c in self.llamadas if c[0] == nombre)


@pytest.fixture
def nodos():
    return NodosFalsos()


@pytest.fixture
def servicio(nodos):
    return ServicioDePlantas(nodos, Cifrador(generar_llave()))


def test_las_lecturas_son_de_solo_lectura_y_en_la_region_del_token(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    cuidado = hacer_cuidado()
    repo.resultados.update(
        listar_especies=["e"],
        listar_plantas=["p"],
        listar_cuidados=[cuidado],
        listar_alertas=["a"],
    )

    assert servicio.listar_especies(REGION, USUARIO_ID) == ["e"]
    assert servicio.listar_plantas(REGION, USUARIO_ID) == ["p"]
    assert servicio.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID) == [cuidado]
    assert servicio.listar_alertas(REGION, USUARIO_ID) == ["a"]
    servicio.obtener_planta(REGION, USUARIO_ID, PLANTA_ID)
    servicio.proximo_riego(REGION, USUARIO_ID, PLANTA_ID)

    assert len(nodos.abiertas) == 6
    for region, opciones in nodos.abiertas:
        assert region == REGION
        assert opciones["usuario_id"] == USUARIO_ID
        assert opciones["solo_lectura"] is True


def test_listar_plantas_pide_solo_las_de_la_persona(monkeypatch, servicio):
    repo = Repositorio(monkeypatch)
    servicio.listar_plantas(REGION, USUARIO_ID)
    assert repo.llamada("listar_plantas")[1] == (REGION, USUARIO_ID)


def test_una_planta_ajena_o_inexistente_es_planta_no_encontrada(
    monkeypatch, servicio
):
    repo = Repositorio(monkeypatch, planta=None)

    with pytest.raises(PlantaNoEncontrada):
        servicio.obtener_planta(REGION, USUARIO_ID, PLANTA_ID)

    # La consulta se hace filtrando por el dueño.
    assert repo.llamada("obtener_planta")[2] == {"usuario_id": USUARIO_ID}


@pytest.mark.parametrize(
    "operacion",
    [
        lambda s: s.cambiar_estatus(REGION, USUARIO_ID, PLANTA_ID, "activa"),
        lambda s: s.registrar_cuidado(
            REGION, USUARIO_ID, PLANTA_ID, tipo="riego"
        ),
        lambda s: s.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID),
        lambda s: s.proximo_riego(REGION, USUARIO_ID, PLANTA_ID),
    ],
)
def test_nada_se_hace_sobre_una_planta_que_no_es_de_la_persona(
    monkeypatch, servicio, operacion
):
    repo = Repositorio(monkeypatch, planta=None)

    with pytest.raises(PlantaNoEncontrada):
        operacion(servicio)

    asunto = set(repo.nombres()) - {"obtener_planta"}
    assert asunto == set()


def test_crear_una_planta_la_guarda_con_el_usuario_del_token(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch)

    planta = servicio.crear_planta(
        REGION,
        USUARIO_ID,
        especie_id=4,
        apodo="Helechito",
        tipo_espacio="casa",
        ubicacion_descripcion="Sala",
        fecha_adquisicion=date(2026, 1, 5),
    )

    assert planta.usuario_id == USUARIO_ID
    assert planta.region_id == REGION
    assert planta.estatus == "activa"
    assert repo.llamada("insertar_planta")[1] == (planta,)
    assert nodos.abiertas[0][1] == {"usuario_id": USUARIO_ID}


@pytest.mark.parametrize(
    "cambios",
    [
        {"apodo": ""},
        {"tipo_espacio": "submarino"},
        {"especie_id": 0},
        {"fecha_adquisicion": date(2999, 1, 1)},
    ],
)
def test_un_dato_malo_no_abre_ninguna_conexion(
    monkeypatch, nodos, servicio, cambios
):
    Repositorio(monkeypatch)
    datos = {"especie_id": 1, "apodo": "Fer", "tipo_espacio": "casa"}
    datos.update(cambios)

    with pytest.raises(ErrorDeValidacion):
        servicio.crear_planta(REGION, USUARIO_ID, **datos)

    assert nodos.abiertas == []


def test_cambiar_el_estatus_lo_hace_en_la_misma_transaccion(
    monkeypatch, nodos, servicio
):
    planta = hacer_planta()
    repo = Repositorio(monkeypatch, planta=planta)

    resultado = servicio.cambiar_estatus(
        REGION, USUARIO_ID, PLANTA_ID, "regalada"
    )

    assert resultado is planta
    assert repo.nombres() == ["obtener_planta", "cambiar_estatus_planta"]
    assert repo.llamada("cambiar_estatus_planta")[1] == (planta, "regalada")
    assert len(nodos.abiertas) == 1


def test_registrar_un_cuidado_regresa_su_id_y_lo_valida_antes(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())

    cuidado_id, cuidado = servicio.registrar_cuidado(
        REGION,
        USUARIO_ID,
        PLANTA_ID,
        tipo="riego",
        cantidad_ml=250,
        notas="Con agua reposada",
    )

    assert cuidado_id == UUID(int=99)
    assert cuidado.tipo == "riego"
    assert cuidado.cantidad_ml == 250
    assert repo.nombres() == ["obtener_planta", "registrar_cuidado"]
    opciones = nodos.abiertas[0][1]
    assert opciones["usuario_id"] == USUARIO_ID
    assert opciones["planta_id"] == PLANTA_ID


@pytest.mark.parametrize(
    "cambios",
    [
        {"tipo": "baile"},
        {"tipo": "poda", "cantidad_ml": 100},
        {"tipo": "riego", "cantidad_ml": 0},
        {
            "tipo": "riego",
            "fecha_hora": datetime.now(UTC) + timedelta(days=2),
        },
        {"tipo": "riego", "fecha_hora": datetime(2026, 1, 1)},
    ],
)
def test_un_cuidado_invalido_no_abre_ninguna_conexion(
    monkeypatch, nodos, servicio, cambios
):
    Repositorio(monkeypatch, planta=hacer_planta())

    with pytest.raises(ErrorDeValidacion):
        servicio.registrar_cuidado(REGION, USUARIO_ID, PLANTA_ID, **cambios)

    assert nodos.abiertas == []


def test_proximo_riego_regresa_lo_que_calcula_la_base(monkeypatch, servicio):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    cuando = datetime(2026, 12, 3, tzinfo=UTC)
    repo.resultados["proximo_riego"] = cuando

    assert servicio.proximo_riego(REGION, USUARIO_ID, PLANTA_ID) == cuando


def test_las_alertas_se_filtran_por_estado(monkeypatch, servicio):
    repo = Repositorio(monkeypatch)

    servicio.listar_alertas(REGION, USUARIO_ID, estado="pendiente")

    assert repo.llamada("listar_alertas")[1] == (REGION, USUARIO_ID)
    assert repo.llamada("listar_alertas")[2] == {"estado": "pendiente"}


def test_atender_una_alerta_escribe_en_la_region_del_token(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch)
    alerta = UUID(int=5)

    servicio.atender_alerta(REGION, USUARIO_ID, alerta)

    assert repo.llamada("atender_alerta")[1] == (REGION, alerta, USUARIO_ID)
    region, opciones = nodos.abiertas[0]
    assert region == REGION
    assert "solo_lectura" not in opciones
