"""Conexión a PostgreSQL con DB-API 2.0 y transacciones (B9).

La API habla con PostgreSQL a través de la interfaz estándar DB-API 2.0
(PEP 249): ``connect``, ``cursor``, ``execute``, ``commit`` y ``rollback``.
El controlador previsto es psycopg 3, pero este módulo solo usa lo que dice
el estándar, así que las pruebas pueden darle una conexión falsa.

Reglas que cumple todo lo que pase por aquí (issue #29):

* **Consultas parametrizadas.** Los valores viajan siempre aparte del texto
  SQL (``%s``); nunca se arma una consulta pegando texto del usuario.
* **Una operación = una transacción.** Si algo falla a la mitad se hace
  ``rollback`` y las tablas quedan como estaban; si todo sale bien, ``commit``.
* **Se fija ``app.usuario_id`` al abrir la transacción**, con
  ``set_config(..., true)``: el valor vale solo hasta el commit o rollback y no
  se filtra a la siguiente petición aunque la conexión se reutilice. El
  trigger ``trg_auditoria`` (A6) lo copia a ``auditoria.usuario_app``.
* **Los errores de PostgreSQL se traducen** a la jerarquía de
  ``plantas.dominio.excepciones``. El texto original del error no sale de
  aquí: puede traer nombres de tablas o datos.

Las contraseñas se leen del entorno (``.env``); nunca se guardan en el
código ni aparecen en ``repr`` ni en los mensajes de error.
"""

import importlib
import os
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    CorreoYaRegistrado,
    DirectorioNoDisponible,
    ErrorDeBaseDeDatos,
    ErrorDeValidacion,
    ErrorPlantas,
    NodoNoDisponible,
    PlantaNoEncontrada,
)
from plantas.dominio.validaciones import validar_region, validar_uuid

# Región -> nombre del nodo, como se escribe en las variables del .env
# (NODO_NORTE_HOST, ...) y en la tabla app.fragmento.
NODOS = {1: "norte", 2: "centro", 3: "sur"}

PUERTO_POR_DEFECTO = 5432
BASE_POR_DEFECTO = "plantas"
# La cuenta de servicio de la API (A7). Solo puede leer y escribir los datos
# de la app: no es dueña de nada y no puede escribir la auditoría.
USUARIO_POR_DEFECTO = "plantas_api"

# Límites en el servidor para que una consulta o un bloqueo atascado no deje
# colgada a la API (D-01: ante un nodo lento se responde 503, no se espera).
SEGUNDOS_PARA_CONECTAR = 5
MS_MAXIMO_POR_CONSULTA = 10_000
MS_MAXIMO_ESPERANDO_UN_BLOQUEO = 5_000
MS_MAXIMO_TRANSACCION_ABIERTA_SIN_ACTIVIDAD = 15_000

# Cuánto espera la API la confirmación de un suscriptor al escribir el
# directorio (D-01, sección 5). PostgreSQL no tiene un límite propio para esa
# espera (``statement_timeout`` no la corta), así que la API pone el suyo.
PLAZO_COMMIT_DIRECTORIO = 5.0

SQL_FIJAR_USUARIO = "SELECT set_config('app.usuario_id', %s, true)"
SQL_SOLO_LECTURA = "SET TRANSACTION READ ONLY"


# --- configuración ---------------------------------------------------------


@dataclass(frozen=True)
class ConfiguracionNodo:
    """Cómo conectarse al PostgreSQL de una región.

    La contraseña no aparece en ``repr``: así no llega a un log ni a un
    mensaje de error por accidente.
    """

    region_id: int
    host: str
    puerto: int
    base: str
    usuario: str
    password: str = field(repr=False)


def _leer(
    entorno: Mapping[str, str], nombre: str, defecto: str | None = None
) -> str:
    valor = entorno.get(nombre, "").strip()
    if valor:
        return valor
    if defecto is not None:
        return defecto
    raise ConfiguracionInvalida(nombre, "falta o está vacía")


