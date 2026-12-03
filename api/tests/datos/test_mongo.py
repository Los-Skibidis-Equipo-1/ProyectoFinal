"""Pruebas de las lecturas en MongoDB (B14), con un MongoDB de mentira.

Comprueban lo que la API promete, no lo que haga un servidor real: que cada
lectura va al MongoDB de su región y a ningún otro, que guardar es
idempotente, que se reintenta ante un nodo caído y luego se avisa, que lo que
se lee es igual a lo que se guardó y que ningún texto del cliente llega como
parte de un filtro. Que el servidor real cumpla (índices, expiración,
permisos) lo comprueba A15.
"""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from plantas.datos import mongo
from plantas.datos.mongo import (
    INDICES,
    ConfiguracionMongo,
    NodosMongo,
    RepositorioDeLecturas,
    configuracion_mongo,
    id_del_documento,
)
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ErrorDeBaseDeDatos,
    FechaInvalida,
    LecturaNoGuardada,
    NodoNoDisponible,
    TipoDeDatoInvalido,
    ValorFueraDeRango,
)
from plantas.dominio.lecturas import LecturaHumedad
from tests.datos.falsos_mongo import (
    ConnectionFailure,
    ControladorFalso,
    OperationFailure,
    ServerSelectionTimeoutError,
)
from tests.fabricas import (
    AHORA,
    MINUTO,
    PLANTA_ID,
    SENSOR_ID,
    hacer_lectura_ambiente,
    hacer_lectura_humedad,
)

ENTORNO = {
    "MONGO_NORTE_HOST": "mongo-norte",
    "MONGO_CENTRO_HOST": "mongo-centro",
    "MONGO_SUR_HOST": "mongo-sur",
    "MONGO_PASS_API": "clave-de-mentira",
}
OTRA_PLANTA = UUID("55555555-5555-5555-5555-555555555555")
OTRO_SENSOR = UUID("66666666-6666-6666-6666-666666666666")


@pytest.fixture
def controlador():
    return ControladorFalso()


@pytest.fixture
def nodos(controlador):
    return NodosMongo(ENTORNO, controlador=controlador)


@pytest.fixture
def pausas():
    return []


@pytest.fixture
def repo(nodos, pausas):
    return RepositorioDeLecturas(nodos, esperar=pausas.append)


def coleccion(controlador, region):
    host = {1: "mongo-norte", 2: "mongo-centro", 3: "mongo-sur"}[region]
    return controlador.coleccion(host)


# --- configuración -----------------------------------------------------------


def test_la_configuracion_usa_los_valores_por_defecto():
    config = configuracion_mongo(1, ENTORNO)

    assert config == ConfiguracionMongo(
        region_id=1,
        host="mongo-norte",
        puerto=27017,
        base="plantas",
        usuario="plantas_api",
        base_de_autenticacion="plantas",
        password="clave-de-mentira",
    )


def test_la_direccion_para_la_api_gana_a_la_de_los_nodos():
    entorno = {**ENTORNO, "API_MONGO_SUR_HOST": "localhost"}

    assert configuracion_mongo(3, entorno).host == "localhost"
    assert configuracion_mongo(2, entorno).host == "mongo-centro"


def test_se_pueden_cambiar_puerto_base_usuario_y_autenticacion():
    entorno = {
        **ENTORNO,
        "API_MONGO_CENTRO_PUERTO": "27042",
        "MONGO_BASE": "otra",
        "MONGO_USUARIO_API": "yo",
        "MONGO_AUTH_BASE": "admin",
    }

    config = configuracion_mongo(2, entorno)

    assert (config.puerto, config.base, config.usuario) == (
        27042,
        "otra",
        "yo",
    )
    assert config.base_de_autenticacion == "admin"


@pytest.mark.parametrize(
    ("quitar", "variable"),
    [
        ("MONGO_PASS_API", "MONGO_PASS_API"),
        ("MONGO_NORTE_HOST", "MONGO_NORTE_HOST"),
    ],
)
def test_si_falta_algo_obligatorio_dice_cual(quitar, variable):
    entorno = {k: v for k, v in ENTORNO.items() if k != quitar}

    with pytest.raises(ConfiguracionInvalida) as error:
        configuracion_mongo(1, entorno)

    assert variable in str(error.value)
    assert "clave-de-mentira" not in str(error.value)


