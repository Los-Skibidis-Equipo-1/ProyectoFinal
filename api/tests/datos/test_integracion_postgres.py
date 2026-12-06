"""Pruebas de integración de B9 contra un PostgreSQL de verdad.

Comprueban los criterios del issue #29 que solo se pueden ver con la base
real: que un error a medias deja las tablas intactas, que la auditoría
registra al usuario de la app y que PostgreSQL rechaza lo que sale de la
región del nodo. Si no hay base configurada se SALTAN (así corre el CI).

Cómo correrlas contra el laboratorio de A9 (PowerShell, desde ``api/``):

    $env:PLANTAS_PRUEBAS_PG = "1"
    $env:PLANTAS_PRUEBAS_REGION = "1"        # 1 = Norte, 2 = Centro, 3 = Sur
    $env:API_NODO_NORTE_HOST = "127.0.0.1"   # no "localhost" (130 s)
    $env:API_NODO_NORTE_PUERTO = "5441"      # Centro 5442, Sur 5443
    $env:PG_PASS_API = "<la de tu .env>"
    $env:PG_PASS_ADMIN = "<la de tu .env>"
    $env:ESCRITOR_GLOBALES = "norte"         # el mismo del laboratorio
    python -m pytest tests/datos/test_integracion_postgres.py -v

La cuenta ``plantas_api`` hace lo que haría la API; ``plantas_admin`` solo
prepara datos de prueba, lee ``auditoria`` y limpia al terminar. Las pruebas
del directorio de correos solo corren en el nodo escritor de las globales.
"""

import os
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from plantas.datos.postgres import (
    conectar,
    configuracion_nodo,
    region_del_escritor,
    transaccion,
)
from plantas.datos.repositorio import (
    atender_alerta,
    borrar_usuario,
    buscar_usuario_por_correo,
    cambiar_estatus_planta,
    insertar_planta,
    insertar_usuario,
    liberar_correo,
    listar_alertas,
    listar_cuidados,
    listar_especies,
    listar_plantas,
    obtener_planta,
    obtener_usuario,
    proximo_riego,
    region_del_estado,
    registrar_cuidado,
    reservar_correo,
    ubicar_usuario,
)
from plantas.dominio.cuidado import Cuidado
from plantas.dominio.excepciones import (
    AlertaNoEncontrada,
    CorreoYaRegistrado,
    DirectorioNoDisponible,
    ErrorDeBaseDeDatos,
    ErrorDeValidacion,
    NodoNoDisponible,
    PlantaInactiva,
    PlantaNoEncontrada,
)
from tests.fabricas import hacer_planta, hacer_usuario

pytestmark = pytest.mark.skipif(
    not os.environ.get("PLANTAS_PRUEBAS_PG"),
    reason="Define PLANTAS_PRUEBAS_PG para probar contra un PostgreSQL real",
)


@pytest.fixture(scope="module")
def psycopg():
    return pytest.importorskip("psycopg")


@pytest.fixture(scope="module")
def region():
    return int(os.environ.get("PLANTAS_PRUEBAS_REGION", "1"))


@pytest.fixture
def conexion(psycopg, region):
    """La conexión de la API (cuenta plantas_api), como en producción."""
    conexion = conectar(region)
    yield conexion
    conexion.close()


