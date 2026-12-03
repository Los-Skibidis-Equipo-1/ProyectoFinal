"""Pruebas de plantas.datos.repositorio con un cursor de mentira.

Revisan qué SQL y qué parámetros se mandan (en qué orden, con qué tipo) y
cómo se convierten las filas en objetos del dominio. Que el SQL funcione de
verdad lo comprueba tests/datos/test_integracion_postgres.py.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from plantas.datos import repositorio as repo
from plantas.dominio.cuidado import Cuidado
from plantas.dominio.excepciones import (
    AlertaNoEncontrada,
    ErrorDeValidacion,
    PlantaInactiva,
    PlantaNoEncontrada,
    UsuarioNoEncontrado,
)
from tests.datos.falsos import ConexionFalsa
from tests.fabricas import (
    CUIDADO_ID,
    HASH_DE_MENTIRA,
    PLANTA_ID,
    USUARIO_ID,
    hacer_planta,
    hacer_usuario,
)

HMAC = "a" * 64
AHORA = datetime.now(UTC)


def cursor_con(*resultados, conteos=()):
    return ConexionFalsa(resultados=resultados, conteos=conteos).cursor()


def ultimo(cursor):
    return cursor.conexion.eventos[-1]


# --- usuarios ---------------------------------------------------------------


def test_insertar_usuario_manda_todos_sus_campos_en_orden():
    cursor = cursor_con()
    usuario = hacer_usuario(rol="admin", activo=False)
    repo.insertar_usuario(cursor, usuario)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_INSERTAR_USUARIO,
        (
            2,
            USUARIO_ID,
            "Ana",
            "López Pérez",
            "ana@example.com",
            HASH_DE_MENTIRA,
            "admin",
            1,
            False,
        ),
    )


def fila_de_usuario(**cambios):
    datos = {
        "region": 2,
        "usuario": USUARIO_ID,
        "nombre": "Ana",
        "apellidos": "López",
        "correo": "ana@example.com",
        "hash": HASH_DE_MENTIRA,
        "rol": "usuario",
        "estado": 1,
        "activo": True,
    }
    datos.update(cambios)
    return tuple(datos.values())


def test_buscar_por_correo_normaliza_el_correo_y_arma_el_usuario():
    cursor = cursor_con([fila_de_usuario()])
    usuario = repo.buscar_usuario_por_correo(cursor, 2, "  ANA@Example.COM ")
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_BUSCAR_USUARIO_POR_CORREO,
        (2, "ana@example.com"),
    )
    assert usuario.usuario_id == USUARIO_ID
    assert usuario.correo == "ana@example.com"
    assert usuario.password_hash == HASH_DE_MENTIRA
    assert usuario.region_id == 2
    assert usuario.activo is True


def test_buscar_por_correo_sin_resultado_regresa_none():
    assert repo.buscar_usuario_por_correo(cursor_con(), 1, "a@b.co") is None


def test_buscar_por_correo_rechaza_un_correo_malo_sin_consultar():
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.buscar_usuario_por_correo(cursor, 1, "no-es-correo")
    with pytest.raises(ErrorDeValidacion):
        repo.buscar_usuario_por_correo(cursor, 9, "a@b.co")
    assert cursor.conexion.eventos == [("cursor",)]


def test_obtener_usuario_filtra_por_region_y_id():
    cursor = cursor_con([fila_de_usuario(rol="admin", activo=False)])
    usuario = repo.obtener_usuario(cursor, 2, str(USUARIO_ID))
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_OBTENER_USUARIO,
        (2, USUARIO_ID),
    )
    assert usuario.es_admin is True
    assert usuario.activo is False


def test_obtener_usuario_inexistente_regresa_none():
    assert repo.obtener_usuario(cursor_con(), 1, uuid4()) is None


def test_obtener_usuario_rechaza_un_id_que_no_es_uuid():
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.obtener_usuario(cursor, 1, "1 OR 1=1")
    assert cursor.conexion.sqls == []


@pytest.mark.parametrize(("conteo", "esperado"), [(1, True), (0, False)])
def test_borrar_usuario_dice_si_habia_algo_que_borrar(conteo, esperado):
    cursor = cursor_con(conteos=[conteo])
    assert repo.borrar_usuario(cursor, 3, USUARIO_ID) is esperado
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_BORRAR_USUARIO,
        (3, USUARIO_ID),
    )


# --- directorio ---


def test_reservar_correo_guarda_el_hmac_la_region_y_el_usuario():
    cursor = cursor_con()
    repo.reservar_correo(cursor, HMAC, 2, str(USUARIO_ID))
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_RESERVAR_CORREO,
        (HMAC, 2, USUARIO_ID),
    )


def test_ubicar_usuario_regresa_region_y_usuario():
    cursor = cursor_con([(2, str(USUARIO_ID))])
    assert repo.ubicar_usuario(cursor, HMAC) == (2, USUARIO_ID)
    assert ultimo(cursor) == ("execute", repo.SQL_UBICAR_USUARIO, (HMAC,))


def test_ubicar_usuario_de_un_correo_desconocido_regresa_none():
    assert repo.ubicar_usuario(cursor_con(), HMAC) is None


@pytest.mark.parametrize(("conteo", "esperado"), [(1, True), (0, False)])
def test_liberar_correo_exige_el_hmac_y_el_dueno(conteo, esperado):
    cursor = cursor_con(conteos=[conteo])
    assert repo.liberar_correo(cursor, HMAC, USUARIO_ID) is esperado
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_LIBERAR_CORREO,
        (HMAC, USUARIO_ID),
    )


# --- plantas ---


def fila_de_planta(**cambios):
    datos = {
        "region": 2,
        "planta": PLANTA_ID,
        "usuario": USUARIO_ID,
        "especie": 7,
        "apodo": "Fiona",
        "espacio": "casa",
        "ubicacion": "Ventana",
        "adquirida": date(2026, 1, 5),
        "estatus": "activa",
        "humedad": Decimal("45.50"),
        "lectura": AHORA - timedelta(hours=1),
        "sensor": True,
    }
    datos.update(cambios)
    return tuple(datos.values())


def test_insertar_planta_manda_todos_sus_campos_en_orden():
    cursor = cursor_con()
    planta = hacer_planta(
        especie_id=7,
        ubicacion_descripcion="Ventana",
        fecha_adquisicion=date(2026, 1, 5),
        humedad_actual=40.0,
        fecha_ultima_lectura=datetime(2026, 11, 27, 11, 0, tzinfo=UTC),
    )
    repo.insertar_planta(cursor, planta)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_INSERTAR_PLANTA,
        (
            2,
            PLANTA_ID,
            USUARIO_ID,
            7,
            "Fiona",
            "casa",
            "Ventana",
            date(2026, 1, 5),
            "activa",
            40.0,
            datetime(2026, 11, 27, 11, 0, tzinfo=UTC),
        ),
    )


def test_la_planta_se_arma_desde_la_fila_con_decimal_y_sensor():
    cursor = cursor_con([fila_de_planta()])
    planta = repo.obtener_planta(cursor, 2, PLANTA_ID)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_OBTENER_PLANTA,
        (2, PLANTA_ID),
    )
    assert planta.planta_id == PLANTA_ID
    assert planta.usuario_id == USUARIO_ID
    assert planta.especie_id == 7
    assert planta.apodo == "Fiona"
    assert planta.tipo_espacio == "casa"
    assert planta.ubicacion_descripcion == "Ventana"
    assert planta.fecha_adquisicion == date(2026, 1, 5)
    assert planta.estatus == "activa"
    assert planta.humedad_actual == 45.5
    assert isinstance(planta.humedad_actual, float)
    assert planta.tiene_sensor_humedad is True


def test_una_planta_sin_lectura_ni_sensor_ni_fecha():
    fila = fila_de_planta(
        humedad=None,
        lectura=None,
        sensor=False,
        adquirida=None,
        ubicacion=None,
    )
    planta = repo.obtener_planta(cursor_con([fila]), 2, PLANTA_ID)
    assert planta.humedad_actual is None
    assert planta.fecha_ultima_lectura is None
    assert planta.tiene_sensor_humedad is False
    assert planta.fecha_adquisicion is None
    assert planta.ubicacion_descripcion is None


def test_una_fecha_con_hora_se_recorta_a_fecha():
    fila = fila_de_planta(adquirida=datetime(2026, 1, 5, 0, 0))
    planta = repo.obtener_planta(cursor_con([fila]), 2, PLANTA_ID)
    assert planta.fecha_adquisicion == date(2026, 1, 5)


def test_obtener_planta_inexistente_regresa_none():
    assert repo.obtener_planta(cursor_con(), 1, uuid4()) is None


def test_obtener_planta_de_un_usuario_agrega_su_filtro():
    cursor = cursor_con([fila_de_planta()])
    repo.obtener_planta(cursor, 2, PLANTA_ID, usuario_id=str(USUARIO_ID))
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_OBTENER_PLANTA_DE_USUARIO,
        (2, PLANTA_ID, USUARIO_ID),
    )


def test_obtener_planta_valida_los_ids_antes_de_consultar():
    cursor = cursor_con()
    for malo in ({"planta_id": "x"}, {"usuario_id": "x"}):
        argumentos = {"planta_id": PLANTA_ID, **malo}
        planta = argumentos.pop("planta_id")
        with pytest.raises(ErrorDeValidacion):
            repo.obtener_planta(cursor, 2, planta, **argumentos)
    with pytest.raises(ErrorDeValidacion):
        repo.obtener_planta(cursor, 2, "x")
    assert cursor.conexion.sqls == []


def test_listar_plantas_regresa_las_de_la_persona_en_orden():
    otra = uuid4()
    cursor = cursor_con(
        [fila_de_planta(apodo="Ana"), fila_de_planta(planta=otra, apodo="Zoe")]
    )
    plantas = repo.listar_plantas(cursor, 2, USUARIO_ID)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_LISTAR_PLANTAS_DE_USUARIO,
        (2, USUARIO_ID),
    )
    assert [p.apodo for p in plantas] == ["Ana", "Zoe"]
    assert plantas[1].planta_id == otra


def test_listar_plantas_sin_resultados_es_una_lista_vacia():
    assert repo.listar_plantas(cursor_con(), 2, USUARIO_ID) == []


def test_cambiar_estatus_valida_y_actualiza():
    cursor = cursor_con(conteos=[1])
    planta = hacer_planta()
    repo.cambiar_estatus_planta(cursor, planta, "regalada")
    assert planta.estatus == "regalada"
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_CAMBIAR_ESTATUS_PLANTA,
        ("regalada", 2, PLANTA_ID),
    )


def test_un_estatus_invalido_no_toca_la_base_ni_la_planta():
    cursor = cursor_con()
    planta = hacer_planta()
    with pytest.raises(ErrorDeValidacion):
        repo.cambiar_estatus_planta(cursor, planta, "volando")
    assert planta.estatus == "activa"
    assert cursor.conexion.sqls == []


def test_cambiar_el_estatus_de_una_planta_que_ya_no_existe_avisa():
    cursor = cursor_con(conteos=[0])
    with pytest.raises(PlantaNoEncontrada):
        repo.cambiar_estatus_planta(cursor, hacer_planta(), "fallecida")


# --- cuidados ---


def un_riego(**cambios):
    datos = {
        "region_id": 2,
        "planta_id": PLANTA_ID,
        "cantidad_ml": 250,
        "notas": "Agua de lluvia",
        "fecha_hora": AHORA - timedelta(minutes=2),
    }
    datos.update(cambios)
    return Cuidado.riego(**datos)


def test_un_riego_bloquea_la_planta_y_llama_al_procedimiento():
    nuevo = uuid4()
    riego = un_riego()
    cursor = cursor_con([("activa",)], [(str(nuevo),)])
    assert repo.registrar_cuidado(cursor, riego) == nuevo
    assert cursor.conexion.eventos[1:] == [
        ("execute", repo.SQL_BLOQUEAR_PLANTA, (2, PLANTA_ID)),
        (
            "execute",
            repo.SQL_REGISTRAR_RIEGO,
            (2, PLANTA_ID, 250, "Agua de lluvia", riego.fecha_hora),
        ),
    ]


def test_un_cuidado_que_no_es_riego_se_inserta_con_su_id():
    poda = Cuidado(
        region_id=2,
        planta_id=PLANTA_ID,
        tipo="poda",
        cuidado_id=CUIDADO_ID,
        fecha_hora=AHORA - timedelta(minutes=2),
        notas="Hojas secas",
    )
    cursor = cursor_con([("activa",)])
    assert repo.registrar_cuidado(cursor, poda) == CUIDADO_ID
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_INSERTAR_CUIDADO,
        (
            2,
            CUIDADO_ID,
            PLANTA_ID,
            "poda",
            poda.fecha_hora,
            None,
            "Hojas secas",
        ),
    )


def test_cuidar_una_planta_que_no_existe_no_inserta_nada():
    cursor = cursor_con([])
    with pytest.raises(PlantaNoEncontrada) as error:
        repo.registrar_cuidado(cursor, un_riego())
    assert (error.value.planta_id, error.value.region_id) == (PLANTA_ID, 2)
    assert cursor.conexion.sqls == [repo.SQL_BLOQUEAR_PLANTA]


@pytest.mark.parametrize("estatus", ["fallecida", "regalada"])
def test_cuidar_una_planta_inactiva_no_inserta_nada(estatus):
    cursor = cursor_con([(estatus,)])
    with pytest.raises(PlantaInactiva) as error:
        repo.registrar_cuidado(cursor, un_riego())
    assert error.value.estatus == estatus
    assert cursor.conexion.sqls == [repo.SQL_BLOQUEAR_PLANTA]


def fila_de_cuidado(**cambios):
    datos = {
        "region": 2,
        "cuidado": CUIDADO_ID,
        "planta": PLANTA_ID,
        "tipo": "riego",
        "fecha": AHORA - timedelta(days=1),
        "cantidad": 300,
        "notas": "Con cuidado",
    }
    datos.update(cambios)
    return tuple(datos.values())


def test_listar_cuidados_arma_los_objetos_y_acota_el_limite():
    cursor = cursor_con(
        [fila_de_cuidado(), fila_de_cuidado(tipo="poda", cantidad=None)]
    )
    cuidados = repo.listar_cuidados(cursor, 2, PLANTA_ID, limite=10_000)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_LISTAR_CUIDADOS,
        (2, PLANTA_ID, repo.LIMITE_DE_CUIDADOS),
    )
    assert [c.tipo for c in cuidados] == ["riego", "poda"]
    assert cuidados[0].cantidad_ml == 300
    assert cuidados[0].notas == "Con cuidado"
    assert cuidados[1].cantidad_ml is None
    assert cuidados[0].cuidado_id == CUIDADO_ID


def test_el_limite_pedido_se_respeta_si_es_menor_al_maximo():
    cursor = cursor_con()
    repo.listar_cuidados(cursor, 2, PLANTA_ID, limite=5)
    assert ultimo(cursor)[2] == (2, PLANTA_ID, 5)


def test_el_limite_por_omision_es_el_maximo():
    cursor = cursor_con()
    repo.listar_cuidados(cursor, 2, PLANTA_ID)
    assert ultimo(cursor)[2][2] == repo.LIMITE_DE_CUIDADOS == 200


@pytest.mark.parametrize("limite", [0, -3, "x", None])
def test_un_limite_invalido_no_consulta(limite):
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.listar_cuidados(cursor, 2, PLANTA_ID, limite=limite)
    assert cursor.conexion.sqls == []


def test_todas_las_funciones_reciben_el_uuid_ya_validado():
    """Un id con otro formato se normaliza a UUID antes de mandarse."""
    cursor = cursor_con()
    repo.listar_cuidados(cursor, 2, str(PLANTA_ID).upper())
    assert isinstance(ultimo(cursor)[2][1], UUID)


# --- catálogos, recordatorio y alertas ---------------------------------------


def test_region_del_estado_pregunta_por_el_estado():
    cursor = cursor_con([(2,)])
    assert repo.region_del_estado(cursor, 11) == 2
    assert ultimo(cursor) == ("execute", repo.SQL_REGION_DEL_ESTADO, (11,))


def test_un_estado_que_no_existe_no_tiene_region():
    assert repo.region_del_estado(cursor_con(), 32) is None


@pytest.mark.parametrize("malo", [0, -1, 33, 99_999, "x", None])
def test_region_del_estado_rechaza_un_id_invalido_sin_consultar(malo):
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.region_del_estado(cursor, malo)
    assert cursor.conexion.sqls == []


def test_las_especies_se_arman_desde_las_filas_con_decimales():
    fila = (
        4,
        "Helecho",
        "Nephrolepis exaltata",
        Decimal("40.00"),
        Decimal("70.00"),
        3,
        "indirecta",
        Decimal("15.0"),
        Decimal("28.0"),
        None,
        "Fuente",
    )
    (especie,) = repo.listar_especies(cursor_con([fila]))
    assert especie.especie_id == 4
    assert especie.nombre_comun == "Helecho"
    assert especie.humedad_ideal_min == 40.0
    assert isinstance(especie.temp_max, float)
    assert especie.cuidados is None


def test_sin_especies_la_lista_esta_vacia():
    assert repo.listar_especies(cursor_con()) == []


def test_proximo_riego_manda_region_y_planta():
    cuando = AHORA + timedelta(days=2)
    cursor = cursor_con([(cuando,)])
    assert repo.proximo_riego(cursor, 2, str(PLANTA_ID)) == cuando
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_PROXIMO_RIEGO,
        (2, PLANTA_ID),
    )


def test_proximo_riego_de_una_planta_que_no_existe_es_none():
    assert repo.proximo_riego(cursor_con([(None,)]), 2, PLANTA_ID) is None
    assert repo.proximo_riego(cursor_con(), 2, PLANTA_ID) is None


def fila_de_alerta(**cambios):
    datos = {
        "region": 2,
        "alerta": uuid4(),
        "planta": PLANTA_ID,
        "tipo": "humedad_baja",
        "mensaje": "Fiona: humedad 20 %",
        "generada": AHORA - timedelta(hours=1),
        "estado": "pendiente",
        "atendida": None,
    }
    datos.update(cambios)
    return tuple(datos.values())


def test_listar_alertas_sin_filtro_trae_todas_las_de_la_persona():
    cursor = cursor_con([fila_de_alerta(), fila_de_alerta(estado="atendida")])
    alertas = repo.listar_alertas(cursor, 2, USUARIO_ID)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_LISTAR_ALERTAS_DE_USUARIO,
        (2, USUARIO_ID, repo.LIMITE_DE_ALERTAS),
    )
    assert [a.atendida for a in alertas] == [False, True]
    assert alertas[0].tipo == "humedad_baja"
    assert alertas[0].planta_id == PLANTA_ID


def test_listar_alertas_por_estado_usa_la_consulta_con_filtro():
    cursor = cursor_con()
    repo.listar_alertas(cursor, 2, USUARIO_ID, estado="pendiente", limite=5)
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_LISTAR_ALERTAS_DE_USUARIO_POR_ESTADO,
        (2, USUARIO_ID, "pendiente", 5),
    )


def test_el_limite_de_alertas_tiene_tope():
    cursor = cursor_con()
    repo.listar_alertas(cursor, 2, USUARIO_ID, limite=10**6)
    assert ultimo(cursor)[2][2] == repo.LIMITE_DE_ALERTAS


@pytest.mark.parametrize(
    "argumentos",
    [{"estado": "cerrada"}, {"estado": ""}, {"limite": 0}, {"limite": "x"}],
)
def test_listar_alertas_rechaza_filtros_invalidos_sin_consultar(argumentos):
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.listar_alertas(cursor, 2, USUARIO_ID, **argumentos)
    assert cursor.conexion.sqls == []


def test_atender_una_alerta_manda_region_alerta_y_dueno():
    cursor = cursor_con(conteos=[1])
    alerta = uuid4()
    repo.atender_alerta(cursor, 2, str(alerta), str(USUARIO_ID))
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_ATENDER_ALERTA,
        (2, alerta, USUARIO_ID),
    )


def test_atender_una_alerta_que_no_se_encuentra_avisa():
    with pytest.raises(AlertaNoEncontrada):
        repo.atender_alerta(cursor_con(conteos=[0]), 2, uuid4(), USUARIO_ID)


def test_atender_valida_los_ids_antes_de_consultar():
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.atender_alerta(cursor, 2, "x", USUARIO_ID)
    with pytest.raises(ErrorDeValidacion):
        repo.atender_alerta(cursor, 2, uuid4(), "x")
    assert cursor.conexion.sqls == []


# --- administración de usuarios --------------------------------------------


def _fila_de_usuario(**cambios):
    usuario = hacer_usuario(**cambios)
    return (
        usuario.region_id,
        usuario.usuario_id,
        usuario.nombre,
        usuario.apellidos,
        usuario.correo,
        usuario.password_hash,
        usuario.rol,
        usuario.estado_id,
        usuario.activo,
    )


def test_listar_usuarios_filtra_por_region_y_acota_el_resultado():
    cursor = cursor_con([_fila_de_usuario(), _fila_de_usuario(rol="admin")])

    usuarios = repo.listar_usuarios(cursor, 2, 10)

    assert [u.rol for u in usuarios] == ["usuario", "admin"]
    assert ultimo(cursor) == ("execute", repo.SQL_LISTAR_USUARIOS, (2, 10))


def test_listar_usuarios_nunca_pide_mas_del_tope():
    cursor = cursor_con([])
    repo.listar_usuarios(cursor, 2, 1_000_000)
    assert ultimo(cursor)[2] == (2, repo.LIMITE_DE_USUARIOS)


@pytest.mark.parametrize("limite", [0, -1, True])
def test_listar_usuarios_valida_el_limite(limite):
    cursor = cursor_con([])
    with pytest.raises(ErrorDeValidacion):
        repo.listar_usuarios(cursor, 2, limite)
    assert cursor.conexion.sqls == []


@pytest.mark.parametrize("activo", [False, True])
def test_cambiar_activo_manda_el_valor_la_region_y_el_usuario(activo):
    cursor = cursor_con(conteos=[1])

    repo.cambiar_activo_usuario(cursor, 2, str(USUARIO_ID), activo)

    assert ultimo(cursor) == (
        "execute",
        repo.SQL_CAMBIAR_ACTIVO_USUARIO,
        (activo, 2, USUARIO_ID),
    )


def test_cambiar_activo_de_un_usuario_que_no_existe_avisa():
    with pytest.raises(UsuarioNoEncontrado):
        repo.cambiar_activo_usuario(
            cursor_con(conteos=[0]), 2, USUARIO_ID, False
        )


@pytest.mark.parametrize(
    "region, usuario, activo",
    [
        (2, "x", True),
        (9, USUARIO_ID, True),
        (2, USUARIO_ID, "no"),
        (2, USUARIO_ID, 1),
    ],
)
def test_cambiar_activo_valida_todo_antes_de_consultar(
    region, usuario, activo
):
    cursor = cursor_con()
    with pytest.raises(ErrorDeValidacion):
        repo.cambiar_activo_usuario(cursor, region, usuario, activo)
    assert cursor.conexion.sqls == []


# --- ingesta de lecturas (B15) -----------------------------------------------


def test_obtener_sensor_para_ingesta_arma_el_resultado_con_su_planta():
    cursor = cursor_con([(PLANTA_ID, "humedad", True, USUARIO_ID, "activa")])

    sensor = repo.obtener_sensor_para_ingesta(cursor, 2, UUID(int=5))

    assert ultimo(cursor) == (
        "execute",
        repo.SQL_OBTENER_SENSOR_PARA_INGESTA,
        (2, UUID(int=5)),
    )
    assert sensor == repo.SensorParaIngesta(
        PLANTA_ID, "humedad", True, USUARIO_ID, "activa"
    )


def test_un_sensor_que_no_existe_regresa_none():
    assert (
        repo.obtener_sensor_para_ingesta(cursor_con(), 2, UUID(int=5)) is None
    )


def test_el_sensor_se_valida_antes_de_consultar():
    cursor = cursor_con()

    with pytest.raises(ErrorDeValidacion):
        repo.obtener_sensor_para_ingesta(cursor, 2, "no-es-uuid")
    with pytest.raises(ErrorDeValidacion):
        repo.obtener_sensor_para_ingesta(cursor, 9, UUID(int=5))

    assert not [e for e in cursor.conexion.eventos if e[0] == "execute"]


@pytest.mark.parametrize(("conteo", "esperado"), [(1, True), (0, False)])
def test_actualizar_humedad_dice_si_cambio_la_planta(conteo, esperado):
    cursor = cursor_con(conteos=[conteo])

    cambio = repo.actualizar_humedad_de_planta(
        cursor, 2, PLANTA_ID, 22.5, AHORA
    )

    assert cambio is esperado
    assert ultimo(cursor) == (
        "execute",
        repo.SQL_ACTUALIZAR_HUMEDAD_DE_PLANTA,
        (22.5, AHORA, 2, PLANTA_ID, AHORA),
    )


def test_actualizar_humedad_solo_toca_lecturas_mas_nuevas_de_plantas_activas():
    sql = repo.SQL_ACTUALIZAR_HUMEDAD_DE_PLANTA

    assert "estatus = 'activa'" in sql
    assert "fecha_ultima_lectura IS NULL OR fecha_ultima_lectura < %s" in sql
    # Solo cambia esas dos columnas: el trigger de alertas depende de ellas.
    assert sql.startswith(
        "UPDATE planta SET humedad_actual = %s, fecha_ultima_lectura = %s"
    )
    assert "INSERT" not in sql.upper()


def test_la_api_no_inserta_alertas_al_ingerir():
    for nombre in (
        "SQL_OBTENER_SENSOR_PARA_INGESTA",
        "SQL_ACTUALIZAR_HUMEDAD_DE_PLANTA",
    ):
        assert "alerta" not in getattr(repo, nombre).lower()


def test_actualizar_humedad_exige_fecha_con_zona_y_no_toca_la_base():
    cursor = cursor_con()

    with pytest.raises(ValueError):
        repo.actualizar_humedad_de_planta(
            cursor, 2, PLANTA_ID, 22.5, datetime(2026, 1, 1)
        )

    assert not [e for e in cursor.conexion.eventos if e[0] == "execute"]


def test_actualizar_humedad_valida_region_y_planta_antes_de_escribir():
    cursor = cursor_con()

    with pytest.raises(ErrorDeValidacion):
        repo.actualizar_humedad_de_planta(cursor, 9, PLANTA_ID, 22.5, AHORA)
    with pytest.raises(ErrorDeValidacion):
        repo.actualizar_humedad_de_planta(cursor, 2, "x", 22.5, AHORA)

    assert not [e for e in cursor.conexion.eventos if e[0] == "execute"]