@pytest.mark.parametrize(
    "puerto", ["abc", "0", "65536", "70000", "-1", "27017.5", "²"]
)
def test_un_puerto_raro_se_rechaza(puerto):
    entorno = {**ENTORNO, "API_MONGO_NORTE_PUERTO": puerto}

    with pytest.raises(ConfiguracionInvalida) as error:
        configuracion_mongo(1, entorno)

    assert "API_MONGO_NORTE_PUERTO" in str(error.value)


@pytest.mark.parametrize("puerto", ["1", "65535"])
def test_los_puertos_de_los_extremos_se_aceptan(puerto):
    entorno = {**ENTORNO, "API_MONGO_NORTE_PUERTO": puerto}

    assert configuracion_mongo(1, entorno).puerto == int(puerto)


def test_la_contrasena_no_sale_en_repr():
    assert "clave-de-mentira" not in repr(configuracion_mongo(1, ENTORNO))


def test_una_region_que_no_existe_se_rechaza():
    with pytest.raises(ValorFueraDeRango):
        configuracion_mongo(4, ENTORNO)


# --- clientes ----------------------------------------------------------------


def test_el_cliente_se_abre_al_usarse_y_con_lo_que_pide_la_api(
    nodos, controlador
):
    assert controlador.clientes == []

    nodos.coleccion(1)

    (cliente,) = controlador.clientes
    assert cliente.opciones == {
        "host": "mongo-norte",
        "port": 27017,
        "username": "plantas_api",
        "password": "clave-de-mentira",
        "authSource": "plantas",
        "tz_aware": True,
        "appname": "plantas-api",
        "serverSelectionTimeoutMS": mongo.MS_PARA_ELEGIR_SERVIDOR,
        "connectTimeoutMS": mongo.MS_PARA_CONECTAR,
        "socketTimeoutMS": mongo.MS_MAXIMO_POR_OPERACION,
    }


def test_hay_un_cliente_por_region_y_se_reutiliza(nodos, controlador):
    nodos.coleccion(1)
    nodos.coleccion(1)
    nodos.coleccion(3)

    assert [c.opciones["host"] for c in controlador.clientes] == [
        "mongo-norte",
        "mongo-sur",
    ]


def test_cada_region_tiene_su_propia_coleccion(nodos, controlador):
    nodos.coleccion(1).insert_one({"_id": "a"})

    assert len(coleccion(controlador, 1).documentos) == 1
    assert coleccion(controlador, 2).documentos == []
    assert coleccion(controlador, 3).documentos == []


def test_falta_una_variable_y_solo_falla_esa_region():
    entorno = {k: v for k, v in ENTORNO.items() if k != "MONGO_SUR_HOST"}
    nodos = NodosMongo(entorno, controlador=ControladorFalso())

    nodos.coleccion(1)  # no falla
    with pytest.raises(ConfiguracionInvalida):
        nodos.coleccion(3)


def test_cerrar_cierra_todos_los_clientes(nodos, controlador):
    nodos.coleccion(1)
    nodos.coleccion(2)

    nodos.cerrar()

    assert all(c.cerrado for c in controlador.clientes)
    nodos.coleccion(1)  # se puede volver a usar: abre uno nuevo
    assert len(controlador.clientes) == 3


def test_cerrar_no_falla_si_un_cliente_falla_al_cerrar(nodos, controlador):
    nodos.coleccion(1)

    def mal():
        raise RuntimeError("no se pudo")

    controlador.clientes[0].close = mal

    nodos.cerrar()  # no debe lanzar


def test_sin_pymongo_instalado_dice_que_falta(monkeypatch):
    def no_hay(nombre):
        raise ImportError(nombre)

    monkeypatch.setattr(mongo.importlib, "import_module", no_hay)

    with pytest.raises(ConfiguracionInvalida) as error:
        NodosMongo(ENTORNO).coleccion(1)

    assert "pymongo" in str(error.value)


