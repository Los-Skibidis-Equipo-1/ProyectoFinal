"""Pruebas de la API de punta a punta contra un PostgreSQL de verdad (B10).

Criterios del issue #30: se puede registrar, entrar y listar plantas por
HTTP; el registro y el inicio de sesión funcionan con el correo en
mayúsculas y con espacios a los lados; la llave del HMAC sale de ``.env``.
Pasan por FastAPI, los servicios, el repositorio y la base real, sin
falsos. Si no hay base configurada se SALTAN (así corre el CI).

Se corren igual que las de B9 (ver el encabezado de
``tests/datos/test_integracion_postgres.py``), con la región del **nodo
escritor** de las tablas globales, porque ahí viven el directorio de correos
y el usuario de prueba::

    $env:PLANTAS_PRUEBAS_PG = "1"
    $env:PLANTAS_PRUEBAS_REGION = "1"      # la misma que ESCRITOR_GLOBALES
    $env:ESCRITOR_GLOBALES = "norte"
    $env:API_NODO_NORTE_HOST = "localhost"
    $env:API_NODO_NORTE_PUERTO = "5441"
    $env:PG_PASS_API = "<la de tu .env>"
    $env:PG_PASS_ADMIN = "<la de tu .env>"
    python -m pytest tests/web/test_integracion_api.py -v

Las llaves JWT y HMAC de estas pruebas son de mentira, hechas aquí; no se
usan las de tu ``.env``.
"""

import os
from uuid import UUID, uuid4

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.datos.postgres import region_del_escritor  # noqa: E402
from plantas.seguridad.correo import CalculadoraDeHmac  # noqa: E402
from plantas.web.aplicacion import (  # noqa: E402
    crear_app,
    servicios_desde_entorno,
)
from tests.datos.test_integracion_postgres import Admin  # noqa: E402
from tests.servicios.falsos import LLAVE_HMAC, LLAVE_JWT  # noqa: E402

pytestmark = pytest.mark.skipif(
    not os.environ.get("PLANTAS_PRUEBAS_PG"),
    reason="Define PLANTAS_PRUEBAS_PG para probar contra un PostgreSQL real",
)

CLAVE = "una-contraseña-larga"


@pytest.fixture(scope="module")
def psycopg():
    return pytest.importorskip("psycopg")


@pytest.fixture(scope="module")
def region():
    return int(os.environ.get("PLANTAS_PRUEBAS_REGION", "1"))


@pytest.fixture
def admin(psycopg, region):
    if region_del_escritor(os.environ) != region:
        pytest.skip("Estas pruebas corren en el nodo escritor de las globales")
    admin = Admin(psycopg, region)
    yield admin
    admin.limpiar()


@pytest.fixture
def entorno():
    return {
        **os.environ,
        "JWT_SECRET": LLAVE_JWT,
        "CORREO_HMAC_KEY": LLAVE_HMAC,
    }


@pytest.fixture
def cliente(entorno):
    app = crear_app(servicios_desde_entorno(entorno))
    return TestClient(app, raise_server_exceptions=False)


class Persona:
    """Una cuenta creada por la API, con lo necesario para limpiar."""

    def __init__(self, admin, cliente, nombre="Ana"):
        self.admin = admin
        self.cliente = cliente
        self.correo = f"b10-{uuid4().hex}@example.com"
        self.estado_id = admin.estado_id()
        respuesta = cliente.post(
            "/registro",
            json={
                "nombre": nombre,
                "apellidos": "Prueba",
                "correo": f"  {self.correo.upper()}  ",
                "password": CLAVE,
                "estado_id": self.estado_id,
            },
        )
        assert respuesta.status_code == 201, respuesta.text
        self.datos = respuesta.json()
        self.usuario_id = UUID(self.datos["usuario_id"])
        admin.usuarios.append(self.usuario_id)
        admin.hmacs.append(CalculadoraDeHmac(LLAVE_HMAC).calcular(self.correo))
        self.cabeceras = self._entrar(f" {self.correo.title()} ")

    def _entrar(self, correo):
        respuesta = self.cliente.post(
            "/sesion", json={"correo": correo, "password": CLAVE}
        )
        assert respuesta.status_code == 200, respuesta.text
        return {"Authorization": f"Bearer {respuesta.json()['token']}"}