def _leer_con_respaldo(
    entorno: Mapping[str, str], preferida: str, respaldo: str
) -> str:
    valor = entorno.get(preferida, "").strip()
    return valor if valor else _leer(entorno, respaldo)


def _leer_puerto(entorno: Mapping[str, str], nombre: str) -> int:
    texto = _leer(entorno, nombre, str(PUERTO_POR_DEFECTO))
    if not texto.isascii() or not texto.isdigit():
        raise ConfiguracionInvalida(nombre, "debe ser un número entero")
    puerto = int(texto)
    if not 1 <= puerto <= 65535:
        raise ConfiguracionInvalida(nombre, "debe estar entre 1 y 65535")
    return puerto


def configuracion_nodo(
    region_id: int, entorno: Mapping[str, str] | None = None
) -> ConfiguracionNodo:
    """Lee del entorno cómo conectarse al nodo de una región.

    Variables (``<NOMBRE>`` es NORTE, CENTRO o SUR):

    * ``API_NODO_<NOMBRE>_HOST``: dirección del nodo para la API. Si falta se
      usa ``NODO_<NOMBRE>_HOST``. Hay dos porque los scripts de replicación
      (A11 y A12) usan esa dirección *entre nodos* (``pg-norte``, dentro de
      Docker), y la API en tu computadora necesita otra (``localhost``).
    * ``API_NODO_<NOMBRE>_PUERTO``: 5432 si falta (el laboratorio local usa
      5441, 5442 y 5443).
    * ``POSTGRES_DB`` (``plantas``), ``PG_USUARIO_API`` (``plantas_api``) y
      ``PG_PASS_API`` (obligatoria).

    ``ConfiguracionInvalida`` dice qué variable falla, nunca su valor.
    """
    region = validar_region(region_id)
    entorno = os.environ if entorno is None else entorno
    nombre = NODOS[region].upper()
    return ConfiguracionNodo(
        region_id=region,
        host=_leer_con_respaldo(
            entorno, f"API_NODO_{nombre}_HOST", f"NODO_{nombre}_HOST"
        ),
        puerto=_leer_puerto(entorno, f"API_NODO_{nombre}_PUERTO"),
        base=_leer(entorno, "POSTGRES_DB", BASE_POR_DEFECTO),
        usuario=_leer(entorno, "PG_USUARIO_API", USUARIO_POR_DEFECTO),
        password=_leer(entorno, "PG_PASS_API"),
    )


def region_del_escritor(entorno: Mapping[str, str] | None = None) -> int:
    """Región del nodo que escribe las tablas globales (``ESCRITOR_GLOBALES``).

    Solo ese nodo puede escribir el directorio de correos (D-01, sección 4):
    en los otros la política de seguridad por filas lo rechaza.
    """
    entorno = os.environ if entorno is None else entorno
    nombre = _leer(entorno, "ESCRITOR_GLOBALES", "norte").lower()
    for region, nodo in NODOS.items():
        if nodo == nombre:
            return region
    raise ConfiguracionInvalida(
        "ESCRITOR_GLOBALES", "debe ser norte, centro o sur"
    )


def parametros_de_conexion(config: ConfiguracionNodo) -> dict[str, Any]:
    """Argumentos para ``connect`` (los valores no se pegan en un texto)."""
    return {
        "host": config.host,
        "port": config.puerto,
        "dbname": config.base,
        "user": config.usuario,
        "password": config.password,
        "connect_timeout": SEGUNDOS_PARA_CONECTAR,
        "application_name": "plantas-api",
        "options": (
            f"-c statement_timeout={MS_MAXIMO_POR_CONSULTA} "
            f"-c lock_timeout={MS_MAXIMO_ESPERANDO_UN_BLOQUEO} "
            "-c idle_in_transaction_session_timeout="
            f"{MS_MAXIMO_TRANSACCION_ABIERTA_SIN_ACTIVIDAD}"
        ),
    }