def test_el_controlador_real_se_carga_una_sola_vez(monkeypatch):
    llamadas = []

    def cargar(nombre):
        llamadas.append(nombre)
        return ControladorFalso()

    monkeypatch.setattr(mongo.importlib, "import_module", cargar)
    nodos = NodosMongo(ENTORNO)

    nodos.coleccion(1)
    nodos.coleccion(2)

    assert llamadas == ["pymongo"]


# --- guardar -----------------------------------------------------------------


def test_la_lectura_se_guarda_en_el_mongodb_de_su_region(repo, controlador):
    for region in (1, 2, 3):
        lectura = hacer_lectura_humedad(
            region_id=region, timestamp=AHORA - region * MINUTO
        )
        assert repo.guardar_lectura(lectura) is True

    for region in (1, 2, 3):
        (documento,) = coleccion(controlador, region).documentos
        assert documento["region_id"] == region


def test_el_documento_guardado_tiene_la_forma_de_la_lectura(repo, controlador):
    lectura = hacer_lectura_humedad(humedad_suelo_pct=31.5)

    repo.guardar_lectura(lectura)

    (documento,) = coleccion(controlador, 2).documentos
    assert documento == {
        "_id": f"{SENSOR_ID}|{int((AHORA - MINUTO).timestamp() * 1000)}",
        "sensor_id": str(SENSOR_ID),
        "planta_id": str(PLANTA_ID),
        "region_id": 2,
        "tipo": "humedad",
        "timestamp": AHORA - MINUTO,
        "humedad_suelo_pct": 31.5,
    }


def test_se_guardan_los_dos_tipos_de_lectura(repo, controlador):
    repo.guardar_lectura(hacer_lectura_humedad())
    repo.guardar_lectura(hacer_lectura_ambiente(sensor_id=OTRO_SENSOR))

    tipos = {d["tipo"] for d in coleccion(controlador, 2).documentos}
    assert tipos == {"humedad", "ambiente"}


def test_guardar_dos_veces_la_misma_lectura_no_la_duplica(repo, controlador):
    lectura = hacer_lectura_humedad()

    assert repo.guardar_lectura(lectura) is True
    assert repo.guardar_lectura(lectura) is False

    assert len(coleccion(controlador, 2).documentos) == 1


def test_el_duplicado_no_pisa_la_primera_lectura(repo, controlador):
    repo.guardar_lectura(hacer_lectura_humedad(humedad_suelo_pct=10))

    repo.guardar_lectura(hacer_lectura_humedad(humedad_suelo_pct=90))

    (documento,) = coleccion(controlador, 2).documentos
    assert documento["humedad_suelo_pct"] == 10


def test_dos_sensores_en_el_mismo_instante_no_son_duplicado(repo, controlador):
    repo.guardar_lectura(hacer_lectura_humedad())
    repo.guardar_lectura(hacer_lectura_humedad(sensor_id=OTRO_SENSOR))

    assert len(coleccion(controlador, 2).documentos) == 2


def test_el_id_depende_del_sensor_y_del_milisegundo():
    base = datetime(2026, 11, 27, 12, 0, 0, 123_999, tzinfo=UTC)

    mismo_ms = base.replace(microsecond=123_000)
    otro_ms = base.replace(microsecond=124_000)
    assert id_del_documento(SENSOR_ID, base) == id_del_documento(
        SENSOR_ID, mismo_ms
    )
    assert id_del_documento(SENSOR_ID, base) != id_del_documento(
        SENSOR_ID, otro_ms
    )
    assert id_del_documento(SENSOR_ID, base) != id_del_documento(
        OTRO_SENSOR, base
    )


def test_el_id_no_cambia_con_la_zona_horaria_de_la_lectura():
    en_utc = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
    en_mexico = en_utc.astimezone(timezone_de_mexico())

    assert id_del_documento(SENSOR_ID, en_utc) == id_del_documento(
        SENSOR_ID, en_mexico
    )


def timezone_de_mexico():
    from datetime import timezone

    return timezone(timedelta(hours=-6))


def test_lo_que_se_lee_es_igual_a_lo_que_se_guardo_aun_con_microsegundos(
    repo,
):
    con_micro = AHORA - MINUTO + timedelta(microseconds=987_654)
    lectura = hacer_lectura_humedad(timestamp=con_micro)

    repo.guardar_lectura(lectura)

    (leida,) = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)
    assert leida.timestamp == con_micro.replace(microsecond=987_000)
    assert leida.humedad_suelo_pct == lectura.humedad_suelo_pct