def test_registro_con_correo_en_mayusculas_y_espacios_deja_entrar(
    cliente, admin
):
    persona = Persona(admin, cliente)

    # Se registró con el correo en MAYÚSCULAS y entre espacios, y se entró
    # con otra forma («Titulo Case»): para el sistema es la misma cuenta.
    assert persona.datos["correo"] == persona.correo
    assert persona.datos["region_id"] == admin.region
    assert "password" not in persona.datos

    perfil = cliente.get("/yo", headers=persona.cabeceras)
    assert perfil.status_code == 200
    assert perfil.json()["usuario_id"] == str(persona.usuario_id)


def test_el_directorio_guarda_el_hmac_y_no_el_correo(cliente, admin):
    persona = Persona(admin, cliente)
    esperado = CalculadoraDeHmac(LLAVE_HMAC).calcular(persona.correo)

    filas = admin.consultar(
        "SELECT correo_hmac, region_id FROM directorio_correo "
        "WHERE correo_hmac = %s",
        (esperado,),
    )
    assert filas == [(esperado, admin.region)]
    todo = admin.consultar("SELECT * FROM directorio_correo")
    assert persona.correo not in str(todo)


def test_un_correo_ya_registrado_es_409_aunque_cambien_las_mayusculas(
    cliente, admin
):
    persona = Persona(admin, cliente)

    repetido = cliente.post(
        "/registro",
        json={
            "nombre": "Otra",
            "apellidos": "Persona",
            "correo": persona.correo.upper(),
            "password": CLAVE,
            "estado_id": persona.estado_id,
        },
    )

    assert repetido.status_code == 409
    assert admin.contar("usuario", "correo", persona.correo) == 1


def test_contrasena_mala_y_correo_desconocido_dan_la_misma_respuesta(
    cliente, admin
):
    persona = Persona(admin, cliente)

    mala = cliente.post(
        "/sesion",
        json={"correo": persona.correo, "password": "otra-contraseña-larga"},
    )
    desconocido = cliente.post(
        "/sesion",
        json={"correo": f"nadie-{uuid4().hex}@example.com", "password": CLAVE},
    )

    assert mala.status_code == desconocido.status_code == 401
    assert mala.text == desconocido.text


def test_se_pueden_registrar_y_listar_plantas(cliente, admin):
    persona = Persona(admin, cliente)
    especie_id = admin.crear_especie()

    vacia = cliente.get("/plantas", headers=persona.cabeceras)
    creada = cliente.post(
        "/plantas",
        json={
            "especie_id": especie_id,
            "apodo": "Fiona",
            "tipo_espacio": "casa",
            "ubicacion_descripcion": "Sala",
            "fecha_adquisicion": "2026-01-05",
        },
        headers=persona.cabeceras,
    )
    lista = cliente.get("/plantas", headers=persona.cabeceras)
    una = cliente.get(
        f"/plantas/{creada.json()['planta_id']}", headers=persona.cabeceras
    )

    assert vacia.json() == []
    assert creada.status_code == 201, creada.text
    assert [p["apodo"] for p in lista.json()] == ["Fiona"]
    assert una.json()["fecha_adquisicion"] == "2026-01-05"
    assert una.json()["estatus"] == "activa"
    especies = cliente.get("/especies", headers=persona.cabeceras).json()
    assert especie_id in [e["especie_id"] for e in especies]


def test_cuidados_recordatorio_y_estatus(cliente, admin):
    persona = Persona(admin, cliente)
    especie_id = admin.crear_especie()
    planta = cliente.post(
        "/plantas",
        json={
            "especie_id": especie_id,
            "apodo": "Fiona",
            "tipo_espacio": "patio",
        },
        headers=persona.cabeceras,
    ).json()
    ruta = f"/plantas/{planta['planta_id']}"

    riego = cliente.post(
        f"{ruta}/cuidados",
        json={"tipo": "riego", "cantidad_ml": 250},
        headers=persona.cabeceras,
    )
    historial = cliente.get(f"{ruta}/cuidados", headers=persona.cabeceras)
    proximo = cliente.get(f"{ruta}/proximo-riego", headers=persona.cabeceras)
    cambio = cliente.patch(
        f"{ruta}/estatus",
        json={"estatus": "regalada"},
        headers=persona.cabeceras,
    )
    ya_inactiva = cliente.post(
        f"{ruta}/cuidados", json={"tipo": "poda"}, headers=persona.cabeceras
    )

    assert riego.status_code == 201, riego.text
    assert [c["tipo"] for c in historial.json()] == ["riego"]
    assert historial.json()[0]["cantidad_ml"] == 250
    assert proximo.json()["proximo_riego"] is not None
    assert cambio.json()["estatus"] == "regalada"
    assert ya_inactiva.status_code == 409