# --- traducción de errores -------------------------------------------------

# Nombres que el estándar DB-API 2.0 exige en el módulo del controlador. Se
# comparan por nombre para no depender de que psycopg esté instalado.
_ERRORES_DBAPI = frozenset(
    {
        "Error",
        "InterfaceError",
        "DatabaseError",
        "DataError",
        "OperationalError",
        "IntegrityError",
        "InternalError",
        "ProgrammingError",
        "NotSupportedError",
    }
)

# SQLSTATE por los que el nodo no puede atender ahora (la API responde 503).
_NODO_CAIDO_EXACTOS = frozenset(
    {
        "57P01",  # admin_shutdown
        "57P02",  # crash_shutdown
        "57P03",  # cannot_connect_now
        "57014",  # query_canceled (statement_timeout)
        "25006",  # read_only_sql_transaction (nodo en solo lectura, A12)
        "40001",  # serialization_failure
        "40P01",  # deadlock_detected
        "55P03",  # lock_not_available (lock_timeout)
    }
)
_NODO_CAIDO_PREFIJOS = (
    "08",  # connection_exception
    "53",  # insufficient_resources (incluye too_many_connections)
)

# Restricciones únicas que significan "ese correo ya existe".
RESTRICCIONES_DE_CORREO = frozenset(
    {"directorio_correo_pkey", "uq_usuario_correo"}
)


def _sqlstate(error: BaseException) -> str | None:
    """SQLSTATE: ``sqlstate`` en psycopg 3, ``pgcode`` en psycopg 2."""
    codigo = getattr(error, "sqlstate", None) or getattr(error, "pgcode", None)
    return str(codigo) if codigo else None


def _diag(error: BaseException, campo: str) -> str | None:
    detalle = getattr(error, "diag", None)
    valor = getattr(detalle, campo, None) if detalle is not None else None
    return str(valor) if valor else None


def es_error_de_base(error: BaseException) -> bool:
    """¿Es un error del controlador de base de datos (DB-API 2.0)?"""
    return any(c.__name__ in _ERRORES_DBAPI for c in type(error).__mro__)


def _nodo_no_disponible(codigo: str | None) -> bool:
    if codigo is None:
        return False
    return codigo in _NODO_CAIDO_EXACTOS or codigo.startswith(
        _NODO_CAIDO_PREFIJOS
    )


def traducir_error(
    error: BaseException,
    region_id: int,
    *,
    planta_id: UUID | None = None,
) -> ErrorPlantas | None:
    """Convierte un error de PostgreSQL en una excepción de la aplicación.

    Regresa ``None`` si ``error`` no viene de la base de datos (quien llama lo
    deja pasar sin tocarlo). El mensaje de PostgreSQL no se copia: solo el
    SQLSTATE y el nombre de la restricción, que no llevan datos del usuario.

    ==========  ===========================================================
    SQLSTATE    Excepción
    ==========  ===========================================================
    08, 53, ... NodoNoDisponible (conexión, recursos, timeouts, solo lectura)
    23505       CorreoYaRegistrado si es la restricción del correo;
                ErrorDeBaseDeDatos en cualquier otra
    23514       ErrorDeValidacion (check_violation)
    23502/03    ErrorDeValidacion (not_null / llave foránea)
    22          ErrorDeValidacion (dato con formato o tamaño inválido)
    P0002       PlantaNoEncontrada (si se dio ``planta_id``)
    42501       DirectorioNoDisponible si fue en directorio_correo
    28          ConfiguracionInvalida (el nodo rechazó las credenciales)
    otro        ErrorDeBaseDeDatos
    ==========  ===========================================================
    """
    if not es_error_de_base(error):
        return None
    codigo = _sqlstate(error)
    restriccion = _diag(error, "constraint_name")

    if _nodo_no_disponible(codigo):
        return NodoNoDisponible(region_id, "PostgreSQL")
    if codigo is None:
        # Sin SQLSTATE no llegó respuesta del servidor: conexión rechazada,
        # cerrada o agotada. Lo demás sin código es un error del controlador.
        nombres = {c.__name__ for c in type(error).__mro__}
        if nombres & {"OperationalError", "InterfaceError"}:
            return NodoNoDisponible(region_id, "PostgreSQL")
        return ErrorDeBaseDeDatos()
    if codigo == "23505" and restriccion in RESTRICCIONES_DE_CORREO:
        return CorreoYaRegistrado()
    if codigo == "P0002" and planta_id is not None:
        return PlantaNoEncontrada(planta_id, region_id)
    if codigo == "42501" and _diag(error, "table_name") == (
        "directorio_correo"
    ):
        return DirectorioNoDisponible()
    if codigo.startswith("28"):
        return ConfiguracionInvalida(
            "PG_PASS_API", "el nodo rechazó las credenciales"
        )
    if codigo in {"23514", "23502", "23503"} or codigo.startswith("22"):
        return _error_de_validacion(codigo, restriccion, error)
    return ErrorDeBaseDeDatos(codigo)


