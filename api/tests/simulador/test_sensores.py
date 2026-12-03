"""Pruebas del simulador de sensores (plantas.simulador.sensores).

Sin red: la función que abre la conexión se reemplaza por una de mentira.
"""

import io
import json
import urllib.error
from datetime import UTC, datetime

import pytest

from plantas.simulador import sensores
from plantas.simulador.sensores import GeneradorDeLecturas, enviar, main

CREDENCIAL = "pl1.2.00000000-0000-0000-0000-000000000005." + "A" * 43
ENTORNO = {"SENSOR_CREDENCIAL": CREDENCIAL}


class RespuestaFalsa:
    def __init__(self, estado=201, cuerpo=None):
        self.status = estado
        self._cuerpo = json.dumps(cuerpo or {}).encode()

    def read(self):
        return self._cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class Red:
    """Anota las peticiones y responde lo que se le diga, una por llamada."""

    def __init__(self, *respuestas):
        self.peticiones = []
        self.respuestas = list(respuestas)

    def __call__(self, peticion, timeout=None):
        self.peticiones.append((peticion, timeout))
        respuesta = (
            self.respuestas.pop(0) if self.respuestas else RespuestaFalsa()
        )
        if isinstance(respuesta, BaseException):
            raise respuesta
        return respuesta


def error_http(codigo, cuerpo=b'{"detalle": "mal"}'):
    return urllib.error.HTTPError(
        "http://x/lecturas", codigo, "m", {}, io.BytesIO(cuerpo)
    )


# --- generador ---------------------------------------------------------------


def test_la_humedad_normal_se_queda_en_el_rango_sano():
    generador = GeneradorDeLecturas("humedad", semilla=1)

    valores = [generador.siguiente()["humedad_suelo_pct"] for _ in range(200)]

    assert all(42 <= v <= 68 for v in valores)


def test_la_humedad_seca_baja_hasta_pasar_de_10_por_ciento():
    generador = GeneradorDeLecturas("humedad", escenario="seca", semilla=1)

    valores = [generador.siguiente()["humedad_suelo_pct"] for _ in range(30)]

    assert valores[-1] < 10
    assert min(valores) >= 0


def test_la_humedad_encharcada_sube_y_no_pasa_de_100():
    generador = GeneradorDeLecturas(
        "humedad", escenario="encharcada", semilla=1
    )

    valores = [generador.siguiente()["humedad_suelo_pct"] for _ in range(60)]

    assert valores[-1] > 90
    assert max(valores) <= 100


def test_el_ambiente_trae_temperatura_y_humedad_relativa_en_rango():
    generador = GeneradorDeLecturas("ambiente", semilla=3)

    for _ in range(100):
        carga = generador.siguiente()
        assert set(carga) == {"temperatura_c", "humedad_relativa_pct"}
        assert -10 <= carga["temperatura_c"] <= 50
        assert 0 <= carga["humedad_relativa_pct"] <= 100


def test_con_la_misma_semilla_salen_los_mismos_numeros():
    a = GeneradorDeLecturas("humedad", escenario="seca", semilla=7)
    b = GeneradorDeLecturas("humedad", escenario="seca", semilla=7)

    assert [a.siguiente() for _ in range(5)] == [
        b.siguiente() for _ in range(5)
    ]


def test_con_un_momento_agrega_el_timestamp_en_utc():
    momento = datetime(2026, 11, 27, 6, 0, tzinfo=UTC)

    carga = GeneradorDeLecturas("humedad", semilla=1).siguiente(momento)

    assert carga["timestamp"] == "2026-11-27T06:00:00+00:00"


def test_sin_momento_no_hay_timestamp():
    assert "timestamp" not in GeneradorDeLecturas("humedad").siguiente()


@pytest.mark.parametrize(
    ("tipo", "escenario"), [("viento", "normal"), ("humedad", "volcan")]
)
def test_un_tipo_o_escenario_desconocido_se_rechaza(tipo, escenario):
    with pytest.raises(ValueError):
        GeneradorDeLecturas(tipo, escenario=escenario)


# --- enviar ------------------------------------------------------------------


def test_enviar_manda_un_post_json_con_la_credencial():
    red = Red(RespuestaFalsa(201, {"guardada": True}))

    estado, cuerpo = enviar(
        "http://localhost:8000/",
        CREDENCIAL,
        {"humedad_suelo_pct": 20},
        abrir=red,
    )

    ((peticion, tiempo),) = red.peticiones
    assert (estado, cuerpo) == (201, {"guardada": True})
    assert peticion.full_url == "http://localhost:8000/lecturas"
    assert peticion.get_method() == "POST"
    assert peticion.get_header("Authorization") == f"Bearer {CREDENCIAL}"
    assert peticion.get_header("Content-type") == "application/json"
    assert json.loads(peticion.data) == {"humedad_suelo_pct": 20}
    assert tiempo == sensores.SEGUNDOS_DE_ESPERA