def test_nadie_ve_ni_toca_las_plantas_de_otra_persona(cliente, admin):
    dueno = Persona(admin, cliente, "Dueña")
    intrusa = Persona(admin, cliente, "Intrusa")
    especie_id = admin.crear_especie()
    planta = cliente.post(
        "/plantas",
        json={
            "especie_id": especie_id,
            "apodo": "Mía",
            "tipo_espacio": "casa",
        },
        headers=dueno.cabeceras,
    ).json()
    ruta = f"/plantas/{planta['planta_id']}"

    assert cliente.get("/plantas", headers=intrusa.cabeceras).json() == []
    ajena = {
        "GET": cliente.get(ruta, headers=intrusa.cabeceras),
        "cuidado": cliente.post(
            f"{ruta}/cuidados",
            json={"tipo": "riego"},
            headers=intrusa.cabeceras,
        ),
        "estatus": cliente.patch(
            f"{ruta}/estatus",
            json={"estatus": "fallecida"},
            headers=intrusa.cabeceras,
        ),
        "historial": cliente.get(
            f"{ruta}/cuidados", headers=intrusa.cabeceras
        ),
    }
    inexistente = cliente.get(f"/plantas/{uuid4()}", headers=intrusa.cabeceras)

    for nombre, respuesta in ajena.items():
        assert respuesta.status_code == 404, nombre
        # Misma respuesta que una planta que no existe.
        assert respuesta.json() == inexistente.json(), nombre
    # La planta sigue intacta para su dueña.
    mia = cliente.get(ruta, headers=dueno.cabeceras).json()
    assert mia["estatus"] == "activa"


def test_las_alertas_se_listan_y_solo_las_atiende_su_dueno(cliente, admin):
    dueno = Persona(admin, cliente, "Dueña")
    intrusa = Persona(admin, cliente, "Intrusa")
    especie_id = admin.crear_especie()
    planta = cliente.post(
        "/plantas",
        json={
            "especie_id": especie_id,
            "apodo": "Mía",
            "tipo_espacio": "casa",
        },
        headers=dueno.cabeceras,
    ).json()
    alerta_id = admin.consultar(
        "INSERT INTO alerta (region_id, planta_id, tipo, mensaje) "
        "VALUES (%s, %s, 'humedad_baja', 'Está seca') RETURNING alerta_id",
        (admin.region, planta["planta_id"]),
    )[0][0]
    ruta = f"/alertas/{alerta_id}/atender"

    pendientes = cliente.get(
        "/alertas?estado=pendiente", headers=dueno.cabeceras
    )
    ajena = cliente.post(ruta, headers=intrusa.cabeceras)
    propia = cliente.post(ruta, headers=dueno.cabeceras)
    otra_vez = cliente.post(ruta, headers=dueno.cabeceras)
    despues = cliente.get("/alertas?estado=pendiente", headers=dueno.cabeceras)

    assert [a["mensaje"] for a in pendientes.json()] == ["Está seca"]
    assert cliente.get("/alertas", headers=intrusa.cabeceras).json() == []
    assert ajena.status_code == 404
    assert propia.status_code == 204
    assert otra_vez.status_code == 404
    assert despues.json() == []


def test_si_el_nodo_del_usuario_no_responde_se_libera_la_reserva(
    entorno, admin, region
):
    """Compensación de verdad: la reserva se confirmó en el directorio y el
    alta falla porque el nodo de la otra región está caído."""
    otro_estado = admin.consultar(
        "SELECT estado_id, region_id FROM estado WHERE region_id <> %s "
        "LIMIT 1",
        (region,),
    )[0]
    nombre = {1: "NORTE", 2: "CENTRO", 3: "SUR"}[otro_estado[1]]
    caido = {
        **entorno,
        f"API_NODO_{nombre}_HOST": "127.0.0.1",
        f"API_NODO_{nombre}_PUERTO": "1",  # nadie escucha: conexión rechazada
    }
    cliente = TestClient(
        crear_app(servicios_desde_entorno(caido)),
        raise_server_exceptions=False,
    )
    correo = f"b10-{uuid4().hex}@example.com"
    hmac = CalculadoraDeHmac(LLAVE_HMAC).calcular(correo)
    admin.hmacs.append(hmac)

    respuesta = cliente.post(
        "/registro",
        json={
            "nombre": "Ana",
            "apellidos": "Prueba",
            "correo": correo,
            "password": CLAVE,
            "estado_id": otro_estado[0],
        },
    )

    assert respuesta.status_code == 503
    assert admin.contar("directorio_correo", "correo_hmac", hmac) == 0
    # Y el correo queda libre para registrarse cuando el nodo vuelva.
    assert admin.contar("usuario", "correo", correo) == 0