def _error_de_validacion(
    codigo: str, restriccion: str | None, error: BaseException
) -> ErrorDeValidacion:
    if codigo == "23502":
        campo = _diag(error, "column_name")
        return ErrorDeValidacion(
            f"Falta un dato obligatorio ({campo or 'columna desconocida'})",
            campo,
        )
    if codigo == "23503":
        return ErrorDeValidacion(
            "El dato hace referencia a algo que no existe", restriccion
        )
    if codigo.startswith("22"):
        return ErrorDeValidacion(
            "Un dato tiene un formato o un tamaño que no se acepta"
        )
    return ErrorDeValidacion(
        "La base de datos rechazó un dato por no cumplir una regla"
        + (f" ({restriccion})" if restriccion else ""),
        restriccion,
    )


def _como_error_de_la_aplicacion(
    error: BaseException, region_id: int, planta_id: UUID | None = None
) -> BaseException:
    """El error traducido si es de la base de datos; si no, el mismo."""
    if isinstance(error, ErrorPlantas):
        return error
    traducido = traducir_error(error, region_id, planta_id=planta_id)
    return error if traducido is None else traducido


# --- conexión y transacciones ----------------------------------------------


def _cargar_controlador() -> Any:
    try:
        return importlib.import_module("psycopg")
    except ImportError as error:
        raise ConfiguracionInvalida(
            "psycopg", "no está instalado (pip install -r requirements.txt)"
        ) from error


def conectar(
    region_id: int,
    entorno: Mapping[str, str] | None = None,
    *,
    controlador: Any = None,
) -> Any:
    """Abre una conexión al nodo de la región (sin autocommit).

    ``controlador`` es el módulo DB-API a usar (psycopg por omisión); existe
    para las pruebas. Si el nodo no responde se lanza ``NodoNoDisponible``.
    Quien abre la conexión es quien debe cerrarla (ver ``conexion_a``).
    """
    config = configuracion_nodo(region_id, entorno)
    modulo = _cargar_controlador() if controlador is None else controlador
    try:
        conexion = modulo.connect(**parametros_de_conexion(config))
        conexion.autocommit = False
        return conexion
    except Exception as error:
        raise _como_error_de_la_aplicacion(error, config.region_id) from error


@contextmanager
def conexion_a(
    region_id: int,
    entorno: Mapping[str, str] | None = None,
    *,
    controlador: Any = None,
) -> Iterator[Any]:
    """Abre la conexión y la cierra siempre al salir del ``with``."""
    conexion = conectar(region_id, entorno, controlador=controlador)
    try:
        yield conexion
    finally:
        _cerrar(conexion)


def _cerrar(conexion: Any) -> None:
    try:
        conexion.close()
    except Exception:  # nosec B110 (ya no hay nada que salvar)
        pass


