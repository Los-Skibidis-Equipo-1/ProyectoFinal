"""Pruebas de la firma de archivos con Ed25519 (plantas.seguridad.firmas).

La prueba principal de B18: un archivo alterado después de firmarse **no**
pasa la verificación.
"""

import os
import stat
import sys

import pytest

from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    ConfiguracionInvalida,
    FirmaInvalida,
)
from plantas.seguridad import firmas

CLAVE = "una-clave-larga-para-la-llave"


@pytest.fixture
def par(tmp_path):
    privada, publica = tmp_path / "firma.pem", tmp_path / "firma.pub.pem"
    firmas.generar_par(privada, publica, {})
    return privada, publica


@pytest.fixture
def archivo(tmp_path):
    ruta = tmp_path / "respaldo.tar"
    ruta.write_bytes(b"contenido original del respaldo")
    return ruta


def _firmar(archivo, par):
    privada, publica = par
    firma = firmas.firmar_archivo(archivo, firmas.cargar_privada(privada, {}))
    return firma, firmas.cargar_publica(publica)


def test_un_archivo_firmado_se_verifica(archivo, par):
    firma, publica = _firmar(archivo, par)

    assert firma.name == "respaldo.tar.firma"
    firmas.verificar_archivo(archivo, firma, publica)


def test_un_archivo_alterado_no_se_verifica(archivo, par):
    firma, publica = _firmar(archivo, par)
    archivo.write_bytes(b"contenido original del respaldo!")

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(archivo, firma, publica)


def test_un_solo_byte_cambiado_no_se_verifica(archivo, par):
    firma, publica = _firmar(archivo, par)
    datos = bytearray(archivo.read_bytes())
    datos[0] ^= 0x01
    archivo.write_bytes(bytes(datos))

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(archivo, firma, publica)


def test_una_firma_alterada_no_se_verifica(archivo, par):
    firma, publica = _firmar(archivo, par)
    texto = firma.read_text()
    firma.write_text(("B" if texto[0] != "B" else "C") + texto[1:])

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(archivo, firma, publica)


@pytest.mark.parametrize(
    "contenido",
    [
        b"",
        b"no es base64 !!",
        b"AAAA",
        pytest.param(b"A" * 1000, id="larga-1000"),
    ],
)
def test_una_firma_mal_formada_se_rechaza(archivo, par, contenido):
    _, publica = _firmar(archivo, par)
    mala = archivo.with_name("mala.firma")
    mala.write_bytes(contenido)

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(archivo, mala, firmas.cargar_publica(par[1]))
    assert publica is not None


def test_la_llave_publica_de_otra_persona_no_verifica(archivo, par, tmp_path):
    firma, _ = _firmar(archivo, par)
    otra_privada = tmp_path / "otra.pem"
    otra_publica = tmp_path / "otra.pub.pem"
    firmas.generar_par(otra_privada, otra_publica, {})

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(
            archivo, firma, firmas.cargar_publica(otra_publica)
        )


def test_la_firma_de_un_archivo_no_sirve_para_otro(archivo, par, tmp_path):
    firma, publica = _firmar(archivo, par)
    otro = tmp_path / "otro.tar"
    otro.write_bytes(b"otro contenido")

    with pytest.raises(FirmaInvalida):
        firmas.verificar_archivo(otro, firma, publica)


def test_firmar_dos_veces_da_la_misma_firma(archivo, par):
    """Ed25519 es determinista: misma llave y archivo, misma firma."""
    primera, _ = _firmar(archivo, par)
    texto = primera.read_text()
    segunda, _ = _firmar(archivo, par)

    assert segunda.read_text() == texto


def test_el_mensaje_del_error_no_revela_nada(archivo, par):
    firma, publica = _firmar(archivo, par)
    archivo.write_bytes(b"cambiado")

    with pytest.raises(FirmaInvalida) as error:
        firmas.verificar_archivo(archivo, firma, publica)

    assert str(error.value) == "La firma no corresponde al archivo"


def test_generar_par_no_sobrescribe(par):
    privada, publica = par

    with pytest.raises(ArchivoNoDisponible) as error:
        firmas.generar_par(privada, publica, {})

    assert "no se sobrescribe" in str(error.value)


@pytest.mark.skipif(sys.platform == "win32", reason="permisos POSIX")
def test_la_llave_privada_queda_solo_para_su_dueno(par):
    modo = stat.S_IMODE(os.stat(par[0]).st_mode)

    assert modo == 0o600