class Admin:
    """Conexión de plantas_admin para preparar datos, leer y limpiar."""

    def __init__(self, psycopg, region):
        config = configuracion_nodo(region)
        self.region = region
        self.conexion = psycopg.connect(
            host=config.host,
            port=config.puerto,
            dbname=config.base,
            user=os.environ.get("PG_USUARIO_ADMIN", "plantas_admin"),
            password=os.environ.get("PG_PASS_ADMIN", ""),
        )
        self.conexion.autocommit = True
        self.usuarios: list = []
        self.hmacs: list = []
        self.especies: list = []

    def consultar(self, sql, parametros=()):
        cursor = self.conexion.cursor()
        cursor.execute(sql, parametros)
        return cursor.fetchall()

    def ejecutar(self, sql):
        """Corre una sentencia que no devuelve filas (``SET``, por ejemplo)."""
        self.conexion.cursor().execute(sql)

    def contar(self, tabla, columna, valor):
        # tabla y columna son constantes de este archivo, no datos externos.
        sql = f"SELECT count(*) FROM {tabla} WHERE {columna} = %s"  # nosec B608
        return self.consultar(sql, (valor,))[0][0]

    def auditoria_de(self, *registros):
        marcas = ", ".join(["%s"] * len(registros))
        return self.consultar(
            "SELECT tabla, operacion, usuario_app FROM auditoria "
            f"WHERE registro_id IN ({marcas}) ORDER BY auditoria_id",  # nosec B608
            tuple(str(r) for r in registros),
        )

    def estado_id(self):
        return self.consultar(
            "SELECT estado_id FROM estado WHERE region_id = %s LIMIT 1",
            (self.region,),
        )[0][0]

    def crear_especie(self):
        nombre = f"Prueba B9 {uuid4().hex}"
        especie_id = self.consultar(
            "INSERT INTO especie (nombre_comun, nombre_cientifico, "
            "humedad_ideal_min, humedad_ideal_max, frecuencia_riego_dias, "
            "luz, temp_min, temp_max, fuente) VALUES "
            "('Prueba', %s, 40, 70, 3, 'indirecta', 15, 28, 'prueba B9') "
            "RETURNING especie_id",
            (nombre,),
        )[0][0]
        self.especies.append(especie_id)
        return especie_id

    def limpiar(self):
        for usuario_id in self.usuarios:
            self.consultar(
                "DELETE FROM usuario WHERE region_id = %s "
                "AND usuario_id = %s RETURNING 1",
                (self.region, usuario_id),
            )
        for hmac in self.hmacs:
            # Borrar del directorio espera a un suscriptor; si no hay,
            # se cancela la espera (el borrado ya quedó hecho en este nodo).
            temporizador = threading.Timer(3, self.conexion.cancel)
            temporizador.start()
            try:
                self.consultar(
                    "DELETE FROM directorio_correo WHERE correo_hmac = %s "
                    "RETURNING 1",
                    (hmac,),
                )
            finally:
                temporizador.cancel()
        for especie_id in self.especies:
            self.consultar(
                "DELETE FROM especie WHERE especie_id = %s RETURNING 1",
                (especie_id,),
            )
        self.conexion.close()


@pytest.fixture
def admin(psycopg, region):
    admin = Admin(psycopg, region)
    yield admin
    admin.limpiar()


@pytest.fixture
def especie_id(admin):
    return admin.crear_especie()


def un_usuario(admin, **cambios):
    usuario_id = uuid4()
    admin.usuarios.append(usuario_id)
    datos = {
        "region_id": admin.region,
        "usuario_id": usuario_id,
        "correo": f"b9-{usuario_id.hex}@example.com",
        "estado_id": admin.estado_id(),
    }
    datos.update(cambios)
    return hacer_usuario(**datos)


def una_planta(usuario, especie_id, **cambios):
    datos = {
        "region_id": usuario.region_id,
        "usuario_id": usuario.usuario_id,
        "especie_id": especie_id,
        "planta_id": uuid4(),
    }
    datos.update(cambios)
    return hacer_planta(**datos)


def guardar(conexion, region, usuario, *plantas):
    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        insertar_usuario(cursor, usuario)
        for planta in plantas:
            insertar_planta(cursor, planta)


# --- criterio 1: un error a medias deja las tablas intactas ------------------


