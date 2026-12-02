"""Rutas de administración (B11): solo el rol admin, releído de la base.

Criterio del issue #31: «Un usuario no entra a rutas de administración».
Servicios falsos: se comprueba quién pasa, a quién se le consulta la base y
que un usuario común no llega ni a tocar el servicio.
"""

from uuid import UUID

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.excepciones import (  # noqa: E402
    AccesoDenegado,
    CredencialesInvalidas,
    ErrorDeValidacion,
    UsuarioNoEncontrado,
)
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from tests.fabricas import hacer_usuario  # noqa: E402
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

ADMIN_ID = UUID(int=900)
OTRO_ID = UUID(int=901)
LISTAR = "/admin/regiones/2/usuarios"
CAMBIAR = f"/admin/regiones/2/usuarios/{OTRO_ID}"


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


@pytest.fixture
def administracion():
    return Falso({"listar_usuarios": [hacer_usuario(rol="admin")]})


@pytest.fixture
def cliente(administracion, tokens):
    servicios = Servicios(
        cuentas=Falso(),
        jardin=Falso(),
        administracion=administracion,
        tokens=tokens,
    )
    return TestClient(crear_app(servicios), raise_server_exceptions=False)


def cabeceras_de(tokens, rol, region=2):
    usuario = hacer_usuario(region_id=region, usuario_id=ADMIN_ID, rol=rol)
    return {"Authorization": f"Bearer {tokens.emitir(usuario)}"}


RUTAS = [
    ("GET", LISTAR, None),
    ("PATCH", CAMBIAR, {"activo": False}),
]


@pytest.mark.parametrize("metodo, ruta, cuerpo", RUTAS)
def test_sin_token_es_401(cliente, administracion, metodo, ruta, cuerpo):
    respuesta = cliente.request(metodo, ruta, json=cuerpo)

    assert respuesta.status_code == 401
    assert administracion.llamadas == []


@pytest.mark.parametrize("metodo, ruta, cuerpo", RUTAS)
def test_un_usuario_comun_es_403_y_ni_se_consulta_la_base(
    cliente, tokens, administracion, metodo, ruta, cuerpo
):
    respuesta = cliente.request(
        metodo, ruta, json=cuerpo, headers=cabeceras_de(tokens, "usuario")
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {
        "detalle": "No tienes permiso para hacer esto",
        "campo": None,
    }
    assert administracion.llamadas == []


def test_un_admin_lista_los_usuarios_de_la_region_pedida(
    cliente, tokens, administracion
):
    respuesta = cliente.get(
        "/admin/regiones/3/usuarios", headers=cabeceras_de(tokens, "admin")
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo[0]["rol"] == "admin" and cuerpo[0]["activo"] is True
    assert "password_hash" not in respuesta.text
    assert [c[0] for c in administracion.llamadas] == [
        "exigir_admin",
        "listar_usuarios",
    ]
    assert administracion.llamadas[0][1] == (2, ADMIN_ID)
    assert administracion.llamadas[1][1] == (ADMIN_ID, 3)


def test_el_rol_se_vuelve_a_leer_en_la_base_antes_de_cada_operacion(
    cliente, tokens, administracion
):
    """El token dice admin, pero la base ya no: 403."""
    administracion.respuestas["exigir_admin"] = AccesoDenegado()

    respuesta = cliente.get(LISTAR, headers=cabeceras_de(tokens, "admin"))

    assert respuesta.status_code == 403
    assert [c[0] for c in administracion.llamadas] == ["exigir_admin"]


def test_un_admin_desactivado_o_borrado_es_401(
    cliente, tokens, administracion
):
    administracion.respuestas["exigir_admin"] = CredencialesInvalidas()

    respuesta = cliente.patch(
        CAMBIAR, json={"activo": False}, headers=cabeceras_de(tokens, "admin")
    )

    assert respuesta.status_code == 401
    assert [c[0] for c in administracion.llamadas] == ["exigir_admin"]


def test_desactivar_una_cuenta(cliente, tokens, administracion):
    respuesta = cliente.patch(
        CAMBIAR, json={"activo": False}, headers=cabeceras_de(tokens, "admin")
    )

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert administracion.llamadas[-1] == (
        "cambiar_activo",
        (ADMIN_ID, 2, OTRO_ID, False),
        {},
    )


def test_no_se_puede_desactivar_la_propia_cuenta(
    cliente, tokens, administracion
):
    administracion.respuestas["cambiar_activo"] = ErrorDeValidacion(
        "No puedes desactivar tu propia cuenta", "activo"
    )

    respuesta = cliente.patch(
        f"/admin/regiones/2/usuarios/{ADMIN_ID}",
        json={"activo": False},
        headers=cabeceras_de(tokens, "admin"),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["campo"] == "activo"


def test_un_usuario_que_no_existe_es_404(cliente, tokens, administracion):
    administracion.respuestas["cambiar_activo"] = UsuarioNoEncontrado()

    respuesta = cliente.patch(
        CAMBIAR, json={"activo": True}, headers=cabeceras_de(tokens, "admin")
    )

    assert respuesta.status_code == 404


@pytest.mark.parametrize("region", ["0", "4", "-1", "norte", "1.5"])
def test_una_region_fuera_de_rango_es_422(
    cliente, tokens, administracion, region
):
    encabezados = cabeceras_de(tokens, "admin")

    listar = cliente.get(
        f"/admin/regiones/{region}/usuarios", headers=encabezados
    )
    cambiar = cliente.patch(
        f"/admin/regiones/{region}/usuarios/{OTRO_ID}",
        json={"activo": False},
        headers=encabezados,
    )

    assert listar.status_code == cambiar.status_code == 422
    assert "listar_usuarios" not in [c[0] for c in administracion.llamadas]
    assert "cambiar_activo" not in [c[0] for c in administracion.llamadas]


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"activo": "false"},
        {"activo": 0},
        {"activo": None},
        {"activo": {"$ne": True}},
        {"activo": False, "rol": "admin"},
        {"rol": "admin"},
        [],
    ],
)
def test_el_cuerpo_de_activar_es_estricto(
    cliente, tokens, administracion, cuerpo
):
    respuesta = cliente.patch(
        CAMBIAR, json=cuerpo, headers=cabeceras_de(tokens, "admin")
    )

    assert respuesta.status_code == 422
    assert "cambiar_activo" not in [c[0] for c in administracion.llamadas]


def test_no_hay_ruta_para_cambiar_roles(cliente, tokens):
    """Un admin nuevo se crea a mano en la base, no por HTTP."""
    encabezados = cabeceras_de(tokens, "admin")

    for metodo in ("PUT", "PATCH", "POST"):
        respuesta = cliente.request(
            metodo,
            f"/admin/regiones/2/usuarios/{OTRO_ID}/rol",
            json={"rol": "admin"},
            headers=encabezados,
        )
        assert respuesta.status_code == 404
