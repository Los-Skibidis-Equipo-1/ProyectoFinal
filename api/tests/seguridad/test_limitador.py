"""Pruebas del límite de intentos de inicio de sesión (B19).

El reloj es falso para no esperar de verdad: ``reloj.t`` se mueve a mano.
"""

import pytest

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    DemasiadosIntentos,
    ErrorDeAutenticacion,
)
from plantas.seguridad import limitador as modulo
from plantas.seguridad.limitador import LimitadorDeIntentos


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def limite(reloj):
    return LimitadorDeIntentos(maximo=3, ventana=60, reloj=reloj)


def _fallar(limite, clave, veces):
    for _ in range(veces):
        limite.comprobar(clave)
        limite.registrar_fallo(clave)


def test_hasta_el_maximo_se_puede_intentar(limite):
    _fallar(limite, "a", 3)


def test_pasado_el_maximo_se_bloquea(limite):
    _fallar(limite, "a", 3)

    with pytest.raises(DemasiadosIntentos):
        limite.comprobar("a")


def test_el_bloqueo_es_una_autenticacion_fallida(limite):
    _fallar(limite, "a", 3)

    with pytest.raises(ErrorDeAutenticacion):
        limite.comprobar("a")


def test_dice_cuantos_segundos_faltan(limite, reloj):
    _fallar(limite, "a", 3)
    reloj.t += 20

    with pytest.raises(DemasiadosIntentos) as error:
        limite.comprobar("a")

    assert 40 <= error.value.espera_segundos <= 41


def test_el_mensaje_no_dice_de_quien(limite):
    _fallar(limite, "ana@example.com", 3)

    with pytest.raises(DemasiadosIntentos) as error:
        limite.comprobar("ana@example.com")

    assert "ana" not in str(error.value)


def test_otra_clave_no_se_afecta(limite):
    _fallar(limite, "a", 3)

    limite.comprobar("b")


def test_al_pasar_la_ventana_se_puede_volver_a_intentar(limite, reloj):
    _fallar(limite, "a", 3)
    reloj.t += 60

    limite.comprobar("a")


def test_los_fallos_viejos_dejan_de_contar(limite, reloj):
    _fallar(limite, "a", 2)
    reloj.t += 61
    _fallar(limite, "a", 2)

    limite.comprobar("a")


def test_un_acierto_borra_los_fallos(limite):
    _fallar(limite, "a", 2)
    limite.registrar_acierto("a")
    _fallar(limite, "a", 3)

    with pytest.raises(DemasiadosIntentos):
        limite.comprobar("a")


def test_un_acierto_de_una_clave_sin_fallos_no_falla(limite):
    limite.registrar_acierto("nunca-fallo")


def test_la_memoria_esta_acotada(reloj, monkeypatch):
    monkeypatch.setattr(modulo, "MAXIMO_DE_CLAVES", 5)
    limite = LimitadorDeIntentos(maximo=3, ventana=60, reloj=reloj)

    for numero in range(50):
        limite.registrar_fallo(f"c{numero}")

    assert len(limite._fallos) <= 5


def test_al_llenarse_primero_se_descartan_las_claves_vencidas(
    reloj, monkeypatch
):
    monkeypatch.setattr(modulo, "MAXIMO_DE_CLAVES", 3)
    limite = LimitadorDeIntentos(maximo=3, ventana=60, reloj=reloj)
    limite.registrar_fallo("vieja1")
    limite.registrar_fallo("vieja2")
    reloj.t += 100
    limite.registrar_fallo("nueva1")
    limite.registrar_fallo("nueva2")

    assert set(limite._fallos) == {"nueva1", "nueva2"}


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        LimitadorDeIntentos(maximo=0)
    with pytest.raises(ValueError):
        LimitadorDeIntentos(ventana=0)


def test_el_repr_no_lista_claves(limite):
    limite.registrar_fallo("ana@example.com")

    assert "ana" not in repr(limite)


class TestDesdeEntorno:
    def test_valores_por_omision(self):
        limite = LimitadorDeIntentos.desde_entorno({})

        assert limite._maximo == 5
        assert limite._ventana == 300

    def test_lee_las_dos_variables(self):
        limite = LimitadorDeIntentos.desde_entorno(
            {"API_LOGIN_INTENTOS": "10", "API_LOGIN_VENTANA_SEGUNDOS": "600"}
        )

        assert (limite._maximo, limite._ventana) == (10, 600)

    @pytest.mark.parametrize("valor", ["2", "51", "0", "-5", "abc", "5.5"])
    def test_intentos_fuera_de_rango_o_no_numericos(self, valor):
        with pytest.raises(ConfiguracionInvalida) as error:
            LimitadorDeIntentos.desde_entorno({"API_LOGIN_INTENTOS": valor})

        assert "API_LOGIN_INTENTOS" in str(error.value)

    @pytest.mark.parametrize("valor", ["29", "86401", "x"])
    def test_ventana_fuera_de_rango(self, valor):
        with pytest.raises(ConfiguracionInvalida):
            LimitadorDeIntentos.desde_entorno(
                {"API_LOGIN_VENTANA_SEGUNDOS": valor}
            )

    def test_un_valor_vacio_usa_el_de_omision(self):
        assert (
            LimitadorDeIntentos.desde_entorno(
                {"API_LOGIN_INTENTOS": " "}
            )._maximo
            == 5
        )
