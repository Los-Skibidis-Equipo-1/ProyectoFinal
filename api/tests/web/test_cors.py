"""CORS (B11): solo el origen de la web desplegada y localhost en desarrollo.

Criterio del issue #31: «Un origen no permitido es rechazado por CORS
(prueba)». Un navegador manda ``Origin`` y solo deja leer la respuesta si
la API contesta ``Access-Control-Allow-Origin`` con ese mismo origen; la
consulta previa (OPTIONS) de un origen no permitido se responde 400.
"""

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.excepciones import ConfiguracionInvalida  # noqa: E402
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from plantas.web.cors import (  # noqa: E402
    ConfiguracionCors,
    configuracion_cors,
    validar_origen,
)
from tests.servicios.falsos import LLAVE_JWT  # noqa: E402

WEB = "https://plantas-web.azurewebsites.net"
LOCAL = "http://localhost:5173"


def hacer_cliente(entorno):
    servicios = Servicios(
        cuentas=None,
        jardin=None,
        administracion=None,
        tokens=ServicioDeTokens(LLAVE_JWT),
    )
    app = crear_app(servicios, configuracion_cors(entorno))
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def produccion():
    return hacer_cliente({"CORS_ORIGENES": WEB})


@pytest.fixture
def desarrollo():
    return hacer_cliente({"CORS_ORIGENES": WEB, "API_ENTORNO": "desarrollo"})


def consulta_previa(cliente, origen, metodo="POST", cabeceras="authorization"):
    return cliente.options(
        "/sesion",
        headers={
            "Origin": origen,
            "Access-Control-Request-Method": metodo,
            "Access-Control-Request-Headers": cabeceras,
        },
    )


# --- el origen de la web desplegada ------------------------------------------


def test_el_origen_de_la_web_desplegada_se_acepta(produccion):
    respuesta = consulta_previa(produccion, WEB)

    assert respuesta.status_code == 200
    assert respuesta.headers["access-control-allow-origin"] == WEB
    assert "POST" in respuesta.headers["access-control-allow-methods"]
    assert respuesta.headers["access-control-max-age"] == "600"


def test_la_respuesta_real_tambien_lleva_el_origen_permitido(produccion):
    respuesta = produccion.get("/salud", headers={"Origin": WEB})

    assert respuesta.headers["access-control-allow-origin"] == WEB


def test_hasta_un_401_lleva_cors_para_que_la_web_pueda_leerlo(produccion):
    respuesta = produccion.get("/plantas", headers={"Origin": WEB})

    assert respuesta.status_code == 401
    assert respuesta.headers["access-control-allow-origin"] == WEB


# --- orígenes que se rechazan ------------------------------------------------

AJENOS = [
    "https://sitio-malicioso.example",
    "https://plantas-web.azurewebsites.net.malicioso.example",
    "https://malicioso-plantas-web.azurewebsites.net",
    "http://plantas-web.azurewebsites.net",  # otro esquema
    "https://plantas-web.azurewebsites.net:8443",  # otro puerto
    "https://PLANTAS-WEB.azurewebsites.net",  # otro texto
    "https://plantas-web.azurewebsites.net/",
    "null",
    "",
    "*",
]


@pytest.mark.parametrize("origen", AJENOS)
def test_un_origen_no_permitido_es_rechazado_en_la_consulta_previa(
    produccion, origen
):
    respuesta = consulta_previa(produccion, origen)

    assert respuesta.status_code == 400
    assert "access-control-allow-origin" not in respuesta.headers


@pytest.mark.parametrize("origen", AJENOS)
def test_a_un_origen_no_permitido_no_se_le_da_permiso_de_leer(
    produccion, origen
):
    respuesta = produccion.get("/salud", headers={"Origin": origen})

    assert "access-control-allow-origin" not in respuesta.headers
    assert "access-control-allow-credentials" not in respuesta.headers


@pytest.mark.parametrize(
    "origen", [LOCAL, "http://localhost:3000", "http://127.0.0.1:8080"]
)
def test_en_produccion_localhost_tampoco_se_permite(produccion, origen):
    assert consulta_previa(produccion, origen).status_code == 400
    respuesta = produccion.get("/salud", headers={"Origin": origen})
    assert "access-control-allow-origin" not in respuesta.headers


def test_sin_ninguna_configuracion_no_se_permite_ningun_origen():
    cliente = hacer_cliente({})

    assert consulta_previa(cliente, WEB).status_code == 400
    assert consulta_previa(cliente, LOCAL).status_code == 400


# --- desarrollo --------------------------------------------------------------


@pytest.mark.parametrize(
    "origen", [LOCAL, "http://localhost", "http://127.0.0.1:8080", WEB]
)
def test_en_desarrollo_se_permite_localhost_y_la_web(desarrollo, origen):
    respuesta = consulta_previa(desarrollo, origen)

    assert respuesta.status_code == 200
    assert respuesta.headers["access-control-allow-origin"] == origen


