"""Pruebas de plantas.datos.postgres con conexiones de mentira."""

import sqlite3
import sys
import threading
import time
from uuid import UUID, uuid4

import pytest

from plantas.datos import postgres
from plantas.datos.postgres import (
    ConfiguracionNodo,
    conectar,
    conexion_a,
    configuracion_nodo,
    es_error_de_base,
    fijar_usuario_app,
    parametros_de_conexion,
    region_del_escritor,
    traducir_error,
    transaccion,
)
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    CorreoYaRegistrado,
    DirectorioNoDisponible,
    ErrorDeBaseDeDatos,
    ErrorDeInfraestructura,
    ErrorDeValidacion,
    NodoNoDisponible,
    PlantaNoEncontrada,
    TipoDeDatoInvalido,
)
from tests.datos.falsos import (
    ConexionFalsa,
    ControladorFalso,
    DatabaseError,
    DataError,
    Error,
    IntegrityError,
    InterfaceError,
    OperationalError,
    ProgrammingError,
)

CLAVE = "clave-secreta-de-prueba"
ENTORNO = {
    "NODO_NORTE_HOST": "pg-norte",
    "NODO_CENTRO_HOST": "pg-centro",
    "NODO_SUR_HOST": "pg-sur",
    "PG_PASS_API": CLAVE,
}
QUIEN = UUID("11111111-1111-1111-1111-111111111111")


# --- configuración -----------------------------------------------------------


def test_la_configuracion_lee_el_host_de_la_region():
    assert configuracion_nodo(1, ENTORNO).host == "pg-norte"
    assert configuracion_nodo(2, ENTORNO).host == "pg-centro"
    assert configuracion_nodo(3, ENTORNO).host == "pg-sur"


def test_la_configuracion_tiene_valores_por_omision():
    config = configuracion_nodo(2, ENTORNO)
    assert config.puerto == 5432
    assert config.base == "plantas"
    assert config.usuario == "plantas_api"
    assert config.region_id == 2


def test_la_configuracion_acepta_puerto_base_y_usuario_del_entorno():
    entorno = {
        **ENTORNO,
        "API_NODO_SUR_PUERTO": " 5443 ",
        "POSTGRES_DB": "otra",
        "PG_USUARIO_API": "otro_usuario",
    }
    config = configuracion_nodo(3, entorno)
    assert (config.puerto, config.base, config.usuario) == (
        5443,
        "otra",
        "otro_usuario",
    )


def test_la_configuracion_lee_del_entorno_real_si_no_se_da_uno(monkeypatch):
    for nombre, valor in ENTORNO.items():
        monkeypatch.setenv(nombre, valor)
    assert configuracion_nodo(1).host == "pg-norte"


def test_la_api_puede_tener_su_propia_direccion_distinta_a_la_de_los_nodos():
    """En el laboratorio los nodos se ven como pg-norte y la API, en tu
    computadora, como localhost: cambiar una no debe romper la otra."""
    entorno = {
        **ENTORNO,
        "API_NODO_NORTE_HOST": "localhost",
        "API_NODO_NORTE_PUERTO": "5441",
    }
    config = configuracion_nodo(1, entorno)
    assert (config.host, config.puerto) == ("localhost", 5441)
    # Las otras regiones siguen usando la dirección de los nodos.
    assert configuracion_nodo(2, entorno).host == "pg-centro"


def test_una_direccion_de_la_api_vacia_se_ignora():
    entorno = {**ENTORNO, "API_NODO_SUR_HOST": "   "}
    assert configuracion_nodo(3, entorno).host == "pg-sur"


def test_si_no_hay_ninguna_direccion_se_pide_la_de_los_nodos():
    entorno = {"PG_PASS_API": CLAVE}
    with pytest.raises(ConfiguracionInvalida, match="NODO_SUR_HOST"):
        configuracion_nodo(3, entorno)


@pytest.mark.parametrize("falta", ["NODO_CENTRO_HOST", "PG_PASS_API"])
def test_si_falta_una_variable_obligatoria_se_dice_cual(falta):
    entorno = {k: v for k, v in ENTORNO.items() if k != falta}
    with pytest.raises(ConfiguracionInvalida) as error:
        configuracion_nodo(2, entorno)
    assert falta in str(error.value)