# --- guardar: fallas ---------------------------------------------------------


def test_un_nodo_caido_se_reintenta_y_la_segunda_funciona(
    repo, controlador, pausas
):
    coleccion(controlador, 2).fallas.extend([ServerSelectionTimeoutError()])
    nodos_coleccion = coleccion(controlador, 2)

    assert repo.guardar_lectura(hacer_lectura_humedad()) is True

    assert nodos_coleccion.inserciones == 2
    assert len(nodos_coleccion.documentos) == 1
    assert pausas == [mongo.SEGUNDOS_ENTRE_INTENTOS]


def test_si_sigue_caido_se_pierde_la_lectura_tras_los_intentos(
    repo, controlador, pausas
):
    colec = coleccion(controlador, 2)
    colec.fallas.extend([ConnectionFailure()] * 10)

    with pytest.raises(LecturaNoGuardada) as error:
        repo.guardar_lectura(hacer_lectura_humedad())

    assert colec.inserciones == mongo.INTENTOS_AL_GUARDAR == 3
    assert error.value.intentos == 3
    assert error.value.sensor_id == SENSOR_ID
    assert colec.documentos == []
    # Se espera entre intentos, no después del último.
    assert pausas == [mongo.SEGUNDOS_ENTRE_INTENTOS] * 2


def test_un_nodo_caido_no_afecta_a_los_de_otras_regiones(repo, controlador):
    coleccion(controlador, 2).fallas.extend([ConnectionFailure()] * 10)

    with pytest.raises(LecturaNoGuardada):
        repo.guardar_lectura(hacer_lectura_humedad(region_id=2))
    assert repo.guardar_lectura(hacer_lectura_humedad(region_id=1)) is True


def test_si_la_primera_escritura_si_llego_el_reintento_no_la_repite(
    repo, controlador
):
    """El servidor guardó la lectura pero la respuesta se perdió: el
    reintento choca con el mismo ``_id`` y se toma como «ya estaba»."""
    colec = coleccion(controlador, 2)
    lectura = hacer_lectura_humedad()
    repo.guardar_lectura(lectura)
    colec.fallas.extend([ConnectionFailure()])

    assert repo.guardar_lectura(lectura) is False

    assert len(colec.documentos) == 1


def test_un_error_que_no_es_de_conexion_no_se_reintenta(
    repo, controlador, pausas, caplog
):
    colec = coleccion(controlador, 2)
    colec.fallas.extend([OperationFailure("not authorized: secreto-interno")])

    with pytest.raises(ErrorDeBaseDeDatos) as error:
        with caplog.at_level(logging.INFO, logger="plantas.datos.mongo"):
            repo.guardar_lectura(hacer_lectura_humedad())

    assert colec.inserciones == 1
    assert pausas == []
    assert "secreto-interno" not in str(error.value)
    assert "secreto-interno" not in caplog.text
    assert "OperationFailure" in caplog.text


def test_los_reintentos_se_anotan_sin_datos_de_la_lectura(
    repo, controlador, caplog
):
    coleccion(controlador, 2).fallas.extend([ConnectionFailure()] * 10)

    with caplog.at_level(logging.INFO, logger="plantas.datos.mongo"):
        with pytest.raises(LecturaNoGuardada):
            repo.guardar_lectura(hacer_lectura_humedad(humedad_suelo_pct=77.7))

    assert caplog.text.count("no respondió al guardar") == 3
    assert "77.7" not in caplog.text
    assert str(SENSOR_ID) not in caplog.text


# --- leer: Q8 (últimas de un sensor) -----------------------------------------


def guardar_varias(repo, cuantas=5, **cambios):
    for i in range(cuantas):
        repo.guardar_lectura(
            hacer_lectura_humedad(
                timestamp=AHORA - (i + 1) * MINUTO,
                humedad_suelo_pct=10 + i,
                **cambios,
            )
        )


def test_las_ultimas_de_un_sensor_van_de_la_mas_nueva_a_la_mas_vieja(repo):
    guardar_varias(repo)

    lecturas = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert [m.timestamp for m in lecturas] == [
        AHORA - n * MINUTO for n in (1, 2, 3, 4, 5)
    ]
    assert all(isinstance(m, LecturaHumedad) for m in lecturas)
    assert lecturas[0].humedad_suelo_pct == 10


