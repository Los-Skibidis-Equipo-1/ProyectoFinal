"""Pruebas del cifrado de ``cuidado.notas`` (B18) en el servicio de plantas.

Se comprueba lo que llega al repositorio (la base solo debe ver el token), lo
que regresa al cliente (texto normal), las notas anteriores al cifrado, una
nota alterada y el límite de 344 bytes que cabe en ``varchar(500)``.
"""

import logging
from uuid import UUID

import pytest

from plantas.dominio.cuidado import Cuidado
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ValorFueraDeRango,
)
from plantas.seguridad.cifrado import Cifrador, generar_llave
from plantas.servicios.jardin import (
    CONTEXTO_NOTAS,
    NOTA_ILEGIBLE,
    NOTAS_BYTES_MAXIMO,
    ServicioDePlantas,
)
from tests.fabricas import PLANTA_ID, USUARIO_ID, hacer_planta
from tests.servicios.falsos import NodosFalsos
from tests.servicios.test_jardin import REGION, Repositorio

SECRETA = "Le puse abono porque estaba triste, llamar a Ana al 449 123 4567"
PLANTA_OTRA = UUID("44444444-4444-4444-4444-444444444444")


@pytest.fixture
def cifrador():
    return Cifrador(generar_llave())


@pytest.fixture
def nodos():
    return NodosFalsos()


@pytest.fixture
def servicio(nodos, cifrador):
    return ServicioDePlantas(nodos, cifrador)


def _token(cifrador, texto, planta_id=PLANTA_ID):
    return cifrador.cifrar(texto, f"{CONTEXTO_NOTAS}|{planta_id}")


def _cuidado_guardado(repo):
    return repo.llamada("registrar_cuidado")[1][0]


def _cuidado_de_la_base(notas, planta_id=PLANTA_ID):
    return Cuidado(
        region_id=REGION, planta_id=planta_id, tipo="poda", notas=notas
    )


# --- al guardar --------------------------------------------------------------


def test_la_base_recibe_el_token_y_el_cliente_recibe_el_texto(
    monkeypatch, servicio, cifrador
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())

    _, regresado = servicio.registrar_cuidado(
        REGION, USUARIO_ID, PLANTA_ID, tipo="poda", notas=SECRETA
    )

    guardado = _cuidado_guardado(repo)
    assert guardado.notas.startswith("c1.")
    assert "abono" not in guardado.notas
    assert "449" not in guardado.notas
    assert (
        cifrador.descifrar(guardado.notas, f"{CONTEXTO_NOTAS}|{PLANTA_ID}")
        == SECRETA
    )
    assert regresado.notas == SECRETA


def test_lo_guardado_es_el_mismo_cuidado_salvo_la_nota(monkeypatch, servicio):
    repo = Repositorio(monkeypatch, planta=hacer_planta())

    _, regresado = servicio.registrar_cuidado(
        REGION, USUARIO_ID, PLANTA_ID, tipo="riego", cantidad_ml=250, notas="x"
    )

    guardado = _cuidado_guardado(repo)
    assert guardado.cuidado_id == regresado.cuidado_id
    assert guardado.fecha_hora == regresado.fecha_hora
    assert guardado.tipo == "riego"
    assert guardado.cantidad_ml == 250
    assert guardado.planta_id == PLANTA_ID
    assert guardado.region_id == REGION


def test_la_misma_nota_dos_veces_da_dos_tokens_distintos(
    monkeypatch, servicio
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())

    for _ in range(2):
        servicio.registrar_cuidado(
            REGION, USUARIO_ID, PLANTA_ID, tipo="poda", notas="igual"
        )

    primero, segundo = (c[1][0].notas for c in repo.llamadas[1::2])
    assert primero != segundo


def test_sin_nota_no_se_cifra_nada(monkeypatch, nodos):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    sin_llave = ServicioDePlantas(nodos)

    sin_llave.registrar_cuidado(
        REGION, USUARIO_ID, PLANTA_ID, tipo="riego", notas="   "
    )

    assert _cuidado_guardado(repo).notas is None


# --- al leer -----------------------------------------------------------------


def test_listar_cuidados_descifra_las_notas(monkeypatch, servicio, cifrador):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    repo.resultados["listar_cuidados"] = [
        _cuidado_de_la_base(_token(cifrador, SECRETA)),
        _cuidado_de_la_base(None),
    ]

    cuidados = servicio.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)

    assert [c.notas for c in cuidados] == [SECRETA, None]


def test_una_nota_de_antes_del_cifrado_se_deja_como_esta(
    monkeypatch, servicio
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    repo.resultados["listar_cuidados"] = [_cuidado_de_la_base("nota vieja")]

    (cuidado,) = servicio.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)

    assert cuidado.notas == "nota vieja"