def test_una_variable_con_solo_espacios_cuenta_como_vacia():
    with pytest.raises(ConfiguracionInvalida, match="PG_PASS_API"):
        configuracion_nodo(1, {**ENTORNO, "PG_PASS_API": "   "})


@pytest.mark.parametrize("puerto", ["abc", "0", "65536", "-1", "5.4", "٥٤٣٢"])
def test_un_puerto_invalido_se_rechaza_sin_mostrar_su_valor(puerto):
    entorno = {**ENTORNO, "API_NODO_NORTE_PUERTO": puerto}
    with pytest.raises(ConfiguracionInvalida) as error:
        configuracion_nodo(1, entorno)
    assert "API_NODO_NORTE_PUERTO" in str(error.value)
    assert puerto not in str(error.value)


def test_el_limite_de_los_puertos_se_acepta():
    for puerto in ("1", "65535"):
        entorno = {**ENTORNO, "API_NODO_NORTE_PUERTO": puerto}
        assert configuracion_nodo(1, entorno).puerto == int(puerto)


@pytest.mark.parametrize("region", [0, 4, "x", None, True])
def test_una_region_invalida_se_rechaza(region):
    with pytest.raises(ErrorDeValidacion):
        configuracion_nodo(region, ENTORNO)


def test_la_contrasena_no_aparece_en_el_repr():
    config = configuracion_nodo(1, ENTORNO)
    assert CLAVE not in repr(config)
    assert CLAVE not in str(config)
    assert config.password == CLAVE


def test_la_configuracion_no_se_puede_cambiar():
    config = configuracion_nodo(1, ENTORNO)
    with pytest.raises(AttributeError):
        config.host = "otro"


@pytest.mark.parametrize(
    ("valor", "region"),
    [("norte", 1), ("centro", 2), ("sur", 3), ("  SUR ", 3), ("Centro", 2)],
)
def test_el_escritor_de_las_globales_se_lee_del_entorno(valor, region):
    assert region_del_escritor({"ESCRITOR_GLOBALES": valor}) == region


def test_el_escritor_por_omision_es_el_norte():
    assert region_del_escritor({}) == 1


def test_el_escritor_lee_el_entorno_real_si_no_se_da_uno(monkeypatch):
    monkeypatch.setenv("ESCRITOR_GLOBALES", "sur")
    assert region_del_escritor() == 3


def test_un_escritor_desconocido_se_rechaza():
    with pytest.raises(ConfiguracionInvalida, match="ESCRITOR_GLOBALES"):
        region_del_escritor({"ESCRITOR_GLOBALES": "oeste"})


def test_los_parametros_de_conexion_llevan_limites_de_tiempo():
    config = ConfiguracionNodo(2, "h", 5442, "plantas", "u", CLAVE)
    parametros = parametros_de_conexion(config)
    assert parametros["host"] == "h"
    assert parametros["port"] == 5442
    assert parametros["dbname"] == "plantas"
    assert parametros["user"] == "u"
    assert parametros["password"] == CLAVE
    assert parametros["connect_timeout"] == 5
    assert "statement_timeout=10000" in parametros["options"]
    assert "lock_timeout=5000" in parametros["options"]
    assert (
        "idle_in_transaction_session_timeout=15000" in (parametros["options"])
    )
    assert CLAVE not in parametros["options"]


# --- traducción de errores ---


@pytest.mark.parametrize(
    "sqlstate",
    [
        "08000",
        "08006",
        "08001",
        "53300",
        "53200",
        "57P01",
        "57P02",
        "57P03",
        "57014",
        "25006",
        "40001",
        "40P01",
        "55P03",
    ],
)
def test_los_errores_de_nodo_caido_son_nodo_no_disponible(sqlstate):
    traducido = traducir_error(OperationalError("x", sqlstate), 3)
    assert isinstance(traducido, NodoNoDisponible)
    assert traducido.region_id == 3
    assert traducido.servicio == "PostgreSQL"


@pytest.mark.parametrize("clase", [OperationalError, InterfaceError])
def test_sin_sqlstate_un_error_de_conexion_es_nodo_no_disponible(clase):
    traducido = traducir_error(clase("connection refused"), 1)
    assert isinstance(traducido, NodoNoDisponible)