def test_un_error_de_la_base_a_medias_deja_las_tablas_intactas(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    buena = una_planta(usuario, especie_id)
    mala = una_planta(usuario, 2_000_000_000)  # esa especie no existe

    with pytest.raises(ErrorDeValidacion):
        with transaccion(
            conexion, region_id=region, usuario_id=usuario.usuario_id
        ) as cursor:
            insertar_usuario(cursor, usuario)
            insertar_planta(cursor, buena)
            insertar_planta(cursor, mala)  # falla: la especie no existe

    assert admin.contar("usuario", "usuario_id", usuario.usuario_id) == 0
    assert admin.contar("planta", "planta_id", buena.planta_id) == 0
    assert admin.auditoria_de(usuario.usuario_id, buena.planta_id) == []


def test_un_error_de_python_a_medias_tambien_deshace_todo(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)

    with pytest.raises(RuntimeError, match="se cayó"):
        with transaccion(
            conexion, region_id=region, usuario_id=usuario.usuario_id
        ) as cursor:
            insertar_usuario(cursor, usuario)
            raise RuntimeError("se cayó a la mitad")

    assert admin.contar("usuario", "usuario_id", usuario.usuario_id) == 0


def test_despues_de_un_error_la_misma_conexion_sigue_sirviendo(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    mala = una_planta(usuario, 2_000_000_000)
    with pytest.raises(ErrorDeValidacion):
        guardar(conexion, region, usuario, mala)

    guardar(conexion, region, usuario, una_planta(usuario, especie_id))

    assert admin.contar("usuario", "usuario_id", usuario.usuario_id) == 1


def test_lo_que_termina_bien_se_confirma(conexion, admin, region, especie_id):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id, apodo="Fiona")
    guardar(conexion, region, usuario, planta)

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        guardada = obtener_planta(cursor, region, planta.planta_id)
        lista = listar_plantas(cursor, region, usuario.usuario_id)

    assert guardada == planta
    assert guardada.apodo == "Fiona"
    assert [p.planta_id for p in lista] == [planta.planta_id]


# --- criterio 2: la auditoría registra al usuario de la app ------------------


def test_toda_operacion_fija_el_usuario_y_la_auditoria_lo_registra(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        cambiar_estatus_planta(cursor, planta, "regalada")

    filas = admin.auditoria_de(usuario.usuario_id, planta.planta_id)

    assert filas == [
        ("usuario", "INSERT", str(usuario.usuario_id)),
        ("planta", "INSERT", str(usuario.usuario_id)),
        ("planta", "UPDATE", str(usuario.usuario_id)),
    ]


def test_cada_transaccion_registra_a_su_propio_usuario(
    conexion, admin, region, especie_id
):
    dueno = un_usuario(admin)
    otro = un_usuario(admin)
    planta = una_planta(dueno, especie_id)
    guardar(conexion, region, dueno, planta)
    guardar(conexion, region, otro)  # misma conexión, otro usuario

    assert admin.auditoria_de(dueno.usuario_id)[0][2] == str(dueno.usuario_id)
    assert admin.auditoria_de(otro.usuario_id)[0][2] == str(otro.usuario_id)


def test_el_usuario_fijado_no_se_queda_en_la_conexion(conexion, admin, region):
    quien = uuid4()
    with transaccion(conexion, region_id=region, usuario_id=quien) as cursor:
        cursor.execute("SELECT current_setting('app.usuario_id', true)")
        assert cursor.fetchone()[0] == str(quien)

    with transaccion(conexion, region_id=region, solo_lectura=True) as cursor:
        cursor.execute("SELECT current_setting('app.usuario_id', true)")
        assert cursor.fetchone()[0] in (None, "")


def test_un_valor_que_no_es_uuid_no_llega_a_la_base(conexion, region):
    with pytest.raises(ErrorDeValidacion):
        with transaccion(
            conexion, region_id=region, usuario_id="x'; DROP TABLE usuario;--"
        ):
            pytest.fail("no debió abrir la transacción")


def test_una_transaccion_de_solo_lectura_no_puede_escribir(
    conexion, admin, region
):
    usuario = un_usuario(admin)
    with pytest.raises(NodoNoDisponible):
        with transaccion(
            conexion, region_id=region, solo_lectura=True
        ) as cursor:
            insertar_usuario(cursor, usuario)
    assert admin.contar("usuario", "usuario_id", usuario.usuario_id) == 0


# --- usuarios, plantas y cuidados contra la base real ----------------------


def test_el_correo_se_busca_sin_importar_mayusculas_ni_espacios(
    conexion, admin, region
):
    usuario = un_usuario(admin, correo="ana.b9@example.com")
    guardar(conexion, region, usuario)

    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        encontrado = buscar_usuario_por_correo(
            cur, region, "  ANA.B9@Example.COM "
        )
        ausente = buscar_usuario_por_correo(cur, region, "nadie@example.com")

    assert encontrado == usuario
    assert encontrado.password_hash == usuario.password_hash
    assert ausente is None


def test_una_planta_ajena_se_ve_como_si_no_existiera(
    conexion, admin, region, especie_id
):
    dueno = un_usuario(admin)
    intruso = un_usuario(admin)
    planta = una_planta(dueno, especie_id)
    guardar(conexion, region, dueno, planta)
    guardar(conexion, region, intruso)

    with transaccion(
        conexion, region_id=region, usuario_id=intruso.usuario_id
    ) as cursor:
        ajena = obtener_planta(
            cursor, region, planta.planta_id, usuario_id=intruso.usuario_id
        )
        propia = obtener_planta(
            cursor, region, planta.planta_id, usuario_id=dueno.usuario_id
        )
        sus_plantas = listar_plantas(cursor, region, intruso.usuario_id)

    assert ajena is None
    assert propia == planta
    assert sus_plantas == []


def test_la_planta_sabe_si_tiene_un_sensor_de_humedad(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    admin.consultar(
        "INSERT INTO sensor (region_id, planta_id, tipo) "
        "VALUES (%s, %s, 'humedad') RETURNING 1",
        (region, planta.planta_id),
    )

    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        cargada = obtener_planta(cur, region, planta.planta_id)

    assert cargada.tiene_sensor_humedad is True


def test_un_riego_atiende_los_recordatorios_pendientes(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    admin.consultar(
        "INSERT INTO alerta (region_id, planta_id, tipo, mensaje) "
        "VALUES (%s, %s, 'riego_pendiente', 'Toca regar') RETURNING 1",
        (region, planta.planta_id),
    )
    riego = Cuidado.riego(
        region_id=region,
        planta_id=planta.planta_id,
        cantidad_ml=250,
        notas="Con agua de lluvia",
        fecha_hora=datetime.now(UTC) - timedelta(minutes=1),
    )

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        cuidado_id = registrar_cuidado(cursor, riego)
        historial = listar_cuidados(cursor, region, planta.planta_id)

    assert [c.cuidado_id for c in historial] == [cuidado_id]
    assert historial[0].cantidad_ml == 250
    assert historial[0].notas == "Con agua de lluvia"
    estado = admin.consultar(
        "SELECT estado FROM alerta WHERE region_id = %s AND planta_id = %s",
        (region, planta.planta_id),
    )
    assert estado == [("atendida",)]


def test_un_cuidado_que_no_es_riego_se_inserta_con_su_propio_id(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    poda = Cuidado(
        region_id=region,
        planta_id=planta.planta_id,
        tipo="poda",
        fecha_hora=datetime.now(UTC) - timedelta(minutes=1),
    )

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        assert registrar_cuidado(cursor, poda) == poda.cuidado_id


def test_mientras_se_registra_un_cuidado_la_planta_queda_bloqueada(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    poda = Cuidado(
        region_id=region,
        planta_id=planta.planta_id,
        tipo="poda",
        fecha_hora=datetime.now(UTC) - timedelta(minutes=1),
    )

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        registrar_cuidado(cursor, poda)
        # Otra conexión no puede cambiarle el estatus hasta que esta termine
        # (si pudiera, el cuidado se registraría en una planta ya fallecida).
        admin.ejecutar("SET lock_timeout = '300ms'")
        with pytest.raises(Exception) as error:  # noqa: B017
            admin.consultar(
                "UPDATE planta SET estatus = 'fallecida' "
                "WHERE region_id = %s AND planta_id = %s RETURNING 1",
                (region, planta.planta_id),
            )
        assert error.value.sqlstate == "55P03"  # lock_not_available


def test_no_se_cuida_una_planta_inactiva_ni_inexistente(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id, estatus="fallecida")
    guardar(conexion, region, usuario, planta)
    en_la_planta = Cuidado.riego(
        region_id=region,
        planta_id=planta.planta_id,
        fecha_hora=datetime.now(UTC) - timedelta(minutes=1),
    )
    en_la_nada = Cuidado.riego(
        region_id=region,
        planta_id=uuid4(),
        fecha_hora=datetime.now(UTC) - timedelta(minutes=1),
    )

    with pytest.raises(PlantaInactiva):
        with transaccion(
            conexion, region_id=region, usuario_id=usuario.usuario_id
        ) as cursor:
            registrar_cuidado(cursor, en_la_planta)
    with pytest.raises(PlantaNoEncontrada):
        with transaccion(
            conexion, region_id=region, usuario_id=usuario.usuario_id
        ) as cursor:
            registrar_cuidado(cursor, en_la_nada)

    assert admin.contar("cuidado", "planta_id", planta.planta_id) == 0


def test_el_procedimiento_de_riego_tambien_se_traduce_a_planta_no_encontrada(
    conexion, region
):
    """Si la planta se borra justo antes del CALL, PostgreSQL lanza P0002."""
    inexistente = uuid4()
    with pytest.raises(PlantaNoEncontrada):
        with transaccion(
            conexion,
            region_id=region,
            usuario_id=uuid4(),
            planta_id=inexistente,
        ) as cursor:
            cursor.execute(
                "CALL sp_registrar_riego(%s::smallint, %s::uuid, NULL::integer"
                ", NULL::varchar, now(), NULL::uuid)",
                (region, inexistente),
            )


def test_las_plantas_salen_ordenadas_por_apodo(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    # Los ids van al revés del apodo: ordenar por id daría Zoe primero.
    zoe = una_planta(usuario, especie_id, apodo="Zoe", planta_id=UUID(int=1))
    ana = una_planta(
        usuario, especie_id, apodo="Ana", planta_id=UUID(int=2**127)
    )
    guardar(conexion, region, usuario, zoe, ana)

    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        lista = listar_plantas(cur, region, usuario.usuario_id)

    assert [p.apodo for p in lista] == ["Ana", "Zoe"]


def test_los_cuidados_salen_del_mas_reciente_al_mas_antiguo(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    ahora = datetime.now(UTC)
    vieja = Cuidado(
        region_id=region,
        planta_id=planta.planta_id,
        tipo="poda",
        fecha_hora=ahora - timedelta(minutes=30),
    )
    nueva = Cuidado(
        region_id=region,
        planta_id=planta.planta_id,
        tipo="fertilizado",
        fecha_hora=ahora - timedelta(minutes=5),
    )

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        registrar_cuidado(cursor, vieja)
        registrar_cuidado(cursor, nueva)
        historial = listar_cuidados(cursor, region, planta.planta_id)
        solo_uno = listar_cuidados(cursor, region, planta.planta_id, limite=1)

    assert [c.tipo for c in historial] == ["fertilizado", "poda"]
    assert [c.tipo for c in solo_uno] == ["fertilizado"]


def test_cada_estado_sabe_a_que_region_pertenece(conexion, admin, region):
    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        assert region_del_estado(cur, admin.estado_id()) == region
        with pytest.raises(ErrorDeValidacion):  # solo hay estados 1 a 32
            region_del_estado(cur, 99_999)


def test_el_catalogo_de_especies_incluye_las_nuevas(
    conexion, admin, region, especie_id
):
    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        especies = listar_especies(cur)

    propia = [e for e in especies if e.especie_id == especie_id]
    assert len(propia) == 1
    assert propia[0].frecuencia_riego_dias == 3
    assert propia[0].humedad_ideal_min == 40.0
    # El orden lo da la base (con su idioma): sorted() de Python manda
    # «Árbol de jade» al final, después de las letras sin acento, y la base no.
    en_la_base = admin.consultar(
        "SELECT nombre_comun FROM especie ORDER BY nombre_comun, especie_id"
    )
    assert [e.nombre_comun for e in especies] == [f[0] for f in en_la_base]


def test_el_proximo_riego_es_el_ultimo_riego_mas_la_frecuencia(
    conexion, admin, region, especie_id
):
    usuario = un_usuario(admin)
    planta = una_planta(usuario, especie_id)
    guardar(conexion, region, usuario, planta)
    regada = datetime.now(UTC) - timedelta(hours=5)

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        antes = proximo_riego(cursor, region, planta.planta_id)
        registrar_cuidado(
            cursor,
            Cuidado.riego(
                region_id=region,
                planta_id=planta.planta_id,
                fecha_hora=regada,
            ),
        )
        despues = proximo_riego(cursor, region, planta.planta_id)
        inexistente = proximo_riego(cursor, region, uuid4())

    # Sin riegos toca desde que se registró; con uno, riego + 3 días.
    assert antes <= datetime.now(UTC)
    assert abs(despues - (regada + timedelta(days=3))) < timedelta(seconds=1)
    assert inexistente is None


def test_las_alertas_se_listan_y_se_atienden_solo_por_su_dueno(
    conexion, admin, region, especie_id
):
    dueno = un_usuario(admin)
    otro = un_usuario(admin)
    planta = una_planta(dueno, especie_id)
    guardar(conexion, region, dueno, planta)
    guardar(conexion, region, otro)
    alerta_id = admin.consultar(
        "INSERT INTO alerta (region_id, planta_id, tipo, mensaje) "
        "VALUES (%s, %s, 'humedad_baja', 'Está seca') RETURNING alerta_id",
        (region, planta.planta_id),
    )[0][0]

    with transaccion(
        conexion, region_id=region, usuario_id=otro.usuario_id
    ) as cursor:
        assert listar_alertas(cursor, region, otro.usuario_id) == []
        with pytest.raises(AlertaNoEncontrada):
            atender_alerta(cursor, region, alerta_id, otro.usuario_id)

    with transaccion(
        conexion, region_id=region, usuario_id=dueno.usuario_id
    ) as cursor:
        pendientes = listar_alertas(
            cursor, region, dueno.usuario_id, estado="pendiente"
        )
        atender_alerta(cursor, region, alerta_id, dueno.usuario_id)
        with pytest.raises(AlertaNoEncontrada):  # ya estaba atendida
            atender_alerta(cursor, region, alerta_id, dueno.usuario_id)
    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        quedan = listar_alertas(
            cur, region, dueno.usuario_id, estado="pendiente"
        )
        todas = listar_alertas(cur, region, dueno.usuario_id)

    assert [a.alerta_id for a in pendientes] == [alerta_id]
    assert pendientes[0].mensaje == "Está seca"
    assert quedan == []
    assert [a.atendida for a in todas] == [True]
    assert todas[0].fecha_atendida >= todas[0].fecha_generada


# --- el nodo solo acepta datos de su región ---


def test_el_nodo_rechaza_un_usuario_de_otra_region(conexion, admin, region):
    otra = 1 if region != 1 else 2
    ajeno = un_usuario(admin, region_id=otra)

    with pytest.raises(ErrorDeBaseDeDatos) as error:
        guardar(conexion, region, ajeno)

    assert error.value.codigo_sql == "42501"  # política de seguridad por filas


def test_buscar_en_otra_region_no_regresa_nada(conexion, admin, region):
    otra = 1 if region != 1 else 2
    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        assert obtener_usuario(cur, otra, uuid4()) is None


# --- directorio de correos (solo en el nodo escritor de las globales) ------


@pytest.fixture
def nodo_escritor(region):
    if region_del_escritor(os.environ) != region:
        pytest.skip("El directorio solo se escribe en el nodo escritor")


def un_hmac(admin):
    hmac = uuid4().hex + uuid4().hex
    admin.hmacs.append(hmac)
    return hmac


def test_el_directorio_reserva_ubica_y_libera(
    conexion, admin, region, nodo_escritor
):
    usuario = un_usuario(admin)
    hmac = un_hmac(admin)
    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        reservar_correo(cursor, hmac, region, usuario.usuario_id)
        insertar_usuario(cursor, usuario)

    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        assert ubicar_usuario(cur, hmac) == (region, usuario.usuario_id)
        assert ubicar_usuario(cur, "0" * 64) is None

    with transaccion(
        conexion, region_id=region, usuario_id=usuario.usuario_id
    ) as cursor:
        assert borrar_usuario(cursor, region, usuario.usuario_id) is True
        assert liberar_correo(cursor, "f" * 64, usuario.usuario_id) is False
        assert liberar_correo(cursor, hmac, usuario.usuario_id) is True


def test_reservar_dos_veces_el_mismo_correo_es_correo_ya_registrado(
    conexion, admin, region, nodo_escritor
):
    primero = un_usuario(admin)
    segundo = un_usuario(admin)
    hmac = un_hmac(admin)
    with transaccion(
        conexion, region_id=region, usuario_id=primero.usuario_id
    ) as cursor:
        reservar_correo(cursor, hmac, region, primero.usuario_id)

    with pytest.raises(CorreoYaRegistrado):
        with transaccion(
            conexion, region_id=region, usuario_id=segundo.usuario_id
        ) as cursor:
            reservar_correo(cursor, hmac, region, segundo.usuario_id)


def test_liberar_la_reserva_de_otra_persona_no_hace_nada(
    conexion, admin, region, nodo_escritor
):
    duena = un_usuario(admin)
    hmac = un_hmac(admin)
    with transaccion(
        conexion, region_id=region, usuario_id=duena.usuario_id
    ) as cursor:
        reservar_correo(cursor, hmac, region, duena.usuario_id)

    with transaccion(conexion, region_id=region, usuario_id=uuid4()) as cur:
        assert liberar_correo(cur, hmac, uuid4()) is False

    assert admin.contar("directorio_correo", "correo_hmac", hmac) == 1


def test_un_nodo_que_no_escribe_las_globales_rechaza_el_directorio(
    conexion, admin, region
):
    if region_del_escritor(os.environ) == region:
        pytest.skip("Este nodo sí es el escritor")
    usuario = un_usuario(admin)
    with pytest.raises(DirectorioNoDisponible):
        with transaccion(
            conexion, region_id=region, usuario_id=usuario.usuario_id
        ) as cursor:
            reservar_correo(cursor, un_hmac(admin), region, usuario.usuario_id)


@pytest.mark.skipif(
    not os.environ.get("PLANTAS_PRUEBAS_SUSCRIPTORES_CAIDOS"),
    reason="Apaga los otros dos nodos y define "
    "PLANTAS_PRUEBAS_SUSCRIPTORES_CAIDOS=1 para probar el plazo",
)
def test_si_ningun_suscriptor_confirma_el_directorio_responde_en_el_plazo(
    conexion, admin, region, nodo_escritor
):
    """D-01 sección 5: con los dos suscriptores caídos, escribir el
    directorio no se queda esperando para siempre: la API responde 503."""
    usuario = un_usuario(admin)
    hmac = un_hmac(admin)
    inicio = time.monotonic()

    with pytest.raises(DirectorioNoDisponible):
        with transaccion(
            conexion,
            region_id=region,
            usuario_id=usuario.usuario_id,
            plazo_commit=1.0,
        ) as cursor:
            reservar_correo(cursor, hmac, region, usuario.usuario_id)

    assert time.monotonic() - inicio < 5
    # La reserva quedó confirmada en este nodo, sin la copia (D-01 §5).
    assert admin.contar("directorio_correo", "correo_hmac", hmac) == 1
    # Y la conexión sigue sirviendo.
    with transaccion(conexion, region_id=region, solo_lectura=True) as cur:
        cur.execute("SELECT 1")
        assert cur.fetchone() == (1,)


# --- el nodo no responde -----------------------------------------------------


def test_un_nodo_apagado_es_nodo_no_disponible(psycopg):
    entorno = {
        "API_NODO_NORTE_HOST": "127.0.0.1",
        "API_NODO_NORTE_PUERTO": "1",  # nadie escucha aquí
        "PG_PASS_API": "x",
    }
    with pytest.raises(NodoNoDisponible) as error:
        conectar(1, entorno)
    assert error.value.region_id == 1
