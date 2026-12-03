"""Pruebas de la credencial de dispositivo (plantas.seguridad.dispositivos).

Una credencial sirve para un sensor y una región, no se puede fabricar sin la
llave y todo fallo da el mismo ``TokenInvalido`` sin decir por qué.
"""

from uuid import UUID

import pytest

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ErrorDeValidacion,
    TokenInvalido,
)
from plantas.seguridad import dispositivos
from plantas.seguridad.dispositivos import (
    CredencialesDeDispositivo,
    IdentidadDeDispositivo,
)
from tests.fabricas import SENSOR_ID
from tests.servicios.falsos import LLAVE_HMAC, LLAVE_JWT

LLAVE = "d" * 40
OTRO_SENSOR = SENSOR_ID.__class__(int=77)


@pytest.fixture
def servicio():
    return CredencialesDeDispositivo(LLAVE)


def test_una_credencial_emitida_se_verifica(servicio):
    credencial = servicio.emitir(2, SENSOR_ID)

    assert servicio.verificar(credencial) == IdentidadDeDispositivo(
        2, SENSOR_ID
    )


def test_la_forma_es_prefijo_region_sensor_firma(servicio):
    prefijo, region, sensor, firma = servicio.emitir(3, SENSOR_ID).split(".")

    assert (prefijo, region, sensor) == ("pl1", "3", str(SENSOR_ID))
    assert len(firma) == 43


def test_es_determinista_y_distinta_por_sensor_y_por_region(servicio):
    assert servicio.emitir(2, SENSOR_ID) == servicio.emitir(2, str(SENSOR_ID))
    assert servicio.emitir(2, SENSOR_ID) != servicio.emitir(2, OTRO_SENSOR)
    assert servicio.emitir(2, SENSOR_ID) != servicio.emitir(1, SENSOR_ID)


def test_con_otra_llave_no_se_verifica():
    credencial = CredencialesDeDispositivo(LLAVE).emitir(2, SENSOR_ID)

    with pytest.raises(TokenInvalido):
        CredencialesDeDispositivo("e" * 40).verificar(credencial)


def test_no_se_puede_cambiar_la_region_ni_el_sensor_de_una_credencial(
    servicio,
):
    prefijo, region, sensor, firma = servicio.emitir(2, SENSOR_ID).split(".")

    otra_region = ".".join([prefijo, "1", sensor, firma])
    otro_sensor = ".".join([prefijo, region, str(OTRO_SENSOR), firma])

    for falsa in (otra_region, otro_sensor):
        with pytest.raises(TokenInvalido):
            servicio.verificar(falsa)


def test_una_firma_con_un_caracter_cambiado_no_vale(servicio):
    credencial = servicio.emitir(2, SENSOR_ID)
    cambiada = credencial[:-1] + ("A" if credencial[-1] != "A" else "B")

    with pytest.raises(TokenInvalido):
        servicio.verificar(cambiada)


@pytest.mark.parametrize(
    "mala",
    [
        None,
        "",
        5,
        b"pl1.2.x.y",
        {"a": 1},
        "pl1",
        "pl2.2." + str(SENSOR_ID) + "." + "A" * 43,
        "pl1.4." + str(SENSOR_ID) + "." + "A" * 43,
        "pl1.0." + str(SENSOR_ID) + "." + "A" * 43,
        "pl1.2.no-es-uuid." + "A" * 43,
        "pl1.2." + str(SENSOR_ID).upper() + "." + "A" * 43,
        "pl1.2." + str(SENSOR_ID) + ".corta",
        "pl1.2." + str(SENSOR_ID) + "." + "A" * 44,
        "pl1.2." + str(SENSOR_ID) + "." + "A" * 43 + "\n",
        " pl1.2." + str(SENSOR_ID) + "." + "A" * 43,
        "pl1.2." + str(SENSOR_ID) + "." + "é" * 43,
        "x" * 5000,
    ],
)
def test_cualquier_cosa_rara_es_token_invalido(servicio, mala):
    with pytest.raises(TokenInvalido):
        servicio.verificar(mala)


def test_una_credencial_bien_firmada_de_una_region_inexistente_no_vale(
    servicio,
):
    """Aunque alguien con la llave firmara la región 9, no es una región."""
    for region in (0, 4, 9):
        firma = servicio._firma(region, SENSOR_ID)

        with pytest.raises(TokenInvalido):
            servicio.verificar(f"pl1.{region}.{SENSOR_ID}.{firma}")