def test_la_llave_privada_con_clave_se_cifra_y_pide_la_clave(
    archivo, tmp_path
):
    privada, publica = tmp_path / "c.pem", tmp_path / "c.pub.pem"
    firmas.generar_par(privada, publica, {"FIRMA_LLAVE_CLAVE": CLAVE})

    assert b"ENCRYPTED" in privada.read_bytes()
    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_privada(privada, {})
    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_privada(privada, {"FIRMA_LLAVE_CLAVE": "x" * 12})
    llave = firmas.cargar_privada(privada, {"FIRMA_LLAVE_CLAVE": CLAVE})
    firma = firmas.firmar_archivo(archivo, llave)
    firmas.verificar_archivo(archivo, firma, firmas.cargar_publica(publica))


def test_la_clave_de_la_llave_no_puede_ser_corta(tmp_path):
    with pytest.raises(ConfiguracionInvalida) as error:
        firmas.generar_par(
            tmp_path / "a.pem", tmp_path / "b.pem", {"FIRMA_LLAVE_CLAVE": "x"}
        )

    assert "FIRMA_LLAVE_CLAVE" in str(error.value)


def test_un_archivo_que_no_es_llave_se_rechaza(tmp_path):
    basura = tmp_path / "basura.pem"
    basura.write_text("esto no es una llave")

    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_privada(basura, {})
    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_publica(basura)


def test_una_llave_de_otro_tipo_se_rechaza(tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    llave = ec.generate_private_key(ec.SECP256R1())
    privada = tmp_path / "ec.pem"
    publica = tmp_path / "ec.pub.pem"
    privada.write_bytes(
        llave.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    publica.write_bytes(
        llave.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_privada(privada, {})
    with pytest.raises(ConfiguracionInvalida):
        firmas.cargar_publica(publica)


def test_un_archivo_que_no_existe_da_archivo_no_disponible(par, tmp_path):
    llave = firmas.cargar_privada(par[0], {})

    with pytest.raises(ArchivoNoDisponible) as error:
        firmas.firmar_archivo(tmp_path / "no_existe.tar", llave)

    assert str(tmp_path) not in str(error.value)


def test_un_archivo_demasiado_grande_se_rechaza(archivo, par, monkeypatch):
    monkeypatch.setattr(firmas, "ARCHIVO_BYTES_MAXIMO", 5)

    with pytest.raises(ArchivoDemasiadoGrande):
        firmas.firmar_archivo(archivo, firmas.cargar_privada(par[0], {}))


def test_la_firma_no_se_puede_escribir(archivo, par, tmp_path):
    llave = firmas.cargar_privada(par[0], {})

    with pytest.raises(ArchivoNoDisponible):
        firmas.firmar_archivo(archivo, llave, tmp_path / "no_hay" / "x.firma")


def test_un_archivo_grande_se_lee_por_pedazos(archivo, par, monkeypatch):
    monkeypatch.setattr(firmas, "_PEDAZO", 4)
    firma, publica = _firmar(archivo, par)

    firmas.verificar_archivo(archivo, firma, publica)


class TestLineaDeComandos:
    def test_flujo_completo_y_deteccion_de_cambios(
        self, archivo, tmp_path, capsys
    ):
        privada, publica = tmp_path / "k.pem", tmp_path / "k.pub.pem"
        base = ["--privada", str(privada)]

        assert (
            firmas.main(["generar-par", *base, "--publica", str(publica)], {})
            == 0
        )
        assert firmas.main(["firmar", str(archivo), *base], {}) == 0
        assert (
            firmas.main(
                ["verificar", str(archivo), "--publica", str(publica)], {}
            )
            == 0
        )
        assert "no cambió" in capsys.readouterr().out

        archivo.write_bytes(b"alterado")

        assert (
            firmas.main(
                ["verificar", str(archivo), "--publica", str(publica)], {}
            )
            == 1
        )
        assert "no corresponde" in capsys.readouterr().err

    def test_verificar_sin_firma_termina_con_error(self, archivo, par):
        assert (
            firmas.main(
                ["verificar", str(archivo), "--publica", str(par[1])], {}
            )
            == 1
        )

    def test_verificar_con_una_firma_en_otra_ruta(self, archivo, par):
        firma, _ = _firmar(archivo, par)
        movida = firma.with_name("otra.sig")
        firma.rename(movida)

        assert (
            firmas.main(
                [
                    "verificar",
                    str(archivo),
                    "--publica",
                    str(par[1]),
                    "--firma",
                    str(movida),
                ],
                {},
            )
            == 0
        )