def fijar_usuario_app(cursor: Any, usuario_id: UUID | str) -> UUID:
    """Le dice a PostgreSQL qué usuario de la app hace esta transacción.

    El valor viaja como parámetro (``set_config``), no pegado en un
    ``SET app.usuario_id = '...'``. Además se exige que sea un UUID antes de
    mandarlo. Regresa el UUID ya validado.
    """
    usuario = validar_uuid(usuario_id, "usuario_id")
    cursor.execute(SQL_FIJAR_USUARIO, (str(usuario),))
    return usuario


@contextmanager
def transaccion(
    conexion: Any,
    *,
    region_id: int,
    usuario_id: UUID | str | None = None,
    solo_lectura: bool = False,
    planta_id: UUID | None = None,
    plazo_commit: float | None = None,
) -> Iterator[Any]:
    """Una operación completa: todo o nada.

    Uso::

        with transaccion(conexion, region_id=2, usuario_id=quien) as cur:
            cur.execute("INSERT INTO ... VALUES (%s, %s)", (a, b))

    * Antes de lo tuyo fija ``app.usuario_id`` (``usuario_id`` es obligatorio
      salvo en una transacción ``solo_lectura``, que además se declara
      ``READ ONLY`` y por eso no puede escribir nada que auditar).
    * Si el bloque termina bien: ``commit``. Si algo lanza una excepción:
      ``rollback`` y la excepción se vuelve a lanzar ya traducida.
    * El cursor se cierra siempre.

    ``planta_id`` solo sirve para traducir ``P0002`` a ``PlantaNoEncontrada``.

    ``plazo_commit`` (segundos) limita cuánto se espera el ``COMMIT``. Sirve
    para el directorio, cuyo commit espera a que un suscriptor confirme: si
    el plazo vence, se lanza ``DirectorioNoDisponible``. Ojo: en ese caso la
    transacción ya quedó confirmada en este nodo, solo falta la confirmación
    de la réplica (D-01, sección 5); quien llama debe compensar si le importa.
    """
    region = validar_region(region_id)
    usuario = None
    if usuario_id is not None or not solo_lectura:
        usuario = validar_uuid(usuario_id, "usuario_id")

    cursor = conexion.cursor()
    try:
        try:
            if solo_lectura:
                cursor.execute(SQL_SOLO_LECTURA)
            if usuario is not None:
                fijar_usuario_app(cursor, usuario)
            yield cursor
            _confirmar(conexion, plazo_commit)
        except BaseException as error:
            _deshacer(conexion)
            traducido = _como_error_de_la_aplicacion(error, region, planta_id)
            if traducido is error:
                raise
            raise traducido from error
    finally:
        _cerrar_cursor(cursor)


def _confirmar(conexion: Any, plazo: float | None) -> None:
    """``commit``; con ``plazo``, cancela la espera si tarda más que eso."""
    if plazo is None:
        conexion.commit()
        return
    vencio = threading.Event()

    def cancelar() -> None:
        vencio.set()
        try:
            # Desde otro hilo: pide al servidor que deje de esperar. La
            # transacción ya quedó confirmada aquí; solo termina la espera.
            conexion.cancel()
        except Exception:  # nosec B110 (si no se pudo, el commit sigue)
            pass

    temporizador = threading.Timer(plazo, cancelar)
    temporizador.daemon = True
    temporizador.start()
    try:
        conexion.commit()
    finally:
        temporizador.cancel()
    if vencio.is_set():
        raise DirectorioNoDisponible


def _deshacer(conexion: Any) -> None:
    """``rollback`` que no tapa el error original si la conexión ya murió."""
    try:
        conexion.rollback()
    except Exception:  # nosec B110 (se informa el error original)
        pass


def _cerrar_cursor(cursor: Any) -> None:
    try:
        cursor.close()
    except Exception:  # nosec B110 (no hay nada que salvar)
        pass
