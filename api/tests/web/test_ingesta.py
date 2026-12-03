"""Pruebas de ``POST /lecturas`` (B15) con servicios falsos.

Comprueban la capa web: que la credencial de dispositivo y el token de una
persona no se confunden, que el cuerpo es estricto (sin identidad, sin
operadores, sin tipos raros), los códigos de estado y que ningún error repite
lo que mandó el cliente.
"""

import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.excepciones import (  # noqa: E402
    ErrorDeValidacion,
    LecturaNoGuardada,
    NodoNoDisponible,
    OpcionNoPermitida,
    PlantaInactiva,
    TokenInvalido,
)
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.servicios.ingesta import ResultadoDeIngesta  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from plantas.web.errores import MENSAJE_401  # noqa: E402
from tests.fabricas import (  # noqa: E402
    PLANTA_ID,
    SENSOR_ID,
    USUARIO_ID,
    hacer_usuario,
)
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

CREDENCIAL = "pl1.2." + str(SENSOR_ID) + "." + "A" * 43
CABECERAS = {"Authorization": f"Bearer {CREDENCIAL}"}


@pytest.fixture
def ingesta():
    return Falso({"registrar": ResultadoDeIngesta(True, True)})


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


@pytest.fixture
def cliente(ingesta, tokens):
    usuario = hacer_usuario(region_id=2, usuario_id=USUARIO_ID)
    servicios = Servicios(
        cuentas=Falso({"obtener_perfil": usuario}),
        jardin=Falso(),
        administracion=Falso(),
        tokens=tokens,
        ingesta=ingesta,
    )
    return TestClient(crear_app(servicios), raise_server_exceptions=False)


def mandar(cliente, cuerpo, cabeceras=CABECERAS):
    return cliente.post("/lecturas", json=cuerpo, headers=cabeceras)


def test_una_lectura_nueva_es_201_y_dice_que_paso(cliente, ingesta):
    respuesta = mandar(cliente, {"humedad_suelo_pct": 21.5})

    assert respuesta.status_code == 201
    assert respuesta.json() == {"guardada": True, "planta_actualizada": True}
    (_, args, _) = ingesta.ultima("registrar")
    assert args == (CREDENCIAL, {"humedad_suelo_pct": 21.5})


def test_una_lectura_repetida_es_200(cliente, ingesta):
    ingesta.respuestas["registrar"] = ResultadoDeIngesta(False, False)

    respuesta = mandar(cliente, {"humedad_suelo_pct": 21.5})

    assert respuesta.status_code == 200
    assert respuesta.json() == {"guardada": False, "planta_actualizada": False}


def test_el_timestamp_con_zona_llega_al_servicio(cliente, ingesta):
    mandar(
        cliente,
        {
            "humedad_suelo_pct": 30,
            "timestamp": "2026-11-27T06:00:00-06:00",
        },
    )

    (_, args, _) = ingesta.ultima("registrar")
    assert args[1]["timestamp"].isoformat() == "2026-11-27T06:00:00-06:00"


def test_las_medidas_de_ambiente_llegan_al_servicio(cliente, ingesta):
    mandar(cliente, {"temperatura_c": 24.5, "humedad_relativa_pct": 55})

    (_, args, _) = ingesta.ultima("registrar")
    assert args[1] == {"temperatura_c": 24.5, "humedad_relativa_pct": 55}


def test_un_entero_vale_como_medida(cliente, ingesta):
    assert mandar(cliente, {"humedad_suelo_pct": 30}).status_code == 201


def test_sin_credencial_es_401(cliente, ingesta):
    respuesta = cliente.post("/lecturas", json={"humedad_suelo_pct": 30})

    assert respuesta.status_code == 401
    assert respuesta.json()["detalle"] == MENSAJE_401
    assert ingesta.llamadas == []


def test_una_credencial_mala_es_el_mismo_401(cliente, ingesta):
    ingesta.respuestas["registrar"] = TokenInvalido()

    respuesta = mandar(cliente, {"humedad_suelo_pct": 30})

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detalle": MENSAJE_401, "campo": None}
    assert CREDENCIAL not in respuesta.text


def test_el_token_de_una_persona_llega_igual_al_servicio_que_lo_rechaza(
    cliente, ingesta, tokens
):
    """La ruta no confía en nada: la credencial se comprueba en el servicio.
    Un JWT de persona no pasa la forma de una credencial de dispositivo."""
    ingesta.respuestas["registrar"] = TokenInvalido()
    usuario = hacer_usuario(region_id=2, usuario_id=USUARIO_ID)
    jwt = {"Authorization": f"Bearer {tokens.emitir(usuario)}"}

    respuesta = mandar(cliente, {"humedad_suelo_pct": 30}, jwt)

    assert respuesta.status_code == 401


def test_la_credencial_de_dispositivo_no_abre_las_rutas_de_personas(
    cliente,
):
    for ruta in ("/yo", "/plantas", "/alertas"):
        respuesta = cliente.get(ruta, headers=CABECERAS)

        assert respuesta.status_code == 401, ruta