def test_una_nota_alterada_se_muestra_como_no_disponible_y_se_avisa(
    monkeypatch, servicio, cifrador, caplog
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    token = _token(cifrador, SECRETA)
    alterado = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    repo.resultados["listar_cuidados"] = [
        _cuidado_de_la_base(alterado),
        _cuidado_de_la_base(_token(cifrador, "esta sí")),
    ]

    with caplog.at_level(logging.WARNING):
        cuidados = servicio.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)

    assert [c.notas for c in cuidados] == [NOTA_ILEGIBLE, "esta sí"]
    assert "nota ilegible" in caplog.text
    assert SECRETA not in caplog.text
    assert alterado not in caplog.text


def test_una_nota_copiada_a_otra_planta_no_se_puede_leer(
    monkeypatch, servicio, cifrador
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    de_otra = _token(cifrador, SECRETA, planta_id=PLANTA_OTRA)
    repo.resultados["listar_cuidados"] = [_cuidado_de_la_base(de_otra)]

    (cuidado,) = servicio.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)

    assert cuidado.notas == NOTA_ILEGIBLE


def test_con_otra_llave_la_nota_no_se_puede_leer(monkeypatch, nodos, cifrador):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    repo.resultados["listar_cuidados"] = [
        _cuidado_de_la_base(_token(cifrador, SECRETA))
    ]
    otra = ServicioDePlantas(nodos, Cifrador(generar_llave()))

    (cuidado,) = otra.listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)

    assert cuidado.notas == NOTA_ILEGIBLE


# --- el límite de 344 bytes --------------------------------------------------


def test_el_limite_hace_que_el_token_siempre_quepa_en_500(cifrador):
    for letra in ("a", "ñ", "€", "😀"):
        cuantas = NOTAS_BYTES_MAXIMO // len(letra.encode("utf-8"))
        texto = letra * cuantas
        token = _token(cifrador, texto)
        assert len(token) <= 500
        _cuidado_de_la_base(token)  # el dominio también lo acepta

    assert len(_token(cifrador, "a" * NOTAS_BYTES_MAXIMO)) == 499
    assert len(_token(cifrador, "a" * (NOTAS_BYTES_MAXIMO + 1))) > 500


def test_una_nota_de_344_bytes_se_guarda(monkeypatch, servicio):
    repo = Repositorio(monkeypatch, planta=hacer_planta())

    servicio.registrar_cuidado(
        REGION, USUARIO_ID, PLANTA_ID, tipo="poda", notas="ñ" * 172
    )

    assert len(_cuidado_guardado(repo).notas) <= 500


@pytest.mark.parametrize(
    "notas",
    [
        pytest.param("a" * 345, id="345-letras-a"),
        pytest.param("ñ" * 173, id="173-letras-ene"),
        pytest.param("😀" * 87, id="87-emojis"),
    ],
)
def test_una_nota_de_mas_de_344_bytes_se_rechaza_sin_abrir_conexion(
    monkeypatch, nodos, servicio, notas
):
    Repositorio(monkeypatch, planta=hacer_planta())

    with pytest.raises(ValorFueraDeRango) as error:
        servicio.registrar_cuidado(
            REGION, USUARIO_ID, PLANTA_ID, tipo="poda", notas=notas
        )

    assert error.value.campo == "notas"
    assert "344" in str(error.value)
    assert nodos.abiertas == []


# --- sin llave ---------------------------------------------------------------


def test_sin_llave_no_se_guarda_una_nota_ni_en_texto(monkeypatch, nodos):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    sin_llave = ServicioDePlantas(nodos)

    with pytest.raises(ConfiguracionInvalida) as error:
        sin_llave.registrar_cuidado(
            REGION, USUARIO_ID, PLANTA_ID, tipo="poda", notas=SECRETA
        )

    assert "CIFRADO_LLAVE" in str(error.value)
    assert nodos.abiertas == []
    assert "registrar_cuidado" not in repo.nombres()


def test_sin_llave_no_se_puede_leer_una_nota_cifrada(
    monkeypatch, nodos, cifrador
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    repo.resultados["listar_cuidados"] = [
        _cuidado_de_la_base(_token(cifrador, SECRETA))
    ]

    with pytest.raises(ConfiguracionInvalida):
        ServicioDePlantas(nodos).listar_cuidados(REGION, USUARIO_ID, PLANTA_ID)


def test_sin_llave_las_notas_viejas_en_texto_se_siguen_leyendo(
    monkeypatch, nodos
):
    repo = Repositorio(monkeypatch, planta=hacer_planta())
    repo.resultados["listar_cuidados"] = [_cuidado_de_la_base("vieja")]

    (cuidado,) = ServicioDePlantas(nodos).listar_cuidados(
        REGION, USUARIO_ID, PLANTA_ID
    )

    assert cuidado.notas == "vieja"
