"""Pruebas de ``GET /plantas/{id}/lecturas`` (B14) con servicios falsos.

Comprueban la capa web: que el rango y el límite se validan antes de llegar al
servicio, que región y persona salen del token, que una planta ajena es 404 y
que un MongoDB caído se ve como 503 sin datos internos.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.excepciones import (  # noqa: E402
    ErrorDeBaseDeDatos,
    FechaInvalida,
    NodoNoDisponible,
    PlantaNoEncontrada,
)
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from tests.fabricas import (  # noqa: E402
    AHORA,
    PLANTA_ID,
    USUARIO_ID,
    hacer_lectura_ambiente,
    hacer_lectura_humedad,
    hacer_usuario,
)
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

RUTA = f"/plantas/{PLANTA_ID}/lecturas"


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


@pytest.fixture
def usuario():
    return hacer_usuario(region_id=3, usuario_id=USUARIO_ID)


@pytest.fixture
def lecturas():
    return Falso({"de_la_planta": []})


@pytest.fixture
def cliente(lecturas, tokens, usuario):
    servicios = Servicios(
        cuentas=Falso({"obtener_perfil": usuario}),
        jardin=Falso(),
        administracion=Falso(),
        tokens=tokens,
        lecturas=lecturas,
    )
    return TestClient(crear_app(servicios), raise_server_exceptions=False)


@pytest.fixture
def cabeceras(tokens, usuario):
    return {"Authorization": f"Bearer {tokens.emitir(usuario)}"}


def test_sin_token_es_401_y_no_se_consulta_nada(cliente, lecturas):
    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 401
    assert lecturas.llamadas == []


def test_las_lecturas_salen_con_las_medidas_de_su_tipo(
    cliente, lecturas, cabeceras
):
    lecturas.respuestas["de_la_planta"] = [
        hacer_lectura_humedad(humedad_suelo_pct=31.5),
        hacer_lectura_ambiente(temperatura_c=24, humedad_relativa_pct=55),
    ]

    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 200
    humedad, ambiente = respuesta.json()
    assert humedad["tipo"] == "humedad"
    assert humedad["humedad_suelo_pct"] == 31.5
    assert humedad["temperatura_c"] is None
    assert ambiente["tipo"] == "ambiente"
    assert ambiente["temperatura_c"] == 24
    assert ambiente["humedad_suelo_pct"] is None


def test_la_respuesta_solo_trae_los_campos_publicos(
    cliente, lecturas, cabeceras
):
    lecturas.respuestas["de_la_planta"] = [hacer_lectura_humedad()]

    (lectura,) = cliente.get(RUTA, headers=cabeceras).json()

    assert set(lectura) == {
        "sensor_id",
        "tipo",
        "timestamp",
        "humedad_suelo_pct",
        "temperatura_c",
        "humedad_relativa_pct",
    }


def test_sin_lecturas_es_una_lista_vacia(cliente, cabeceras):
    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_region_y_persona_salen_del_token(
    cliente, lecturas, cabeceras, usuario
):
    cliente.get(RUTA, headers=cabeceras)

    (_, args, kwargs) = lecturas.ultima("de_la_planta")
    assert args == (usuario.region_id, USUARIO_ID, PLANTA_ID)
    assert kwargs == {"desde": None, "hasta": None, "limite": 100}


def test_la_region_o_el_usuario_en_la_url_no_cambian_nada(
    cliente, lecturas, cabeceras, usuario
):
    cliente.get(
        RUTA + f"?region_id=1&usuario_id={UUID(int=9)}", headers=cabeceras
    )

    (_, args, _) = lecturas.ultima("de_la_planta")
    assert args[:2] == (usuario.region_id, USUARIO_ID)


def test_el_rango_y_el_limite_llegan_al_servicio(cliente, lecturas, cabeceras):
    desde = AHORA - timedelta(days=2)
    hasta = AHORA - timedelta(days=1)

    respuesta = cliente.get(
        RUTA,
        params={
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "limite": 25,
        },
        headers=cabeceras,
    )

    assert respuesta.status_code == 200
    (_, _, kwargs) = lecturas.ultima("de_la_planta")
    assert kwargs == {"desde": desde, "hasta": hasta, "limite": 25}


def test_una_fecha_con_zona_distinta_se_entiende(cliente, lecturas, cabeceras):
    cliente.get(
        RUTA, params={"desde": "2026-11-27T06:00:00-06:00"}, headers=cabeceras
    )

    (_, _, kwargs) = lecturas.ultima("de_la_planta")
    assert kwargs["desde"] == datetime(2026, 11, 27, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "consulta",
    [
        {"limite": 0},
        {"limite": 1001},
        {"limite": -5},
        {"limite": "muchos"},
        {"desde": "ayer"},
        {"hasta": "2026-13-45T00:00:00Z"},
        {"desde": "$ne"},
        {"limite": "1; db.dropDatabase()"},
    ],
)
def test_un_parametro_malo_es_422_y_no_llega_al_servicio(
    cliente, lecturas, cabeceras, consulta
):
    respuesta = cliente.get(RUTA, params=consulta, headers=cabeceras)

    assert respuesta.status_code == 422
    assert lecturas.llamadas == []
    for valor in consulta.values():
        assert str(valor) not in respuesta.text


def test_los_operadores_de_mongodb_en_la_url_no_hacen_nada(
    cliente, lecturas, cabeceras
):
    respuesta = cliente.get(
        RUTA + "?desde[$gt]=2020-01-01T00:00:00Z&limite[$ne]=1",
        headers=cabeceras,
    )

    (_, _, kwargs) = lecturas.ultima("de_la_planta")
    assert respuesta.status_code == 200
    assert kwargs == {"desde": None, "hasta": None, "limite": 100}


def test_un_id_de_planta_que_no_es_uuid_es_422(cliente, lecturas, cabeceras):
    respuesta = cliente.get("/plantas/no-es-uuid/lecturas", headers=cabeceras)

    assert respuesta.status_code == 422
    assert lecturas.llamadas == []


def test_una_fecha_sin_zona_horaria_es_422_con_el_campo(
    cliente, lecturas, cabeceras
):
    lecturas.respuestas["de_la_planta"] = FechaInvalida(
        "Las fechas deben llevar zona horaria", "desde", "2026-11-27T12:00:00"
    )

    respuesta = cliente.get(
        RUTA, params={"desde": "2026-11-27T12:00:00"}, headers=cabeceras
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["campo"] == "desde"
    assert "2026-11-27T12:00:00" not in respuesta.text


def test_una_planta_ajena_es_404_y_no_repite_su_id(
    cliente, lecturas, cabeceras
):
    lecturas.respuestas["de_la_planta"] = PlantaNoEncontrada(PLANTA_ID, 3)

    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 404
    assert str(PLANTA_ID) not in respuesta.text


def test_mongodb_caido_es_503_sin_datos_internos(cliente, lecturas, cabeceras):
    lecturas.respuestas["de_la_planta"] = NodoNoDisponible(3, "MongoDB")

    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 503
    detalle = "El servicio no está disponible por ahora; intenta de nuevo"
    assert respuesta.json() == {"detalle": detalle, "campo": None}


def test_un_error_de_mongodb_es_500_generico(cliente, lecturas, cabeceras):
    lecturas.respuestas["de_la_planta"] = ErrorDeBaseDeDatos(
        "OperationFailure"
    )

    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 500
    assert respuesta.json() == {"detalle": "Error interno", "campo": None}


def test_sin_lecturas_configuradas_es_500_generico(tokens, usuario, cabeceras):
    servicios = Servicios(
        cuentas=Falso({"obtener_perfil": usuario}),
        jardin=Falso(),
        administracion=Falso(),
        tokens=tokens,
    )
    cliente = TestClient(crear_app(servicios), raise_server_exceptions=False)

    respuesta = cliente.get(RUTA, headers=cabeceras)

    assert respuesta.status_code == 500
    assert respuesta.json() == {"detalle": "Error interno", "campo": None}