@pytest.mark.parametrize(
    "esquema", ["Basic " + CREDENCIAL, "Token " + CREDENCIAL, CREDENCIAL]
)
def test_otro_esquema_de_autorizacion_es_401(cliente, ingesta, esquema):
    respuesta = mandar(
        cliente, {"humedad_suelo_pct": 30}, {"Authorization": esquema}
    )

    assert respuesta.status_code == 401
    assert ingesta.llamadas == []


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"humedad_suelo_pct": 30, "planta_id": str(PLANTA_ID)},
        {"humedad_suelo_pct": 30, "region_id": 1},
        {"humedad_suelo_pct": 30, "sensor_id": str(SENSOR_ID)},
        {"humedad_suelo_pct": 30, "tipo": "ambiente"},
        {"humedad_suelo_pct": {"$ne": ""}},
        {"humedad_suelo_pct": {"$gt": 0}},
        {"humedad_suelo_pct": "30"},
        {"humedad_suelo_pct": True},
        {"humedad_suelo_pct": None, "temperatura_c": [1]},
        {"humedad_suelo_pct": "NaN"},
        {"timestamp": "ayer"},
        {"timestamp": "2026-11-27T12:00:00"},
        {"timestamp": 1764244800},
        {"timestamp": {"$gt": ""}},
    ],
)
def test_un_cuerpo_raro_es_422_y_no_llega_al_servicio(
    cliente, ingesta, cuerpo
):
    respuesta = mandar(cliente, cuerpo)

    assert respuesta.status_code == 422
    assert ingesta.llamadas == []
    for dato in ("$ne", "$gt", "ayer", str(PLANTA_ID)):
        assert dato not in respuesta.text


@pytest.mark.parametrize("numero", ["NaN", "Infinity", "-Infinity"])
def test_nan_e_infinito_en_el_cuerpo_son_422(cliente, ingesta, numero):
    respuesta = cliente.post(
        "/lecturas",
        content=f'{{"humedad_suelo_pct": {numero}}}',
        headers={**CABECERAS, "Content-Type": "application/json"},
    )

    assert respuesta.status_code == 422
    assert ingesta.llamadas == []


@pytest.mark.parametrize("cuerpo", [[], "texto", 5, None])
def test_un_cuerpo_que_no_es_objeto_es_422(cliente, ingesta, cuerpo):
    assert mandar(cliente, cuerpo).status_code == 422
    assert ingesta.llamadas == []


def test_un_cuerpo_que_no_es_json_es_422(cliente, ingesta):
    respuesta = cliente.post(
        "/lecturas",
        content="{no es json",
        headers={**CABECERAS, "Content-Type": "application/json"},
    )

    assert respuesta.status_code == 422
    assert "no es json" not in respuesta.text


def test_un_cuerpo_enorme_es_413(cliente, ingesta):
    respuesta = cliente.post(
        "/lecturas",
        content=json.dumps({"humedad_suelo_pct": 30, "x": "a" * 70_000}),
        headers={**CABECERAS, "Content-Type": "application/json"},
    )

    assert respuesta.status_code == 413
    assert ingesta.llamadas == []


def test_un_error_de_validacion_del_dominio_es_422_con_el_campo(
    cliente, ingesta
):
    ingesta.respuestas["registrar"] = OpcionNoPermitida(
        "Un sensor de humedad no manda: temperatura_c", "temperatura_c", None
    )

    respuesta = mandar(cliente, {"temperatura_c": 20})

    assert respuesta.status_code == 422
    assert respuesta.json()["campo"] == "temperatura_c"


def test_un_valor_fuera_de_rango_no_se_repite_en_la_respuesta(
    cliente, ingesta
):
    ingesta.respuestas["registrar"] = ErrorDeValidacion(
        "humedad del suelo debe estar entre 0 y 100 (recibido: 777.5)",
        "humedad_suelo_pct",
        777.5,
    )

    respuesta = mandar(cliente, {"humedad_suelo_pct": 777.5})

    assert respuesta.status_code == 422
    assert "777.5" not in respuesta.text


def test_una_planta_inactiva_es_409(cliente, ingesta):
    ingesta.respuestas["registrar"] = PlantaInactiva(PLANTA_ID, "fallecida")

    respuesta = mandar(cliente, {"humedad_suelo_pct": 30})

    assert respuesta.status_code == 409


@pytest.mark.parametrize(
    "falla",
    [LecturaNoGuardada(SENSOR_ID, 3), NodoNoDisponible(2, "PostgreSQL")],
)
def test_si_no_se_pudo_guardar_es_503_para_que_el_sensor_reintente(
    cliente, ingesta, falla
):
    ingesta.respuestas["registrar"] = falla

    respuesta = mandar(cliente, {"humedad_suelo_pct": 30})

    assert respuesta.status_code == 503
    assert respuesta.headers["retry-after"] == "5"
    assert str(SENSOR_ID) not in respuesta.text


def test_sin_ingesta_configurada_es_500_generico(tokens):
    servicios = Servicios(
        cuentas=Falso(),
        jardin=Falso(),
        administracion=Falso(),
        tokens=tokens,
    )
    cliente = TestClient(crear_app(servicios), raise_server_exceptions=False)

    respuesta = mandar(cliente, {"humedad_suelo_pct": 30})

    assert respuesta.status_code == 500
    assert respuesta.json() == {"detalle": "Error interno", "campo": None}


def test_get_en_la_ruta_de_ingesta_no_existe(cliente):
    assert cliente.get("/lecturas", headers=CABECERAS).status_code == 405
