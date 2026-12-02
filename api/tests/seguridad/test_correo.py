"""Pruebas del HMAC del correo (plantas.seguridad.correo)."""

import hashlib
import hmac as stdlib_hmac

import pytest

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ErrorDeValidacion,
)
from plantas.seguridad import correo
from plantas.seguridad.correo import CalculadoraDeHmac

LLAVE = "llave-de-prueba-de-al-menos-32-caracteres!"
OTRA = "otra-llave-de-prueba-de-32-caracteres-xx"


def test_el_hmac_coincide_con_el_de_la_biblioteca_estandar():
    esperado = stdlib_hmac.new(
        LLAVE.encode(), b"ana@example.com", hashlib.sha256
    ).hexdigest()
    assert CalculadoraDeHmac(LLAVE).calcular("ana@example.com") == esperado


def test_el_vector_de_la_rfc_4231_da_el_resultado_publicado():
    """Caso 2 de la RFC 4231 (llave «Jefe»), con la misma construcción."""
    resultado = stdlib_hmac.new(
        b"Jefe", b"what do ya want for nothing?", hashlib.sha256
    ).hexdigest()
    assert resultado == (
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    )


def test_el_hmac_son_64_caracteres_hexadecimales_en_minusculas():
    resultado = CalculadoraDeHmac(LLAVE).calcular("ana@example.com")
    assert len(resultado) == correo.LARGO_DEL_HMAC == 64
    assert resultado == resultado.lower()
    int(resultado, 16)


@pytest.mark.parametrize(
    "escrito",
    [
        "ANA@EXAMPLE.COM",
        "  ana@example.com",
        "ana@example.com\t ",
        " Ana@Example.Com ",
    ],
)
def test_mayusculas_y_espacios_dan_el_mismo_hmac(escrito):
    calculadora = CalculadoraDeHmac(LLAVE)
    assert calculadora.calcular(escrito) == calculadora.calcular(
        "ana@example.com"
    )


def test_correos_distintos_dan_hmac_distintos():
    calculadora = CalculadoraDeHmac(LLAVE)
    assert calculadora.calcular("ana@example.com") != calculadora.calcular(
        "ana2@example.com"
    )


def test_otra_llave_da_otro_hmac():
    assert CalculadoraDeHmac(LLAVE).calcular(
        "ana@example.com"
    ) != CalculadoraDeHmac(OTRA).calcular("ana@example.com")


@pytest.mark.parametrize("malo", ["", "   ", "sin-arroba", "a@b", None, 5])
def test_un_correo_invalido_se_rechaza(malo):
    with pytest.raises(ErrorDeValidacion):
        CalculadoraDeHmac(LLAVE).calcular(malo)


@pytest.mark.parametrize("llave", [None, "", "   ", "corta", "x" * 31])
def test_una_llave_ausente_o_corta_se_rechaza(llave):
    with pytest.raises(ConfiguracionInvalida, match="CORREO_HMAC_KEY"):
        CalculadoraDeHmac(llave)


def test_la_llave_de_ejemplo_se_rechaza():
    with pytest.raises(ConfiguracionInvalida, match="ejemplo"):
        CalculadoraDeHmac("cambiar_por_un_valor_largo_y_aleatorio")


def test_la_llave_de_32_caracteres_se_acepta():
    assert CalculadoraDeHmac("k" * 32).calcular("a@b.co")


def test_desde_el_entorno_lee_la_variable():
    desde_entorno = CalculadoraDeHmac.desde_entorno({"CORREO_HMAC_KEY": LLAVE})
    assert desde_entorno.calcular("a@b.co") == CalculadoraDeHmac(
        LLAVE
    ).calcular("a@b.co")


def test_sin_la_variable_dice_cual_falta():
    with pytest.raises(ConfiguracionInvalida, match="CORREO_HMAC_KEY"):
        CalculadoraDeHmac.desde_entorno({})


def test_el_error_no_muestra_el_valor_de_la_llave():
    with pytest.raises(ConfiguracionInvalida) as error:
        CalculadoraDeHmac("corta-pero-secreta")
    assert "corta-pero-secreta" not in str(error.value)


def test_la_llave_no_aparece_en_el_repr():
    assert LLAVE not in repr(CalculadoraDeHmac(LLAVE))