@pytest.mark.parametrize("clase", [DataError, ProgrammingError, Error])
def test_sin_sqlstate_otro_error_del_controlador_es_error_de_base(clase):
    traducido = traducir_error(clase("raro"), 1)
    assert type(traducido) is ErrorDeBaseDeDatos
    assert traducido.codigo_sql is None


@pytest.mark.parametrize(
    "restriccion", ["directorio_correo_pkey", "uq_usuario_correo"]
)
def test_un_correo_repetido_es_correo_ya_registrado(restriccion):
    error = IntegrityError("dup", "23505", restriccion=restriccion)
    assert isinstance(traducir_error(error, 1), CorreoYaRegistrado)


def test_otra_restriccion_unica_no_es_un_correo_repetido():
    error = IntegrityError("dup", "23505", restriccion="uq_sensor_dispositivo")
    traducido = traducir_error(error, 1)
    assert type(traducido) is ErrorDeBaseDeDatos
    assert traducido.codigo_sql == "23505"


def test_una_unica_sin_nombre_de_restriccion_no_es_un_correo_repetido():
    traducido = traducir_error(IntegrityError("dup", "23505"), 1)
    assert type(traducido) is ErrorDeBaseDeDatos


def test_un_check_violation_es_error_de_validacion_con_su_restriccion():
    error = IntegrityError("x", "23514", restriccion="ck_planta_apodo")
    traducido = traducir_error(error, 1)
    assert isinstance(traducido, ErrorDeValidacion)
    assert traducido.campo == "ck_planta_apodo"
    assert "ck_planta_apodo" in traducido.mensaje


def test_un_check_violation_sin_restriccion_sigue_siendo_de_validacion():
    traducido = traducir_error(IntegrityError("x", "23514"), 1)
    assert isinstance(traducido, ErrorDeValidacion)
    assert traducido.campo is None
    assert "(" not in traducido.mensaje


def test_un_dato_obligatorio_faltante_dice_la_columna():
    error = IntegrityError("x", "23502", columna="apodo")
    traducido = traducir_error(error, 1)
    assert isinstance(traducido, ErrorDeValidacion)
    assert traducido.campo == "apodo"
    assert "apodo" in traducido.mensaje


def test_un_dato_obligatorio_faltante_sin_columna_se_explica_igual():
    traducido = traducir_error(IntegrityError("x", "23502"), 1)
    assert isinstance(traducido, ErrorDeValidacion)
    assert "columna desconocida" in traducido.mensaje


def test_una_llave_foranea_rota_es_error_de_validacion():
    error = IntegrityError("x", "23503", restriccion="fk_planta_especie")
    traducido = traducir_error(error, 1)
    assert isinstance(traducido, ErrorDeValidacion)
    assert traducido.campo == "fk_planta_especie"


@pytest.mark.parametrize("sqlstate", ["22P02", "22001", "22003", "22007"])
def test_un_dato_con_formato_o_tamano_invalido_es_de_validacion(sqlstate):
    traducido = traducir_error(DataError("x", sqlstate), 1)
    assert isinstance(traducido, ErrorDeValidacion)


def test_planta_no_encontrada_necesita_saber_cual_planta():
    planta = uuid4()
    error = DatabaseError("x", "P0002")
    traducido = traducir_error(error, 2, planta_id=planta)
    assert isinstance(traducido, PlantaNoEncontrada)
    assert (traducido.planta_id, traducido.region_id) == (planta, 2)
    sin_planta = traducir_error(error, 2)
    assert type(sin_planta) is ErrorDeBaseDeDatos
    assert sin_planta.codigo_sql == "P0002"


def test_el_directorio_rechazado_por_seguridad_es_directorio_no_disponible():
    error = ProgrammingError("x", "42501", tabla="directorio_correo")
    assert isinstance(traducir_error(error, 1), DirectorioNoDisponible)


def test_otro_permiso_negado_es_error_de_base():
    error = ProgrammingError("x", "42501", tabla="planta")
    traducido = traducir_error(error, 1)
    assert type(traducido) is ErrorDeBaseDeDatos
    assert traducido.codigo_sql == "42501"