def test_la_credencial_con_el_uuid_en_mayusculas_no_vale(servicio):
    # Un uuid con letras: en uno solo de dígitos, mayúsculas no cambia nada.
    con_letras = UUID("abcdefab-cdef-abcd-efab-cdefabcdefab")
    prefijo, region, sensor, firma = servicio.emitir(2, con_letras).split(".")

    with pytest.raises(TokenInvalido):
        servicio.verificar(".".join([prefijo, region, sensor.upper(), firma]))


def test_un_jwt_de_persona_no_sirve_como_credencial_de_dispositivo(servicio):
    with pytest.raises(TokenInvalido):
        servicio.verificar("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.firma")


def test_el_error_no_dice_que_parte_fallo(servicio):
    mensajes = set()
    for mala in ("pl1", "pl1.2." + str(SENSOR_ID) + "." + "A" * 43):
        with pytest.raises(TokenInvalido) as error:
            servicio.verificar(mala)
        mensajes.add(str(error.value))

    assert len(mensajes) == 1


def test_emitir_valida_la_region_y_el_sensor(servicio):
    with pytest.raises(ErrorDeValidacion):
        servicio.emitir(4, SENSOR_ID)
    with pytest.raises(ErrorDeValidacion):
        servicio.emitir(2, "no-es-uuid")


def test_la_llave_no_sale_en_repr(servicio):
    assert LLAVE not in repr(servicio)
    assert repr(servicio) == "CredencialesDeDispositivo()"


@pytest.mark.parametrize(
    "llave", [None, "", "corta", "cambiar_esta_clave_" + "x" * 30, 5]
)
def test_una_llave_mala_no_se_acepta(llave):
    with pytest.raises(ConfiguracionInvalida) as error:
        CredencialesDeDispositivo(llave)

    assert "DISPOSITIVO_HMAC_KEY" in str(error.value)


def test_la_llave_de_32_caracteres_se_acepta_y_la_de_31_no():
    CredencialesDeDispositivo("k" * 32)
    with pytest.raises(ConfiguracionInvalida):
        CredencialesDeDispositivo("k" * 31)


def test_desde_el_entorno():
    servicio = CredencialesDeDispositivo.desde_entorno(
        {"DISPOSITIVO_HMAC_KEY": LLAVE}
    )

    assert servicio.verificar(servicio.emitir(1, SENSOR_ID))


def test_desde_el_entorno_sin_la_variable_falla():
    with pytest.raises(ConfiguracionInvalida):
        CredencialesDeDispositivo.desde_entorno({})


@pytest.mark.parametrize("otra", ["JWT_SECRET", "CORREO_HMAC_KEY"])
def test_la_llave_debe_ser_distinta_de_las_otras_llaves(otra):
    entorno = {
        "DISPOSITIVO_HMAC_KEY": LLAVE_JWT,
        "JWT_SECRET": LLAVE_JWT if otra == "JWT_SECRET" else LLAVE_HMAC,
        "CORREO_HMAC_KEY": LLAVE_JWT if otra != "JWT_SECRET" else LLAVE_HMAC,
    }

    with pytest.raises(ConfiguracionInvalida) as error:
        CredencialesDeDispositivo.desde_entorno(entorno)

    assert otra in str(error.value)


# --- la herramienta de línea de comandos -------------------------------------


def test_main_imprime_la_credencial_del_sensor(capsys):
    codigo = dispositivos.main(
        ["--region", "2", "--sensor", str(SENSOR_ID)],
        {"DISPOSITIVO_HMAC_KEY": LLAVE},
    )

    credencial = capsys.readouterr().out.strip()
    assert codigo == 0
    assert CredencialesDeDispositivo(LLAVE).verificar(credencial)


def test_main_sin_llave_no_imprime_nada_y_falla(capsys):
    codigo = dispositivos.main(
        ["--region", "2", "--sensor", str(SENSOR_ID)], {}
    )

    salida = capsys.readouterr()
    assert codigo == 1
    assert salida.out == ""
    assert "DISPOSITIVO_HMAC_KEY" in salida.err


@pytest.mark.parametrize(
    "argumentos",
    [
        ["--region", "9", "--sensor", str(SENSOR_ID)],
        ["--region", "2", "--sensor", "no-es-uuid"],
    ],
)
def test_main_con_datos_malos_falla_sin_imprimir_la_llave(argumentos, capsys):
    codigo = dispositivos.main(argumentos, {"DISPOSITIVO_HMAC_KEY": LLAVE})

    salida = capsys.readouterr()
    assert codigo == 1
    assert salida.out == ""
    assert LLAVE not in salida.err