def test_el_limite_recorta_y_deja_las_mas_nuevas(repo):
    guardar_varias(repo)

    lecturas = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID, limite=2)

    assert [m.timestamp for m in lecturas] == [
        AHORA - MINUTO,
        AHORA - 2 * MINUTO,
    ]


def test_solo_salen_las_lecturas_de_ese_sensor(repo):
    guardar_varias(repo, 2)
    repo.guardar_lectura(hacer_lectura_humedad(sensor_id=OTRO_SENSOR))

    lecturas = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert {m.sensor_id for m in lecturas} == {SENSOR_ID}
    assert len(lecturas) == 2


def test_se_aceptan_los_dos_tipos_al_leer(repo):
    repo.guardar_lectura(hacer_lectura_ambiente())

    (lectura,) = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert lectura.tipo == "ambiente"
    assert lectura.temperatura_c == 22.5


def test_otra_region_no_ve_las_lecturas_de_esta(repo):
    guardar_varias(repo, 2)

    assert repo.ultimas_lecturas_de_sensor(1, SENSOR_ID) == []
    assert repo.ultimas_lecturas_de_sensor(3, SENSOR_ID) == []


def test_sin_lecturas_regresa_una_lista_vacia(repo):
    assert repo.ultimas_lecturas_de_sensor(2, SENSOR_ID) == []


@pytest.mark.parametrize("limite", [0, -1, 1001, 10**9, True, 5.0, "5", None])
def test_un_limite_invalido_se_rechaza_sin_consultar(
    repo, controlador, limite
):
    with pytest.raises(ValorFueraDeRango):
        repo.ultimas_lecturas_de_sensor(2, SENSOR_ID, limite=limite)

    assert coleccion(controlador, 2).consultas == []


def test_el_limite_maximo_y_el_minimo_se_aceptan(repo):
    repo.ultimas_lecturas_de_sensor(2, SENSOR_ID, limite=1)
    repo.ultimas_lecturas_de_sensor(2, SENSOR_ID, limite=1000)


# --- leer: Q9 (una planta en un rango) ---------------------------------------


def test_el_rango_incluye_desde_y_excluye_hasta(repo):
    guardar_varias(repo)  # AHORA-1 min ... AHORA-5 min

    lecturas = repo.lecturas_de_planta(
        2, PLANTA_ID, AHORA - 4 * MINUTO, AHORA - MINUTO
    )

    assert [m.timestamp for m in lecturas] == [
        AHORA - 4 * MINUTO,
        AHORA - 3 * MINUTO,
        AHORA - 2 * MINUTO,
    ]


def test_las_de_una_planta_van_de_la_mas_vieja_a_la_mas_nueva(repo):
    guardar_varias(repo)

    lecturas = repo.lecturas_de_planta(
        2, PLANTA_ID, AHORA - timedelta(hours=1), AHORA
    )

    momentos = [m.timestamp for m in lecturas]
    assert momentos == sorted(momentos)
    assert len(momentos) == 5


def test_si_hay_mas_que_el_limite_quedan_las_mas_recientes_en_orden(repo):
    guardar_varias(repo)

    lecturas = repo.lecturas_de_planta(
        2, PLANTA_ID, AHORA - timedelta(hours=1), AHORA, limite=2
    )

    assert [m.timestamp for m in lecturas] == [
        AHORA - 2 * MINUTO,
        AHORA - MINUTO,
    ]


def test_solo_salen_lecturas_de_esa_planta(repo):
    guardar_varias(repo, 2)
    repo.guardar_lectura(
        hacer_lectura_humedad(planta_id=OTRA_PLANTA, sensor_id=OTRO_SENSOR)
    )

    lecturas = repo.lecturas_de_planta(
        2, PLANTA_ID, AHORA - timedelta(hours=1), AHORA
    )

    assert {m.planta_id for m in lecturas} == {PLANTA_ID}