@pytest.mark.parametrize("sqlstate", ["28000", "28P01"])
def test_las_credenciales_rechazadas_son_configuracion_invalida(sqlstate):
    traducido = traducir_error(OperationalError("x", sqlstate), 1)
    assert isinstance(traducido, ConfiguracionInvalida)
    assert "PG_PASS_API" in str(traducido)


@pytest.mark.parametrize("sqlstate", ["42P01", "42601", "XX000", "P0001"])
def test_lo_inesperado_es_error_de_base_con_su_codigo(sqlstate):
    traducido = traducir_error(ProgrammingError("x", sqlstate), 1)
    assert type(traducido) is ErrorDeBaseDeDatos
    assert traducido.codigo_sql == sqlstate


def test_el_texto_de_postgres_nunca_llega_a_la_excepcion_traducida():
    secreto = "Key (correo)=(ana@example.com) already exists password=abc"
    for sqlstate in ("23505", "23514", "22P02", "42P01", "08006", "28P01"):
        traducido = traducir_error(Error(secreto, sqlstate), 1)
        assert "ana@example.com" not in str(traducido)
        assert "password=abc" not in str(traducido)


def test_lo_que_no_es_de_la_base_no_se_traduce():
    assert traducir_error(ValueError("x"), 1) is None
    assert traducir_error(KeyboardInterrupt(), 1) is None


def test_el_sqlstate_tambien_se_lee_como_pgcode_de_psycopg2():
    class ViejoError(OperationalError):
        pass

    error = ViejoError("x")
    error.sqlstate = None
    error.pgcode = "57P01"
    assert isinstance(traducir_error(error, 1), NodoNoDisponible)


def test_los_errores_de_sqlite_tambien_son_errores_de_base():
    """sqlite3 sigue DB-API 2.0: la detección no depende de psycopg."""
    assert es_error_de_base(sqlite3.OperationalError("x"))
    assert es_error_de_base(sqlite3.IntegrityError("x"))
    assert not es_error_de_base(ValueError("x"))
    traducido = traducir_error(sqlite3.OperationalError("locked"), 2)
    assert isinstance(traducido, NodoNoDisponible)


def test_toda_traduccion_es_un_error_de_la_aplicacion():
    for sqlstate in ("08006", "23505", "23514", "42P01", "28P01", "P0002"):
        assert traducir_error(Error("x", sqlstate), 1) is not None


# --- conectar ----------------------------------------------------------------


def test_conectar_manda_los_parametros_al_controlador():
    controlador = ControladorFalso()
    conexion = conectar(2, ENTORNO, controlador=controlador)
    assert conexion is controlador.conexion
    (llamada,) = controlador.llamadas
    assert llamada["host"] == "pg-centro"
    assert llamada["password"] == CLAVE
    assert llamada["user"] == "plantas_api"


def test_conectar_deja_la_conexion_sin_autocommit():
    controlador = ControladorFalso()
    controlador.conexion.autocommit = True
    assert conectar(1, ENTORNO, controlador=controlador).autocommit is False


def test_un_nodo_que_no_responde_es_nodo_no_disponible_sin_la_clave():
    controlador = ControladorFalso(
        falla=OperationalError(f"connection refused password={CLAVE}")
    )
    with pytest.raises(NodoNoDisponible) as error:
        conectar(3, ENTORNO, controlador=controlador)
    assert error.value.region_id == 3
    assert CLAVE not in str(error.value)
    assert isinstance(error.value.__cause__, OperationalError)


def test_conectar_con_credenciales_malas_dice_que_variable_revisar():
    controlador = ControladorFalso(falla=OperationalError("x", "28P01"))
    with pytest.raises(ConfiguracionInvalida, match="PG_PASS_API"):
        conectar(1, ENTORNO, controlador=controlador)


def test_un_error_que_no_es_de_la_base_pasa_sin_cambiar():
    falla = TypeError("argumento raro")
    controlador = ControladorFalso(falla=falla)
    with pytest.raises(TypeError) as error:
        conectar(1, ENTORNO, controlador=controlador)
    assert error.value is falla


def test_conectar_valida_la_configuracion_antes_de_llamar_al_controlador():
    controlador = ControladorFalso()
    with pytest.raises(ConfiguracionInvalida):
        conectar(1, {}, controlador=controlador)
    assert controlador.llamadas == []


