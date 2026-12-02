"""Pruebas de la administración (plantas.servicios.administracion)."""

from uuid import UUID

import pytest

from plantas.dominio.excepciones import (
    AccesoDenegado,
    CredencialesInvalidas,
    ErrorDeValidacion,
)
from plantas.servicios import administracion as modulo
from plantas.servicios.administracion import ServicioDeAdministracion
from tests.fabricas import USUARIO_ID, hacer_usuario
from tests.servicios.falsos import NodosFalsos

ADMIN = UUID(int=500)
OTRO = UUID(int=501)


class Repositorio:
    def __init__(self, monkeypatch, usuario=None):
        self.usuario = usuario
        self.llamadas = []
        for nombre in (
            "obtener_usuario",
            "listar_usuarios",
            "cambiar_activo_usuario",
        ):
            monkeypatch.setattr(modulo, nombre, self._hacer(nombre))

    def _hacer(self, nombre):
        def funcion(cursor, *args):
            self.llamadas.append((nombre, args))
            return self.usuario if nombre == "obtener_usuario" else ["u"]

        return funcion


@pytest.fixture
def nodos():
    return NodosFalsos()


@pytest.fixture
def servicio(nodos):
    return ServicioDeAdministracion(nodos)


def test_un_admin_activo_pasa_y_se_lee_en_su_region(
    monkeypatch, nodos, servicio
):
    admin = hacer_usuario(rol="admin", usuario_id=ADMIN)
    repo = Repositorio(monkeypatch, admin)

    assert servicio.exigir_admin(3, ADMIN) is admin

    assert repo.llamadas == [("obtener_usuario", (3, ADMIN))]
    assert nodos.abiertas == [(3, {"usuario_id": ADMIN, "solo_lectura": True})]


def test_un_usuario_comun_aunque_el_token_diga_admin_es_403(
    monkeypatch, servicio
):
    Repositorio(monkeypatch, hacer_usuario(rol="usuario"))
    with pytest.raises(AccesoDenegado):
        servicio.exigir_admin(2, USUARIO_ID)


@pytest.mark.parametrize(
    "usuario",
    [None, hacer_usuario(rol="admin", activo=False)],
    ids=["borrada", "desactivada"],
)
def test_una_cuenta_borrada_o_desactivada_es_401_aunque_fuera_admin(
    monkeypatch, servicio, usuario
):
    Repositorio(monkeypatch, usuario)
    with pytest.raises(CredencialesInvalidas):
        servicio.exigir_admin(2, USUARIO_ID)


def test_listar_usuarios_va_al_nodo_de_la_region_pedida(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch)

    assert servicio.listar_usuarios(ADMIN, 1) == ["u"]

    assert repo.llamadas == [("listar_usuarios", (1,))]
    assert nodos.abiertas == [(1, {"usuario_id": ADMIN, "solo_lectura": True})]


@pytest.mark.parametrize("region", [0, 4, -1, True, "norte"])
def test_una_region_invalida_no_abre_ninguna_conexion(
    monkeypatch, nodos, servicio, region
):
    Repositorio(monkeypatch)
    with pytest.raises(ErrorDeValidacion):
        servicio.listar_usuarios(ADMIN, region)
    with pytest.raises(ErrorDeValidacion):
        servicio.cambiar_activo(ADMIN, region, OTRO, False)
    assert nodos.abiertas == []


def test_cambiar_activo_escribe_con_el_admin_como_usuario_de_la_auditoria(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch)

    servicio.cambiar_activo(ADMIN, 3, OTRO, False)

    assert repo.llamadas == [("cambiar_activo_usuario", (3, OTRO, False))]
    assert nodos.abiertas == [(3, {"usuario_id": ADMIN})]


def test_se_puede_reactivar_la_propia_cuenta_pero_no_desactivarla(
    monkeypatch, nodos, servicio
):
    repo = Repositorio(monkeypatch)

    with pytest.raises(ErrorDeValidacion) as error:
        servicio.cambiar_activo(ADMIN, 2, ADMIN, False)

    assert error.value.campo == "activo"
    assert repo.llamadas == [] and nodos.abiertas == []
    servicio.cambiar_activo(ADMIN, 2, ADMIN, True)
    assert len(repo.llamadas) == 1