def test_las_fechas_aceptan_cualquier_zona_horaria(repo):
    guardar_varias(repo, 2)
    zona = timezone_de_mexico()

    lecturas = repo.lecturas_de_planta(
        2,
        PLANTA_ID,
        (AHORA - timedelta(hours=1)).astimezone(zona),
        AHORA.astimezone(zona),
    )

    assert len(lecturas) == 2


@pytest.mark.parametrize(
    ("desde", "hasta"),
    [
        (datetime(2026, 11, 27, 12), AHORA),  # desde sin zona
        (
            AHORA - timedelta(hours=1),
            datetime(2026, 11, 27, 12),
        ),  # hasta sin zona
    ],
)
def test_una_fecha_sin_zona_horaria_se_rechaza(repo, desde, hasta):
    with pytest.raises(FechaInvalida) as error:
        repo.lecturas_de_planta(2, PLANTA_ID, desde, hasta)

    assert "zona horaria" in str(error.value)


@pytest.mark.parametrize(
    "malo", ["2026-11-27", 5, None, {"$gt": ""}, AHORA.date()]
)
def test_algo_que_no_es_una_fecha_se_rechaza(repo, controlador, malo):
    with pytest.raises(TipoDeDatoInvalido):
        repo.lecturas_de_planta(2, PLANTA_ID, malo, AHORA)
    with pytest.raises(TipoDeDatoInvalido):
        repo.lecturas_de_planta(2, PLANTA_ID, AHORA - MINUTO, malo)

    assert coleccion(controlador, 2).consultas == []


def test_hasta_debe_ser_posterior_a_desde(repo):
    with pytest.raises(FechaInvalida):
        repo.lecturas_de_planta(2, PLANTA_ID, AHORA, AHORA)
    with pytest.raises(FechaInvalida):
        repo.lecturas_de_planta(2, PLANTA_ID, AHORA, AHORA - MINUTO)


def test_un_rango_de_31_dias_o_mas_se_rechaza_y_30_se_acepta(repo):
    repo.lecturas_de_planta(2, PLANTA_ID, AHORA - timedelta(days=30), AHORA)

    with pytest.raises(FechaInvalida):
        repo.lecturas_de_planta(
            2, PLANTA_ID, AHORA - timedelta(days=31), AHORA
        )


# --- leer: fallas y datos dañados --------------------------------------------


def test_al_leer_se_reintenta_una_vez(repo, controlador, pausas):
    guardar_varias(repo, 1)
    coleccion(controlador, 2).fallas.extend([ServerSelectionTimeoutError()])

    lecturas = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert len(lecturas) == 1
    assert pausas == [mongo.SEGUNDOS_ENTRE_INTENTOS]


def test_si_el_nodo_sigue_caido_al_leer_dice_que_no_esta_disponible(
    repo, controlador, pausas
):
    colec = coleccion(controlador, 2)
    colec.fallas.extend([ConnectionFailure()] * 10)

    with pytest.raises(NodoNoDisponible) as error:
        repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert error.value.region_id == 2
    assert error.value.servicio == "MongoDB"
    assert len(colec.consultas) == mongo.INTENTOS_AL_LEER == 2
    assert pausas == [mongo.SEGUNDOS_ENTRE_INTENTOS]


def test_otro_error_de_mongodb_al_leer_no_se_reintenta_ni_se_filtra(
    repo, controlador, pausas
):
    colec = coleccion(controlador, 2)
    colec.fallas.extend([OperationFailure("detalle-interno")])

    with pytest.raises(ErrorDeBaseDeDatos) as error:
        repo.lecturas_de_planta(2, PLANTA_ID, AHORA - MINUTO, AHORA)

    assert len(colec.consultas) == 1
    assert pausas == []
    assert "detalle-interno" not in str(error.value)


def test_un_documento_danado_se_omite_y_se_anota(repo, controlador, caplog):
    guardar_varias(repo, 2)
    colec = coleccion(controlador, 2)
    colec.documentos.append(
        {
            "_id": "dañado-1",
            "sensor_id": str(SENSOR_ID),
            "planta_id": str(PLANTA_ID),
            "region_id": 2,
            "tipo": "humedad",
            "timestamp": AHORA - 10 * MINUTO,
            "humedad_suelo_pct": 500,  # fuera de rango
        }
    )
    colec.documentos.append(
        {
            "_id": "dañado-2",
            "sensor_id": str(SENSOR_ID),
            "planta_id": str(PLANTA_ID),
            "region_id": 2,
            "tipo": "volcan",
            "timestamp": AHORA - 11 * MINUTO,
        }
    )

    with caplog.at_level(logging.WARNING, logger="plantas.datos.mongo"):
        lecturas = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert len(lecturas) == 2
    assert "Se omitieron 2 documentos" in caplog.text
    assert "500" not in caplog.text


