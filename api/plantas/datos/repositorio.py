"""Consultas a PostgreSQL de usuarios, directorio, plantas y cuidados (B9).

Cada función recibe un cursor que ya está dentro de una ``transaccion``
(plantas.datos.postgres): aquí no se hace commit ni rollback, así que varias
funciones pueden formar una sola operación de todo o nada.

Reglas del issue #29 que revisan las pruebas de tests/datos:

* El texto SQL son constantes ``SQL_*`` del módulo. Nunca se arma con f-strings
  ni con ``+``: los valores viajan como parámetros (``%s``).
* **Toda consulta a una tabla fragmentada** (usuario, planta, sensor, cuidado,
  alerta) **filtra por ``region_id``**: sin él PostgreSQL revisaría las tres
  particiones y la política de seguridad por filas (A11) dejaría ver solo las
  del nodo, lo que oculta el error en vez de evitarlo.
* ``directorio_correo`` es global (no está fragmentada): se busca por el HMAC
  del correo, no por región. El correo nunca se guarda ahí, solo su HMAC.
* Los tipos de cada parámetro se declaran con ``::`` (por ejemplo
  ``%s::uuid``) donde PostgreSQL elegiría mal por sí solo, como en las
  llamadas a funciones y procedimientos.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from plantas.dominio.alerta import Alerta
from plantas.dominio.catalogos import ESTADOS_ALERTA
from plantas.dominio.cuidado import Cuidado
from plantas.dominio.especie import Especie
from plantas.dominio.excepciones import (
    AlertaNoEncontrada,
    PlantaInactiva,
    PlantaNoEncontrada,
    UsuarioNoEncontrado,
)
from plantas.dominio.planta import Planta
from plantas.dominio.usuario import Usuario
from plantas.dominio.validaciones import (
    validar_booleano,
    validar_correo,
    validar_entero_positivo,
    validar_estado_id,
    validar_opcion,
    validar_region,
    validar_uuid,
)

# Máximo de cuidados por consulta (el historial puede ser muy largo).
LIMITE_DE_CUIDADOS = 200
LIMITE_DE_ALERTAS = 200
LIMITE_DE_USUARIOS = 200

# --- usuarios (fragmentada por región) --------------------------------------

SQL_INSERTAR_USUARIO = (
    "INSERT INTO usuario (region_id, usuario_id, nombre, apellidos, correo, "
    "password_hash, rol, estado_id, activo) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
SQL_BUSCAR_USUARIO_POR_CORREO = (
    "SELECT region_id, usuario_id, nombre, apellidos, correo, "
    "password_hash, rol, estado_id, activo FROM usuario "
    "WHERE region_id = %s AND correo = %s"
)
SQL_OBTENER_USUARIO = (
    "SELECT region_id, usuario_id, nombre, apellidos, correo, "
    "password_hash, rol, estado_id, activo FROM usuario "
    "WHERE region_id = %s AND usuario_id = %s"
)
SQL_LISTAR_USUARIOS = (
    "SELECT region_id, usuario_id, nombre, apellidos, correo, "
    "password_hash, rol, estado_id, activo FROM usuario "
    "WHERE region_id = %s ORDER BY apellidos, nombre, usuario_id LIMIT %s"
)
SQL_CAMBIAR_ACTIVO_USUARIO = (
    "UPDATE usuario SET activo = %s WHERE region_id = %s AND usuario_id = %s"
)
SQL_BORRAR_USUARIO = (
    "DELETE FROM usuario WHERE region_id = %s AND usuario_id = %s"
)

# --- directorio de correos (global) ------------------------------------------

SQL_RESERVAR_CORREO = (
    "INSERT INTO directorio_correo (correo_hmac, region_id, usuario_id) "
    "VALUES (%s, %s, %s)"
)
SQL_UBICAR_USUARIO = (
    "SELECT region_id, usuario_id FROM fn_ubicar_usuario(%s::varchar)"
)
SQL_LIBERAR_CORREO = (
    "DELETE FROM directorio_correo WHERE correo_hmac = %s AND usuario_id = %s"
)

# --- plantas (fragmentada por región) ---------------------------------------

SQL_INSERTAR_PLANTA = (
    "INSERT INTO planta (region_id, planta_id, usuario_id, especie_id, "
    "apodo, tipo_espacio, ubicacion_descripcion, fecha_adquisicion, "
    "estatus, humedad_actual, fecha_ultima_lectura) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)
SQL_OBTENER_PLANTA = (
    "SELECT p.region_id, p.planta_id, p.usuario_id, p.especie_id, "
    "p.apodo, p.tipo_espacio, p.ubicacion_descripcion, "
    "p.fecha_adquisicion, p.estatus, p.humedad_actual, "
    "p.fecha_ultima_lectura, EXISTS (SELECT 1 FROM sensor s "
    "WHERE s.region_id = p.region_id AND s.planta_id = p.planta_id "
    "AND s.tipo = 'humedad' AND s.activo) FROM planta p "
    "WHERE p.region_id = %s AND p.planta_id = %s"
)
SQL_OBTENER_PLANTA_DE_USUARIO = (
    "SELECT p.region_id, p.planta_id, p.usuario_id, p.especie_id, "
    "p.apodo, p.tipo_espacio, p.ubicacion_descripcion, "
    "p.fecha_adquisicion, p.estatus, p.humedad_actual, "
    "p.fecha_ultima_lectura, EXISTS (SELECT 1 FROM sensor s "
    "WHERE s.region_id = p.region_id AND s.planta_id = p.planta_id "
    "AND s.tipo = 'humedad' AND s.activo) FROM planta p "
    "WHERE p.region_id = %s AND p.planta_id = %s "
    "AND p.usuario_id = %s"
)
SQL_LISTAR_PLANTAS_DE_USUARIO = (
    "SELECT p.region_id, p.planta_id, p.usuario_id, p.especie_id, "
    "p.apodo, p.tipo_espacio, p.ubicacion_descripcion, "
    "p.fecha_adquisicion, p.estatus, p.humedad_actual, "
    "p.fecha_ultima_lectura, EXISTS (SELECT 1 FROM sensor s "
    "WHERE s.region_id = p.region_id AND s.planta_id = p.planta_id "
    "AND s.tipo = 'humedad' AND s.activo) FROM planta p "
    "WHERE p.region_id = %s AND p.usuario_id = %s "
    "ORDER BY p.apodo, p.planta_id"
)
SQL_CAMBIAR_ESTATUS_PLANTA = (
    "UPDATE planta SET estatus = %s WHERE region_id = %s AND planta_id = %s"
)
SQL_BLOQUEAR_PLANTA = (
    "SELECT estatus FROM planta "
    "WHERE region_id = %s AND planta_id = %s FOR UPDATE"
)

# --- cuidados (fragmentada por región) --------------------------------------

SQL_INSERTAR_CUIDADO = (
    "INSERT INTO cuidado (region_id, cuidado_id, planta_id, tipo, "
    "fecha_hora, cantidad_ml, notas) VALUES (%s, %s, %s, %s, %s, %s, %s)"
)
# El procedimiento de A5 registra el riego y marca como atendidos los
# recordatorios de riego pendientes de esa planta, todo en una sola llamada.
SQL_REGISTRAR_RIEGO = (
    "CALL sp_registrar_riego(%s::smallint, %s::uuid, %s::integer, "
    "%s::varchar, %s::timestamptz, NULL::uuid)"
)
SQL_LISTAR_CUIDADOS = (
    "SELECT region_id, cuidado_id, planta_id, tipo, fecha_hora, "
    "cantidad_ml, notas FROM cuidado "
    "WHERE region_id = %s AND planta_id = %s "
    "ORDER BY fecha_hora DESC, cuidado_id LIMIT %s"
)


# --- usuarios --------------------------------------------------------------


def _usuario_desde_fila(fila: Any) -> Usuario:
    return Usuario(
        region_id=fila[0],
        usuario_id=fila[1],
        nombre=fila[2],
        apellidos=fila[3],
        correo=fila[4],
        password_hash=fila[5],
        rol=fila[6],
        estado_id=fila[7],
        activo=fila[8],
    )


def insertar_usuario(cursor: Any, usuario: Usuario) -> None:
    """Guarda el usuario en el nodo de su región."""
    cursor.execute(
        SQL_INSERTAR_USUARIO,
        (
            usuario.region_id,
            usuario.usuario_id,
            usuario.nombre,
            usuario.apellidos,
            usuario.correo,
            usuario.password_hash,
            usuario.rol,
            usuario.estado_id,
            usuario.activo,
        ),
    )


def buscar_usuario_por_correo(
    cursor: Any, region_id: int, correo: str
) -> Usuario | None:
    """El usuario de esa región con ese correo, o ``None``.

    El correo se normaliza (minúsculas y sin espacios) igual que al guardarlo,
    así ``"  Ana@Correo.COM "`` encuentra a ``ana@correo.com``.
    """
    cursor.execute(
        SQL_BUSCAR_USUARIO_POR_CORREO,
        (validar_region(region_id), validar_correo(correo)),
    )
    fila = cursor.fetchone()
    return None if fila is None else _usuario_desde_fila(fila)


def obtener_usuario(
    cursor: Any, region_id: int, usuario_id: UUID | str
) -> Usuario | None:
    """El usuario con ese id en esa región, o ``None``."""
    cursor.execute(
        SQL_OBTENER_USUARIO,
        (validar_region(region_id), validar_uuid(usuario_id, "usuario_id")),
    )
    fila = cursor.fetchone()
    return None if fila is None else _usuario_desde_fila(fila)


def listar_usuarios(
    cursor: Any, region_id: int, limite: int = LIMITE_DE_USUARIOS
) -> list[Usuario]:
    """Los usuarios de una región, por apellidos (tope: 200).

    Es de administración: la capa web decide quién puede llamarla.
    """
    maximo = min(validar_entero_positivo(limite, "limite"), LIMITE_DE_USUARIOS)
    cursor.execute(SQL_LISTAR_USUARIOS, (validar_region(region_id), maximo))
    return [_usuario_desde_fila(fila) for fila in cursor.fetchall()]


def cambiar_activo_usuario(
    cursor: Any, region_id: int, usuario_id: UUID | str, activo: bool
) -> None:
    """Activa o desactiva una cuenta. Si no existe, ``UsuarioNoEncontrado``."""
    cursor.execute(
        SQL_CAMBIAR_ACTIVO_USUARIO,
        (
            validar_booleano(activo, "activo"),
            validar_region(region_id),
            validar_uuid(usuario_id, "usuario_id"),
        ),
    )
    if not cursor.rowcount:
        raise UsuarioNoEncontrado


def borrar_usuario(
    cursor: Any, region_id: int, usuario_id: UUID | str
) -> bool:
    """Borra al usuario (y sus plantas, por ``ON DELETE CASCADE``).

    Regresa si había algo que borrar. Al dar de baja una cuenta esto va antes
    que ``liberar_correo`` (D-01, sección 6): si algo falla a la mitad sobra
    una reserva sin usuario y no un usuario que no se puede encontrar.
    """
    cursor.execute(
        SQL_BORRAR_USUARIO,
        (validar_region(region_id), validar_uuid(usuario_id, "usuario_id")),
    )
    return bool(cursor.rowcount)


# --- directorio de correos ---------------------------------------------------


def reservar_correo(
    cursor: Any, correo_hmac: str, region_id: int, usuario_id: UUID | str
) -> None:
    """Reserva el correo en el directorio (solo en el nodo escritor).

    Si ya estaba reservado PostgreSQL lanza ``unique_violation``, que
    ``transaccion`` traduce a ``CorreoYaRegistrado``.
    """
    cursor.execute(
        SQL_RESERVAR_CORREO,
        (
            correo_hmac,
            validar_region(region_id),
            validar_uuid(usuario_id, "usuario_id"),
        ),
    )


def ubicar_usuario(cursor: Any, correo_hmac: str) -> tuple[int, UUID] | None:
    """Región y ``usuario_id`` de un correo (por su HMAC), o ``None``."""
    cursor.execute(SQL_UBICAR_USUARIO, (correo_hmac,))
    fila = cursor.fetchone()
    if fila is None:
        return None
    return validar_region(fila[0]), validar_uuid(fila[1], "usuario_id")


def liberar_correo(
    cursor: Any, correo_hmac: str, usuario_id: UUID | str
) -> bool:
    """Quita la reserva. Exige también el ``usuario_id``: nadie libera el
    correo de otra persona con solo conocer su HMAC."""
    cursor.execute(
        SQL_LIBERAR_CORREO,
        (correo_hmac, validar_uuid(usuario_id, "usuario_id")),
    )
    return bool(cursor.rowcount)


# --- plantas ---------------------------------------------------------------


def _planta_desde_fila(fila: Any) -> Planta:
    humedad = fila[9]
    return Planta(
        region_id=fila[0],
        planta_id=fila[1],
        usuario_id=fila[2],
        especie_id=fila[3],
        apodo=fila[4],
        tipo_espacio=fila[5],
        ubicacion_descripcion=fila[6],
        fecha_adquisicion=_como_fecha(fila[7]),
        estatus=fila[8],
        humedad_actual=None if humedad is None else float(humedad),
        fecha_ultima_lectura=fila[10],
        tiene_sensor_humedad=bool(fila[11]),
    )


def _como_fecha(valor: date | datetime | None) -> date | None:
    return valor.date() if isinstance(valor, datetime) else valor


def insertar_planta(cursor: Any, planta: Planta) -> None:
    """Guarda la planta en el nodo de su región."""
    cursor.execute(
        SQL_INSERTAR_PLANTA,
        (
            planta.region_id,
            planta.planta_id,
            planta.usuario_id,
            planta.especie_id,
            planta.apodo,
            planta.tipo_espacio,
            planta.ubicacion_descripcion,
            planta.fecha_adquisicion,
            planta.estatus,
            planta.humedad_actual,
            planta.fecha_ultima_lectura,
        ),
    )


def obtener_planta(
    cursor: Any,
    region_id: int,
    planta_id: UUID | str,
    *,
    usuario_id: UUID | str | None = None,
) -> Planta | None:
    """La planta, o ``None`` si no existe.

    Con ``usuario_id`` solo la regresa si es de esa persona: así una API que
    recibe el id de una planta ajena obtiene lo mismo que si no existiera, sin
    revelar que existe.
    """
    region = validar_region(region_id)
    planta = validar_uuid(planta_id, "planta_id")
    if usuario_id is None:
        cursor.execute(SQL_OBTENER_PLANTA, (region, planta))
    else:
        cursor.execute(
            SQL_OBTENER_PLANTA_DE_USUARIO,
            (region, planta, validar_uuid(usuario_id, "usuario_id")),
        )
    fila = cursor.fetchone()
    return None if fila is None else _planta_desde_fila(fila)


def listar_plantas(
    cursor: Any, region_id: int, usuario_id: UUID | str
) -> list[Planta]:
    """Las plantas de una persona, ordenadas por apodo."""
    cursor.execute(
        SQL_LISTAR_PLANTAS_DE_USUARIO,
        (validar_region(region_id), validar_uuid(usuario_id, "usuario_id")),
    )
    return [_planta_desde_fila(fila) for fila in cursor.fetchall()]


def cambiar_estatus_planta(
    cursor: Any, planta: Planta, nuevo_estatus: str
) -> None:
    """Cambia el estatus (activa, fallecida o regalada).

    Se valida primero en el dominio; si el estatus no existe, la planta no se
    toca. Si la planta ya no está en la base se lanza ``PlantaNoEncontrada``.
    """
    planta.cambiar_estatus(nuevo_estatus)
    cursor.execute(
        SQL_CAMBIAR_ESTATUS_PLANTA,
        (planta.estatus, planta.region_id, planta.planta_id),
    )
    if not cursor.rowcount:
        raise PlantaNoEncontrada(planta.planta_id, planta.region_id)


# --- cuidados --------------------------------------------------------------


def _exigir_planta_activa(
    cursor: Any, region_id: int, planta_id: UUID
) -> None:
    """Bloquea la planta durante la transacción y exige que esté activa."""
    cursor.execute(SQL_BLOQUEAR_PLANTA, (region_id, planta_id))
    fila = cursor.fetchone()
    if fila is None:
        raise PlantaNoEncontrada(planta_id, region_id)
    if fila[0] != "activa":
        raise PlantaInactiva(planta_id, fila[0])


def registrar_cuidado(cursor: Any, cuidado: Cuidado) -> UUID:
    """Guarda un cuidado y regresa su ``cuidado_id``.

    La planta debe existir en esa región y estar activa. Un riego pasa por
    ``sp_registrar_riego`` (A5), que además atiende los recordatorios de riego
    pendientes; el procedimiento genera su propio id, que es el que se
    regresa. Los demás cuidados se insertan con el id del objeto.
    """
    _exigir_planta_activa(cursor, cuidado.region_id, cuidado.planta_id)
    if cuidado.es_riego:
        cursor.execute(
            SQL_REGISTRAR_RIEGO,
            (
                cuidado.region_id,
                cuidado.planta_id,
                cuidado.cantidad_ml,
                cuidado.notas,
                cuidado.fecha_hora,
            ),
        )
        return validar_uuid(cursor.fetchone()[0], "cuidado_id")
    cursor.execute(
        SQL_INSERTAR_CUIDADO,
        (
            cuidado.region_id,
            cuidado.cuidado_id,
            cuidado.planta_id,
            cuidado.tipo,
            cuidado.fecha_hora,
            cuidado.cantidad_ml,
            cuidado.notas,
        ),
    )
    return cuidado.cuidado_id


def listar_cuidados(
    cursor: Any,
    region_id: int,
    planta_id: UUID | str,
    limite: int = LIMITE_DE_CUIDADOS,
) -> list[Cuidado]:
    """Los cuidados de una planta, del más reciente al más antiguo."""
    maximo = min(validar_entero_positivo(limite, "limite"), LIMITE_DE_CUIDADOS)
    cursor.execute(
        SQL_LISTAR_CUIDADOS,
        (
            validar_region(region_id),
            validar_uuid(planta_id, "planta_id"),
            maximo,
        ),
    )
    return [
        Cuidado(
            region_id=fila[0],
            cuidado_id=fila[1],
            planta_id=fila[2],
            tipo=fila[3],
            fecha_hora=fila[4],
            cantidad_ml=fila[5],
            notas=fila[6],
        )
        for fila in cursor.fetchall()
    ]


# --- catálogos (globales, replicados a los tres nodos) ---

SQL_REGION_DEL_ESTADO = (
    "SELECT region_id FROM estado WHERE estado_id = %s::smallint"
)
SQL_LISTAR_ESPECIES = (
    "SELECT especie_id, nombre_comun, nombre_cientifico, humedad_ideal_min, "
    "humedad_ideal_max, frecuencia_riego_dias, luz, temp_min, temp_max, "
    "cuidados, fuente FROM especie ORDER BY nombre_comun, especie_id"
)

# --- recordatorios y alertas (fragmentadas por región) ---

# Devuelve NULL si la planta no existe en esa región (función de A5).
SQL_PROXIMO_RIEGO = "SELECT fn_proximo_riego(%s::smallint, %s::uuid)"
SQL_LISTAR_ALERTAS_DE_USUARIO = (
    "SELECT a.region_id, a.alerta_id, a.planta_id, a.tipo, a.mensaje, "
    "a.fecha_generada, a.estado, a.fecha_atendida FROM alerta a "
    "JOIN planta p ON p.region_id = a.region_id "
    "AND p.planta_id = a.planta_id "
    "WHERE a.region_id = %s AND p.usuario_id = %s "
    "ORDER BY a.fecha_generada DESC, a.alerta_id LIMIT %s"
)
SQL_LISTAR_ALERTAS_DE_USUARIO_POR_ESTADO = (
    "SELECT a.region_id, a.alerta_id, a.planta_id, a.tipo, a.mensaje, "
    "a.fecha_generada, a.estado, a.fecha_atendida FROM alerta a "
    "JOIN planta p ON p.region_id = a.region_id "
    "AND p.planta_id = a.planta_id "
    "WHERE a.region_id = %s AND p.usuario_id = %s AND a.estado = %s "
    "ORDER BY a.fecha_generada DESC, a.alerta_id LIMIT %s"
)
# GREATEST evita que fecha_atendida quede antes de fecha_generada (lo exige
# el CHECK ck_alerta_atencion). Solo atiende alertas de plantas de esa persona.
SQL_ATENDER_ALERTA = (
    "UPDATE alerta SET estado = 'atendida', "
    "fecha_atendida = GREATEST(now(), fecha_generada) "
    "WHERE region_id = %s AND alerta_id = %s AND estado = 'pendiente' "
    "AND EXISTS (SELECT 1 FROM planta p "
    "WHERE p.region_id = alerta.region_id "
    "AND p.planta_id = alerta.planta_id AND p.usuario_id = %s)"
)


# --- catálogos ---


def region_del_estado(cursor: Any, estado_id: int) -> int | None:
    """Región a la que pertenece un estado, o ``None`` si no existe."""
    cursor.execute(
        SQL_REGION_DEL_ESTADO,
        (validar_estado_id(estado_id),),
    )
    fila = cursor.fetchone()
    return None if fila is None else validar_region(fila[0])


def listar_especies(cursor: Any) -> list[Especie]:
    """El catálogo de especies, por nombre común."""
    cursor.execute(SQL_LISTAR_ESPECIES)
    return [
        Especie(
            especie_id=fila[0],
            nombre_comun=fila[1],
            nombre_cientifico=fila[2],
            humedad_ideal_min=float(fila[3]),
            humedad_ideal_max=float(fila[4]),
            frecuencia_riego_dias=fila[5],
            luz=fila[6],
            temp_min=float(fila[7]),
            temp_max=float(fila[8]),
            cuidados=fila[9],
            fuente=fila[10],
        )
        for fila in cursor.fetchall()
    ]


# --- recordatorios y alertas -----------------------------------------------


def proximo_riego(
    cursor: Any, region_id: int, planta_id: UUID | str
) -> datetime | None:
    """Cuándo toca regar: último riego + frecuencia de la especie (A5).

    Si la planta nunca se ha regado, toca desde que se registró. ``None`` si
    la planta no existe en esa región.
    """
    cursor.execute(
        SQL_PROXIMO_RIEGO,
        (validar_region(region_id), validar_uuid(planta_id, "planta_id")),
    )
    fila = cursor.fetchone()
    return None if fila is None else fila[0]


def listar_alertas(
    cursor: Any,
    region_id: int,
    usuario_id: UUID | str,
    *,
    estado: str | None = None,
    limite: int = LIMITE_DE_ALERTAS,
) -> list[Alerta]:
    """Las alertas de las plantas de una persona, de la más nueva a la vieja.

    ``estado`` puede ser ``pendiente`` o ``atendida``; sin él se traen todas.
    """
    region = validar_region(region_id)
    usuario = validar_uuid(usuario_id, "usuario_id")
    maximo = min(validar_entero_positivo(limite, "limite"), LIMITE_DE_ALERTAS)
    if estado is None:
        cursor.execute(
            SQL_LISTAR_ALERTAS_DE_USUARIO, (region, usuario, maximo)
        )
    else:
        cursor.execute(
            SQL_LISTAR_ALERTAS_DE_USUARIO_POR_ESTADO,
            (
                region,
                usuario,
                validar_opcion(estado, "estado", ESTADOS_ALERTA),
                maximo,
            ),
        )
    return [
        Alerta(
            region_id=fila[0],
            alerta_id=fila[1],
            planta_id=fila[2],
            tipo=fila[3],
            mensaje=fila[4],
            fecha_generada=fila[5],
            estado=fila[6],
            fecha_atendida=fila[7],
        )
        for fila in cursor.fetchall()
    ]


def atender_alerta(
    cursor: Any,
    region_id: int,
    alerta_id: UUID | str,
    usuario_id: UUID | str,
) -> None:
    """Marca como atendida una alerta pendiente de una planta de esa persona.

    Si no existe, es de otra persona o ya estaba atendida se lanza
    ``AlertaNoEncontrada`` (los tres casos se ven igual desde fuera).
    """
    cursor.execute(
        SQL_ATENDER_ALERTA,
        (
            validar_region(region_id),
            validar_uuid(alerta_id, "alerta_id"),
            validar_uuid(usuario_id, "usuario_id"),
        ),
    )
    if not cursor.rowcount:
        raise AlertaNoEncontrada


# --- ingesta de lecturas (B15) -----------------------------------------------

SQL_OBTENER_SENSOR_PARA_INGESTA = (
    "SELECT s.planta_id, s.tipo, s.activo, p.usuario_id, p.estatus "
    "FROM sensor s JOIN planta p "
    "ON p.region_id = s.region_id AND p.planta_id = s.planta_id "
    "WHERE s.region_id = %s AND s.sensor_id = %s"
)
# Solo una lectura MÁS NUEVA que la guardada cambia la planta: una lectura
# atrasada o repetida no pisa a la última. El UPDATE de humedad_actual es lo
# que dispara el trigger de alertas (A6): la API no inserta alertas.
SQL_ACTUALIZAR_HUMEDAD_DE_PLANTA = (
    "UPDATE planta SET humedad_actual = %s, fecha_ultima_lectura = %s "
    "WHERE region_id = %s AND planta_id = %s AND estatus = 'activa' "
    "AND (fecha_ultima_lectura IS NULL OR fecha_ultima_lectura < %s)"
)


@dataclass(frozen=True)
class SensorParaIngesta:
    """Lo que la ingesta necesita saber de un sensor y de su planta."""

    planta_id: UUID
    tipo: str
    activo: bool
    usuario_id: UUID
    estatus_de_la_planta: str


def obtener_sensor_para_ingesta(
    cursor: Any, region_id: int, sensor_id: UUID | str
) -> SensorParaIngesta | None:
    """El sensor con su planta y dueña; ``None`` si no está en la región."""
    cursor.execute(
        SQL_OBTENER_SENSOR_PARA_INGESTA,
        (validar_region(region_id), validar_uuid(sensor_id, "sensor_id")),
    )
    fila = cursor.fetchone()
    if fila is None:
        return None
    return SensorParaIngesta(
        planta_id=fila[0],
        tipo=fila[1],
        activo=fila[2],
        usuario_id=fila[3],
        estatus_de_la_planta=fila[4],
    )


def actualizar_humedad_de_planta(
    cursor: Any,
    region_id: int,
    planta_id: UUID | str,
    humedad: float,
    momento: datetime,
) -> bool:
    """Pone la última humedad de la planta si la lectura es más nueva.

    Regresa ``True`` si cambió la fila. ``False`` quiere decir que la planta
    ya tenía una lectura igual o posterior (o que ya no está activa): no es un
    error, así una lectura repetida no hace nada.
    """
    if momento.tzinfo is None:
        raise ValueError("momento debe llevar zona horaria")
    cursor.execute(
        SQL_ACTUALIZAR_HUMEDAD_DE_PLANTA,
        (
            humedad,
            momento,
            validar_region(region_id),
            validar_uuid(planta_id, "planta_id"),
            momento,
        ),
    )
    return bool(cursor.rowcount)
