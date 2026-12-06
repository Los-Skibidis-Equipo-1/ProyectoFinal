"""Pruebas del cifrado AES-256-GCM (plantas.seguridad.cifrado).

Lo que importa: lo cifrado se recupera con la llave y el contexto correctos y
**cualquier alteración** se rechaza con el mismo ``DescifradoFallido``.
"""

import base64

import pytest

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    DescifradoFallido,
    ErrorDeCriptografia,
    ErrorPlantas,
)
from plantas.seguridad import cifrado
from plantas.seguridad.cifrado import Cifrador, generar_llave

CTX = "usuario.nombre"


@pytest.fixture
def cifrador():
    return Cifrador(generar_llave())


def _cambiar_un_byte(token: str) -> str:
    prefijo, cuerpo = token.split(".", 1)
    crudo = bytearray(cifrado._de_base64(cuerpo))
    crudo[-1] ^= 0x01
    return f"{prefijo}.{cifrado._a_base64(bytes(crudo))}"


def test_la_llave_generada_mide_32_bytes_y_es_distinta_cada_vez():
    a, b = generar_llave(), generar_llave()

    assert a != b
    assert len(cifrado._de_base64(a)) == 32


def test_lo_cifrado_se_descifra(cifrador):
    token = cifrador.cifrar("Andrea Pérez", CTX)

    assert token.startswith("c1.")
    assert "Andrea" not in token
    assert cifrador.descifrar(token, CTX) == "Andrea Pérez"


def test_cifrar_dos_veces_lo_mismo_da_tokens_distintos(cifrador):
    assert cifrador.cifrar("hola", CTX) != cifrador.cifrar("hola", CTX)


def test_un_texto_vacio_tambien_se_cifra(cifrador):
    assert cifrador.descifrar(cifrador.cifrar("", CTX), CTX) == ""


def test_un_byte_alterado_se_rechaza(cifrador):
    token = cifrador.cifrar("dato", CTX)

    with pytest.raises(DescifradoFallido):
        cifrador.descifrar(_cambiar_un_byte(token), CTX)


def test_otra_llave_no_descifra(cifrador):
    token = cifrador.cifrar("dato", CTX)

    with pytest.raises(DescifradoFallido):
        Cifrador(generar_llave()).descifrar(token, CTX)


def test_otro_contexto_no_descifra(cifrador):
    token = cifrador.cifrar("dato", "usuario.nombre")

    with pytest.raises(DescifradoFallido):
        cifrador.descifrar(token, "usuario.telefono")


@pytest.mark.parametrize(
    "token",
    [
        None,
        123,
        "",
        "c1.",
        "c2.AAAA",
        "sin-prefijo",
        "c1.no es base64 !!",
        "c1." + "A" * 10,
        # id corto: en Windows pytest guarda el id en una variable de
        # entorno y esa no puede pasar de 32 767 caracteres.
        pytest.param("c1." + "A" * 50000, id="enorme-50000"),
    ],
)
def test_un_token_mal_formado_se_rechaza_igual(cifrador, token):
    with pytest.raises(DescifradoFallido):
        cifrador.descifrar(token, CTX)


def test_el_mensaje_del_error_no_revela_nada(cifrador):
    with pytest.raises(ErrorDeCriptografia) as error:
        cifrador.descifrar("c1.AAAA", CTX)

    assert "AAAA" not in str(error.value)
    assert isinstance(error.value, ErrorPlantas)


def test_texto_que_no_es_str_o_muy_largo_o_contexto_vacio(cifrador):
    with pytest.raises(TypeError):
        cifrador.cifrar(b"bytes", CTX)
    with pytest.raises(ValueError):
        cifrador.cifrar("x" * 5000, CTX)
    with pytest.raises(ValueError):
        cifrador.cifrar("x", "")


@pytest.mark.parametrize(
    "llave",
    [
        "",
        None,
        "corta",
        "!!!no-base64!!!",
        cifrado._a_base64(b"x" * 16),
        cifrado._a_base64(b"x" * 33),
    ],
)
def test_una_llave_que_no_es_de_32_bytes_no_se_acepta(llave):
    with pytest.raises(ConfiguracionInvalida):
        Cifrador(llave)


def test_desde_entorno_usa_cifrado_llave():
    llave = generar_llave()

    servicio = Cifrador.desde_entorno({"CIFRADO_LLAVE": llave})

    assert servicio.descifrar(Cifrador(llave).cifrar("a", CTX), CTX) == "a"


def test_desde_entorno_sin_llave_falla():
    with pytest.raises(ConfiguracionInvalida) as error:
        Cifrador.desde_entorno({})

    assert "CIFRADO_LLAVE" in str(error.value)


@pytest.mark.parametrize(
    "otra", ["JWT_SECRET", "CORREO_HMAC_KEY", "DISPOSITIVO_HMAC_KEY"]
)
def test_la_llave_no_puede_repetirse_en_otro_proposito(otra):
    llave = generar_llave()

    with pytest.raises(ConfiguracionInvalida) as error:
        Cifrador.desde_entorno({"CIFRADO_LLAVE": llave, otra: llave})

    assert otra in str(error.value)
    assert llave not in str(error.value)


def test_el_repr_no_muestra_la_llave(cifrador):
    assert repr(cifrador) == "Cifrador()"


def test_la_llave_con_relleno_o_sin_el_se_acepta():
    crudo = b"k" * 32
    con_relleno = base64.urlsafe_b64encode(crudo).decode()

    assert (
        Cifrador(con_relleno).descifrar(
            Cifrador(con_relleno).cifrar("x", CTX), CTX
        )
        == "x"
    )


class TestLineaDeComandos:
    def test_generar_llave_imprime_una_llave_valida(self, capsys):
        assert cifrado.main(["generar-llave"]) == 0

        Cifrador(capsys.readouterr().out.strip())

    def test_cifrar_y_descifrar_de_ida_y_vuelta(self, capsys):
        entorno = {"CIFRADO_LLAVE": generar_llave()}

        assert (
            cifrado.main(
                ["cifrar", "--contexto", CTX], entorno, entrada="hola\n"
            )
            == 0
        )
        token = capsys.readouterr().out.strip()
        assert (
            cifrado.main(
                ["descifrar", "--contexto", CTX], entorno, entrada=token
            )
            == 0
        )
        assert capsys.readouterr().out.strip() == "hola"

    def test_sin_llave_termina_con_error_y_mensaje(self, capsys):
        assert (
            cifrado.main(["cifrar", "--contexto", CTX], {}, entrada="x") == 1
        )

        assert "CIFRADO_LLAVE" in capsys.readouterr().err

    def test_token_alterado_termina_con_error(self, capsys):
        entorno = {"CIFRADO_LLAVE": generar_llave()}

        assert (
            cifrado.main(
                ["descifrar", "--contexto", CTX], entorno, entrada="c1.AAAA"
            )
            == 1
        )
        assert "No se pudo descifrar" in capsys.readouterr().err

    def test_texto_demasiado_largo_termina_con_error(self, capsys):
        entorno = {"CIFRADO_LLAVE": generar_llave()}

        assert (
            cifrado.main(
                ["cifrar", "--contexto", CTX], entorno, entrada="x" * 5000
            )
            == 1
        )