def test_si_todo_esta_bien_no_se_anota_nada(repo, caplog):
    guardar_varias(repo, 2)

    with caplog.at_level(logging.INFO, logger="plantas.datos.mongo"):
        repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert caplog.text == ""


def test_una_fecha_sin_zona_que_regrese_el_servidor_se_toma_como_utc(
    repo, controlador
):
    colec = coleccion(controlador, 2)
    colec.documentos.append(
        {
            "_id": "x",
            "sensor_id": str(SENSOR_ID),
            "planta_id": str(PLANTA_ID),
            "region_id": 2,
            "tipo": "humedad",
            "timestamp": datetime(2026, 11, 27, 11, 0),  # sin zona
            "humedad_suelo_pct": 40,
        }
    )

    (lectura,) = repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)

    assert lectura.timestamp == datetime(2026, 11, 27, 11, 0, tzinfo=UTC)


# --- el cliente no puede meter operadores ni cambiar de región ---------------


@pytest.mark.parametrize(
    "malo",
    [{"$ne": ""}, {"$gt": ""}, "' || 1==1", "no-es-uuid", "", None, 5, ["a"]],
)
def test_un_id_que_no_es_uuid_no_llega_a_mongodb(repo, controlador, malo):
    with pytest.raises(TipoDeDatoInvalido):
        repo.ultimas_lecturas_de_sensor(2, malo)
    with pytest.raises(TipoDeDatoInvalido):
        repo.lecturas_de_planta(2, malo, AHORA - MINUTO, AHORA)

    assert coleccion(controlador, 2).consultas == []


@pytest.mark.parametrize("region", [0, 4, -1, None, 2.5, True])
def test_una_region_invalida_no_llega_a_ningun_nodo(repo, controlador, region):
    with pytest.raises((ValorFueraDeRango, TipoDeDatoInvalido)):
        repo.ultimas_lecturas_de_sensor(region, SENSOR_ID)

    assert controlador.clientes == []


def test_los_filtros_son_solo_texto_y_los_rangos_de_fechas(repo, controlador):
    repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)
    repo.lecturas_de_planta(2, PLANTA_ID, AHORA - MINUTO, AHORA)

    q8, q9 = coleccion(controlador, 2).consultas
    assert q8 == {"sensor_id": str(SENSOR_ID)}
    assert q9 == {
        "planta_id": str(PLANTA_ID),
        "timestamp": {"$gte": AHORA - MINUTO, "$lt": AHORA},
    }


# --- los índices que A15 debe crear ------------------------------------------


def _cubre(indice, campos_de_igualdad, campo_de_orden):
    """¿El índice sirve para filtrar por igualdad en esos campos y ordenar
    por ese otro? (Primero los de igualdad, luego el de orden.)"""
    nombres = [campo for campo, _ in indice]
    return nombres == [*campos_de_igualdad, campo_de_orden]


def test_las_consultas_usan_los_indices_declarados_para_a15(repo, controlador):
    repo.ultimas_lecturas_de_sensor(2, SENSOR_ID)
    repo.lecturas_de_planta(2, PLANTA_ID, AHORA - MINUTO, AHORA)

    assert any(_cubre(i, ["sensor_id"], "timestamp") for i in INDICES)
    assert any(_cubre(i, ["planta_id"], "timestamp") for i in INDICES)
    q8, q9 = coleccion(controlador, 2).consultas
    assert set(q8) == {"sensor_id"}
    assert set(q9) == {"planta_id", "timestamp"}


def test_el_orden_de_los_indices_permite_leer_en_los_dos_sentidos():
    assert (("sensor_id", 1), ("timestamp", -1)) in INDICES
    assert (("planta_id", 1), ("timestamp", 1)) in INDICES