def test_sin_psycopg_instalado_se_dice_que_falta(monkeypatch):
    monkeypatch.setitem(sys.modules, "psycopg", None)
    with pytest.raises(ConfiguracionInvalida, match="psycopg"):
        conectar(1, ENTORNO)


def test_conectar_usa_psycopg_si_no_se_da_otro_controlador(monkeypatch):
    controlador = ControladorFalso()
    monkeypatch.setitem(sys.modules, "psycopg", controlador)
    assert conectar(1, ENTORNO) is controlador.conexion


def test_conexion_a_cierra_al_salir():
    controlador = ControladorFalso()
    with conexion_a(1, ENTORNO, controlador=controlador) as conexion:
        assert ("close",) not in conexion.eventos
    assert conexion.eventos == [("close",)]


def test_conexion_a_cierra_aunque_haya_un_error():
    controlador = ControladorFalso()
    with pytest.raises(RuntimeError):
        with conexion_a(1, ENTORNO, controlador=controlador):
            raise RuntimeError("fallo")
    assert controlador.conexion.eventos == [("close",)]


def test_si_cerrar_falla_no_se_tapa_nada():
    controlador = ControladorFalso()
    controlador.conexion.falla_al_cerrar = InterfaceError("ya estaba cerrada")
    with conexion_a(1, ENTORNO, controlador=controlador):
        pass


# --- fijar_usuario_app ---


def test_el_usuario_viaja_como_parametro_no_pegado_al_sql():
    cursor = ConexionFalsa().cursor()
    assert fijar_usuario_app(cursor, QUIEN) == QUIEN
    (evento,) = cursor.conexion.eventos[1:]
    assert evento == ("execute", postgres.SQL_FIJAR_USUARIO, (str(QUIEN),))
    assert "%s" in postgres.SQL_FIJAR_USUARIO
    assert str(QUIEN) not in postgres.SQL_FIJAR_USUARIO
    assert "set_config('app.usuario_id', %s, true)" in (
        postgres.SQL_FIJAR_USUARIO
    )


def test_el_usuario_fijado_vale_solo_para_la_transaccion():
    # El tercer argumento de set_config es is_local: sin él el valor se
    # quedaría en la conexión y la siguiente petición lo heredaría.
    assert postgres.SQL_FIJAR_USUARIO.endswith(", true)")


def test_el_usuario_puede_darse_como_texto():
    cursor = ConexionFalsa().cursor()
    assert fijar_usuario_app(cursor, str(QUIEN).upper()) == QUIEN


@pytest.mark.parametrize(
    "malo",
    [None, "", "no-es-uuid", "x'; DROP TABLE usuario;--", 123, "1" * 31],
)
def test_un_usuario_que_no_es_uuid_no_llega_a_la_base(malo):
    conexion = ConexionFalsa()
    with pytest.raises(ErrorDeValidacion):
        fijar_usuario_app(conexion.cursor(), malo)
    assert conexion.sqls == []


# --- transaccion ---


def test_una_operacion_buena_fija_el_usuario_ejecuta_y_confirma():
    conexion = ConexionFalsa()
    with transaccion(conexion, region_id=2, usuario_id=QUIEN) as cursor:
        cursor.execute("SELECT 1", ())
    assert conexion.eventos == [
        ("cursor",),
        ("execute", postgres.SQL_FIJAR_USUARIO, (str(QUIEN),)),
        ("execute", "SELECT 1", ()),
        ("commit",),
        ("cursor.close",),
    ]


def test_el_usuario_se_fija_antes_que_cualquier_consulta():
    conexion = ConexionFalsa()
    with transaccion(conexion, region_id=1, usuario_id=QUIEN) as cursor:
        cursor.execute("INSERT ...", ())
    assert conexion.sqls[0] == postgres.SQL_FIJAR_USUARIO


def test_un_error_a_medias_hace_rollback_y_no_commit():
    conexion = ConexionFalsa()
    with pytest.raises(RuntimeError):
        with transaccion(conexion, region_id=1, usuario_id=QUIEN) as cursor:
            cursor.execute("INSERT 1", ())
            raise RuntimeError("fallo a la mitad")
    assert "commit" not in conexion.nombres
    assert conexion.nombres.count("rollback") == 1
    assert conexion.nombres[-2:] == ["rollback", "cursor.close"]