def test_un_error_http_regresa_su_estado_y_cuerpo():
    red = Red(error_http(401))

    estado, cuerpo = enviar("http://x", CREDENCIAL, {}, abrir=red)

    assert (estado, cuerpo) == (401, {"detalle": "mal"})


def test_un_error_http_sin_json_regresa_cuerpo_vacio():
    red = Red(error_http(502, b"<html>Bad gateway</html>"))

    assert enviar("http://x", CREDENCIAL, {}, abrir=red) == (502, {})


@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "ftp://x", "localhost:8000", "", "http://", "//x"],
)
def test_solo_se_acepta_http_o_https_con_servidor(url):
    red = Red()

    with pytest.raises(ValueError):
        enviar(url, CREDENCIAL, {}, abrir=red)

    assert red.peticiones == []


# --- línea de comandos -------------------------------------------------------


def correr(argumentos, entorno=ENTORNO, red=None, pausas=None):
    red = red if red is not None else Red()
    pausas = pausas if pausas is not None else []
    codigo = main(argumentos, entorno, abrir=red, dormir=pausas.append)
    return codigo, red, pausas


def test_main_manda_la_cantidad_pedida_con_pausa_entre_lecturas(capsys):
    codigo, red, pausas = correr(
        [
            "--url",
            "http://x",
            "--cantidad",
            "3",
            "--intervalo",
            "2",
            "--semilla",
            "1",
        ]
    )

    assert codigo == 0
    assert len(red.peticiones) == 3
    assert pausas == [2.0, 2.0]
    assert capsys.readouterr().out.count("-> 201") == 3


def test_main_nunca_imprime_la_credencial(capsys):
    correr(["--url", "http://x", "--cantidad", "2"], red=Red(error_http(401)))

    salida = capsys.readouterr()
    assert CREDENCIAL not in salida.out + salida.err


def test_main_termina_con_1_si_alguna_lectura_falla():
    codigo, _, _ = correr(
        ["--url", "http://x", "--cantidad", "2"],
        red=Red(RespuestaFalsa(), error_http(503)),
    )

    assert codigo == 1


def test_main_termina_con_1_si_la_api_rechaza_la_credencial():
    codigo, _, _ = correr(
        ["--url", "http://x", "--cantidad", "1"], red=Red(error_http(401))
    )

    assert codigo == 1


def test_main_sin_respuesta_cuenta_como_falla_y_no_imprime_el_detalle(capsys):
    codigo, _, _ = correr(
        ["--url", "http://x", "--cantidad", "1"],
        red=Red(ConnectionRefusedError("secreto-interno 10.0.0.9")),
    )

    salida = capsys.readouterr().out
    assert codigo == 1
    assert "ConnectionRefusedError" in salida
    assert "secreto-interno" not in salida


def test_main_sin_credencial_no_manda_nada(capsys):
    codigo, red, _ = correr(["--url", "http://x"], entorno={})

    assert codigo == 2
    assert red.peticiones == []
    assert "SENSOR_CREDENCIAL" in capsys.readouterr().err


def test_main_sin_enviar_solo_muestra_y_no_necesita_credencial(capsys):
    codigo, red, _ = correr(
        [
            "--url",
            "http://x",
            "--cantidad",
            "2",
            "--sin-enviar",
            "--semilla",
            "1",
        ],
        entorno={},
    )

    lineas = capsys.readouterr().out.strip().splitlines()
    assert codigo == 0
    assert red.peticiones == []
    assert len(lineas) == 2 and lineas[0].startswith("#1 {")


@pytest.mark.parametrize(
    "argumentos",
    [
        ["--url", "http://x", "--cantidad", "0"],
        ["--url", "http://x", "--cantidad", "1001"],
        ["--url", "http://x", "--intervalo", "-1"],
        ["--url", "http://x", "--intervalo", "3601"],
        ["--url", "file:///etc/passwd"],
    ],
)
def test_main_rechaza_argumentos_fuera_de_rango(argumentos):
    codigo, red, _ = correr(argumentos)

    assert codigo == 2
    assert red.peticiones == []


def test_main_manda_las_medidas_del_tipo_pedido():
    _, red, _ = correr(
        ["--url", "http://x", "--tipo", "ambiente", "--cantidad", "1"]
    )

    ((peticion, _),) = red.peticiones
    assert set(json.loads(peticion.data)) == {
        "temperatura_c",
        "humedad_relativa_pct",
    }