@pytest.mark.parametrize(
    "origen",
    [
        "https://localhost:5173",  # solo http en desarrollo
        "http://localhost.malicioso.example",
        "http://localhost:5173.malicioso.example",
        "http://localhost@malicioso.example",
        "http://sub.localhost:5173",
        "http://localhost:abc",
        "http://malicioso.example/localhost",
        "https://sitio-malicioso.example",
    ],
)
def test_en_desarrollo_un_falso_localhost_se_rechaza(desarrollo, origen):
    assert consulta_previa(desarrollo, origen).status_code == 400


# --- lo que se permite hacer -------------------------------------------------


def test_no_se_permiten_credenciales_de_navegador(produccion):
    respuesta = consulta_previa(produccion, WEB)

    assert "access-control-allow-credentials" not in respuesta.headers


@pytest.mark.parametrize("metodo", ["DELETE", "PUT", "TRACE"])
def test_los_metodos_que_la_api_no_usa_se_rechazan(produccion, metodo):
    respuesta = consulta_previa(produccion, WEB, metodo=metodo)

    assert respuesta.status_code == 400


def test_las_cabeceras_que_la_api_no_usa_se_rechazan(produccion):
    respuesta = consulta_previa(produccion, WEB, cabeceras="x-secreta")

    assert respuesta.status_code == 400


def test_se_permiten_authorization_y_content_type(produccion):
    respuesta = consulta_previa(
        produccion, WEB, cabeceras="authorization, content-type"
    )

    assert respuesta.status_code == 200


# --- configuración -----------------------------------------------------------


def test_la_configuracion_acepta_varios_origenes_y_quita_repetidos():
    config = configuracion_cors(
        {"CORS_ORIGENES": f" {WEB} , https://otra.example,{WEB},"}
    )

    assert config.origenes == (WEB, "https://otra.example")
    assert config.patron_localhost is None
    assert config.permite(WEB)
    assert not config.permite("https://otra.example:444")


def test_la_configuracion_vacia_no_permite_nada():
    assert configuracion_cors({}) == ConfiguracionCors(origenes=())
    assert not configuracion_cors({}).permite(WEB)


@pytest.mark.parametrize("valor", ["desarrollo", " Desarrollo ", "DESARROLLO"])
def test_solo_la_palabra_desarrollo_abre_localhost(valor):
    config = configuracion_cors({"API_ENTORNO": valor})
    assert config.permite(LOCAL)


@pytest.mark.parametrize("valor", ["", "produccion", "dev", "true", "1"])
def test_cualquier_otro_valor_se_trata_como_produccion(valor):
    config = configuracion_cors({"API_ENTORNO": valor})
    assert not config.permite(LOCAL)


@pytest.mark.parametrize(
    "origen",
    [
        "*",
        "https://*.azurewebsites.net",
        "https://plantas-web.azurewebsites.net/",
        "https://plantas-web.azurewebsites.net/app",
        "https://plantas-web.azurewebsites.net?x=1",
        "https://plantas-web.azurewebsites.net#x",
        "https://usuario:clave@plantas-web.azurewebsites.net",
        "http://plantas-web.azurewebsites.net",  # http fuera de localhost
        "ftp://plantas-web.azurewebsites.net",
        "plantas-web.azurewebsites.net",
        "https://",
        "https://Plantas-Web.azurewebsites.net",
        "https://plantas-web.azurewebsites.net:99999",
        "https://plantas-web.azurewebsites.net:0",
        "https://plantas-web.azurewebsites.net:abc",
        "null",
    ],
)
def test_un_origen_dudoso_en_la_configuracion_impide_arrancar(origen):
    with pytest.raises(ConfiguracionInvalida) as error:
        configuracion_cors({"CORS_ORIGENES": f"{WEB},{origen}"})

    assert "CORS_ORIGENES" in str(error.value)


@pytest.mark.parametrize(
    "origen",
    [WEB, LOCAL, "http://127.0.0.1:8000", "https://otra.example:8443"],
)
def test_origenes_bien_formados(origen):
    assert validar_origen(origen) == origen


def test_el_uso_normal_de_la_api_no_cambia_con_cors(produccion):
    sin_origen = produccion.get("/salud")

    assert sin_origen.json() == {"estado": "ok"}
    assert "access-control-allow-origin" not in sin_origen.headers


@pytest.mark.parametrize(
    "origen",
    [
        "http://localhost:5173.malicioso.example",
        "http://localhost:5173/",
        "http://localhost:5173 ",
        "http://localhost.malicioso.example",
        "xhttp://localhost:5173",
    ],
)
def test_la_decision_de_permite_tambien_exige_el_origen_completo(origen):
    config = configuracion_cors({"API_ENTORNO": "desarrollo"})

    assert not config.permite(origen)
    assert config.permite(LOCAL)