def test_un_error_que_no_es_de_la_base_se_relanza_sin_cambiar():
    conexion = ConexionFalsa()
    original = ValueError("mío")
    with pytest.raises(ValueError) as error:
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            raise original
    assert error.value is original


def test_un_error_de_la_aplicacion_pasa_sin_traducir():
    conexion = ConexionFalsa()
    original = PlantaNoEncontrada(uuid4(), 1)
    with pytest.raises(PlantaNoEncontrada) as error:
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            raise original
    assert error.value is original
    assert "rollback" in conexion.nombres


def test_un_error_de_la_base_se_traduce_y_conserva_su_causa():
    conexion = ConexionFalsa()
    original = IntegrityError("dup", "23505", "directorio_correo_pkey")
    with pytest.raises(CorreoYaRegistrado) as error:
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            raise original
    assert error.value.__cause__ is original
    assert "rollback" in conexion.nombres
    assert "commit" not in conexion.nombres


def test_la_planta_del_contexto_sirve_para_traducir_p0002():
    planta = uuid4()
    with pytest.raises(PlantaNoEncontrada) as error:
        with transaccion(
            ConexionFalsa(), region_id=3, usuario_id=QUIEN, planta_id=planta
        ):
            raise DatabaseError("no existe", "P0002")
    assert (error.value.planta_id, error.value.region_id) == (planta, 3)


def test_si_falla_al_fijar_el_usuario_nada_se_ejecuta_y_se_deshace():
    conexion = ConexionFalsa(
        fallas_sql=[("set_config", OperationalError("x", "57P01"))]
    )
    with pytest.raises(NodoNoDisponible):
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            pytest.fail("no debió entrar al bloque")
    assert "rollback" in conexion.nombres
    assert "commit" not in conexion.nombres


def test_si_falla_el_commit_se_deshace_y_se_traduce():
    conexion = ConexionFalsa()
    conexion.falla_en_commit = OperationalError("se cayó", "08006")
    with pytest.raises(NodoNoDisponible):
        with transaccion(conexion, region_id=2, usuario_id=QUIEN):
            pass
    assert conexion.nombres.count("rollback") == 1


def test_si_el_rollback_tambien_falla_se_informa_el_error_original():
    conexion = ConexionFalsa()
    conexion.falla_en_rollback = InterfaceError("conexión cerrada")
    with pytest.raises(RuntimeError, match="el original"):
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            raise RuntimeError("el original")


def test_si_cerrar_el_cursor_falla_no_se_tapa_el_resultado():
    conexion = ConexionFalsa()
    conexion.falla_al_cerrar_cursor = InterfaceError("ya cerrado")
    with transaccion(conexion, region_id=1, usuario_id=QUIEN):
        pass
    assert "commit" in conexion.nombres


def test_una_interrupcion_tambien_deshace_y_se_relanza():
    conexion = ConexionFalsa()
    with pytest.raises(KeyboardInterrupt):
        with transaccion(conexion, region_id=1, usuario_id=QUIEN):
            raise KeyboardInterrupt
    assert "rollback" in conexion.nombres
    assert "commit" not in conexion.nombres


def test_sin_usuario_no_se_abre_una_transaccion_de_escritura():
    conexion = ConexionFalsa()
    with pytest.raises(TipoDeDatoInvalido):
        with transaccion(conexion, region_id=1):
            pytest.fail("no debió entrar al bloque")
    assert conexion.eventos == []


@pytest.mark.parametrize("region", [0, 4, None, "x"])
def test_una_region_invalida_no_toca_la_conexion(region):
    conexion = ConexionFalsa()
    with pytest.raises(ErrorDeValidacion):
        with transaccion(conexion, region_id=region, usuario_id=QUIEN):
            pytest.fail("no debió entrar al bloque")
    assert conexion.eventos == []


def test_un_usuario_que_no_es_uuid_no_abre_la_transaccion():
    conexion = ConexionFalsa()
    with pytest.raises(ErrorDeValidacion):
        with transaccion(conexion, region_id=1, usuario_id="'; --"):
            pytest.fail("no debió entrar al bloque")
    assert conexion.eventos == []


def test_solo_lectura_se_declara_antes_que_todo_y_no_necesita_usuario():
    conexion = ConexionFalsa()
    with transaccion(conexion, region_id=1, solo_lectura=True) as cursor:
        cursor.execute("SELECT 1", ())
    assert conexion.sqls == [postgres.SQL_SOLO_LECTURA, "SELECT 1"]
    assert "commit" in conexion.nombres


def test_solo_lectura_con_usuario_declara_y_luego_fija_al_usuario():
    conexion = ConexionFalsa()
    with transaccion(
        conexion, region_id=1, usuario_id=QUIEN, solo_lectura=True
    ):
        pass
    assert conexion.sqls == [
        postgres.SQL_SOLO_LECTURA,
        postgres.SQL_FIJAR_USUARIO,
    ]


def test_solo_lectura_igual_rechaza_un_usuario_que_no_es_uuid():
    conexion = ConexionFalsa()
    with pytest.raises(ErrorDeValidacion):
        with transaccion(
            conexion, region_id=1, usuario_id="x", solo_lectura=True
        ):
            pytest.fail("no debió entrar al bloque")
    assert conexion.eventos == []


def test_el_cursor_se_cierra_siempre():
    for fallar in (False, True):
        conexion = ConexionFalsa()
        try:
            with transaccion(conexion, region_id=1, usuario_id=QUIEN):
                if fallar:
                    raise RuntimeError("x")
        except RuntimeError:
            pass
        assert conexion.nombres[-1] == "cursor.close"


def test_los_errores_de_infraestructura_se_pueden_atrapar_juntos():
    for sqlstate in ("08006", "42P01", "42501"):
        with pytest.raises(ErrorDeInfraestructura):
            with transaccion(ConexionFalsa(), region_id=1, usuario_id=QUIEN):
                raise ProgrammingError("x", sqlstate)


# --- plazo del commit (el directorio espera a un suscriptor) ----------------


def test_un_commit_que_se_confirma_a_tiempo_no_es_un_error():
    conexion = ConexionFalsa()
    with transaccion(
        conexion, region_id=1, usuario_id=QUIEN, plazo_commit=5.0
    ):
        pass
    assert "commit" in conexion.nombres
    assert "cancel" not in conexion.nombres


def test_un_commit_que_no_termina_a_tiempo_se_cancela_y_es_directorio_caido():
    conexion = ConexionFalsa()
    conexion.commit_se_queda_esperando = True
    with pytest.raises(DirectorioNoDisponible):
        with transaccion(
            conexion, region_id=1, usuario_id=QUIEN, plazo_commit=0.05
        ):
            pass
    assert "cancel" in conexion.nombres


def test_si_cancelar_falla_igual_se_avisa_que_el_directorio_no_confirmo():
    conexion = ConexionFalsa()
    conexion.commit_se_queda_esperando = True
    conexion.falla_al_cancelar = InterfaceError("no se pudo cancelar")
    with pytest.raises(DirectorioNoDisponible):
        with transaccion(
            conexion, region_id=1, usuario_id=QUIEN, plazo_commit=0.05
        ):
            pass


def test_sin_plazo_el_commit_no_arranca_ningun_temporizador():
    conexion = ConexionFalsa()
    hilos_antes = threading.active_count()
    with transaccion(conexion, region_id=1, usuario_id=QUIEN):
        assert threading.active_count() == hilos_antes
    assert "cancel" not in conexion.nombres


def test_el_temporizador_se_apaga_al_terminar_el_commit():
    conexion = ConexionFalsa()
    with transaccion(
        conexion, region_id=1, usuario_id=QUIEN, plazo_commit=0.05
    ):
        pass
    time.sleep(0.2)  # más que el plazo: si siguiera vivo, cancelaría
    assert "cancel" not in conexion.nombres


def test_un_error_del_commit_con_plazo_se_traduce_como_siempre():
    conexion = ConexionFalsa()
    conexion.falla_en_commit = OperationalError("se cayó", "08006")
    with pytest.raises(NodoNoDisponible):
        with transaccion(
            conexion, region_id=1, usuario_id=QUIEN, plazo_commit=5.0
        ):
            pass


def test_el_plazo_del_directorio_es_corto_pero_razonable():
    assert 1 <= postgres.PLAZO_COMMIT_DIRECTORIO <= 15
