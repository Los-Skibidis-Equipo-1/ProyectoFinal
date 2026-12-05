"""Lecturas de sensores en MongoDB (B14).

Hay **un MongoDB por región**, sin réplica entre ellos y sin llave de
sharding (D-01, sección 7). Una lectura se guarda en el MongoDB de la región
de su planta (``lectura.region_id``); el nodo de otra región nunca la ve.

Qué hace este módulo y qué no:

- Guarda lecturas (``guardar_lectura``) y las lee por sensor (Q8) o por
  planta y rango de fechas (Q9).
- **No crea índices ni la expiración (TTL):** eso es de A15 (Alexa), con una
  cuenta de administración. La cuenta de la API solo lee y escribe. Los
  índices que las consultas necesitan están en ``INDICES``; si A15 crea otros,
  hay una prueba que avisa.
- Las consultas se arman en el código con valores ya validados (UUID,
  fechas, enteros); nunca se mete texto del cliente como parte del filtro, así
  que no hay inyección de operadores (``{"$ne": ...}``).

Fallas (D-01, sección 7): ante un nodo que no responde se reintenta
``INTENTOS_AL_GUARDAR`` veces; si sigue caído, ``LecturaNoGuardada`` y esa
lectura se pierde (la siguiente la compensa; la API actualiza
``planta.humedad_actual`` solo **después** de guardar, así que no queda nada
a medias en PostgreSQL). Guardar es **idempotente**: el ``_id`` del documento
sale del sensor y el instante, así que reintentar una escritura que sí llegó
no la duplica.

Dos detalles de MongoDB que importan:

- Las fechas se guardan con **milisegundos** (BSON no tiene más). La lectura
  se recorta a milisegundos *antes* de guardar para que lo que se lee sea
  igual a lo que se guardó.
- El cliente se abre con ``tz_aware=True``: las fechas regresan con UTC.

``pymongo`` se carga solo al usarse (como ``psycopg`` en ``postgres.py``) y
las pruebas le pasan un controlador falso, porque no hace falta un servidor
para comprobar el comportamiento de la API.
"""

import importlib
import logging
import os
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from plantas.datos.postgres import NODOS
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    ErrorDeBaseDeDatos,
    ErrorDeValidacion,
    FechaInvalida,
    LecturaNoGuardada,
    NodoNoDisponible,
    TipoDeDatoInvalido,
    ValorFueraDeRango,
)
from plantas.dominio.lecturas import LecturaSensor
from plantas.dominio.validaciones import validar_region, validar_uuid

registro = logging.getLogger("plantas.datos.mongo")

COLECCION = "lectura_sensor"
BASE_POR_DEFECTO = "plantas"
USUARIO_POR_DEFECTO = "plantas_api"
PUERTO_POR_DEFECTO = 27017

# Índices que las consultas de abajo usan (D-01, sección 7). Los crea A15.
INDICES = (
    (("sensor_id", 1), ("timestamp", -1)),  # Q8: últimas de un sensor
    (("planta_id", 1), ("timestamp", 1)),  # Q9: una planta en un rango
)

# D-01: "unos 3 intentos en unos 30 segundos". Cada intento espera hasta
# SEGUNDOS_PARA_ELEGIR_SERVIDOR; entre intentos se pausa un poco.
INTENTOS_AL_GUARDAR = 3
INTENTOS_AL_LEER = 2
SEGUNDOS_ENTRE_INTENTOS = 1.0
MS_PARA_ELEGIR_SERVIDOR = 5_000
MS_PARA_CONECTAR = 3_000
MS_MAXIMO_POR_OPERACION = 10_000

LIMITE_MAXIMO = 1_000
LIMITE_POR_DEFECTO = 100
DIAS_MAXIMOS_POR_CONSULTA = 31


# --- configuración -----------------------------------------------------------


@dataclass(frozen=True)
class ConfiguracionMongo:
    """Cómo conectarse al MongoDB de una región. La contraseña no sale en
    ``repr``."""

    region_id: int
    host: str
    puerto: int
    base: str
    usuario: str
    base_de_autenticacion: str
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


def _leer_puerto(entorno: Mapping[str, str], nombre: str) -> int:
    texto = _leer(entorno, nombre, str(PUERTO_POR_DEFECTO))
    if not texto.isascii() or not texto.isdigit():
        raise ConfiguracionInvalida(nombre, "debe ser un número entero")
    puerto = int(texto)
    if not 1 <= puerto <= 65535:
        raise ConfiguracionInvalida(nombre, "debe estar entre 1 y 65535")
    return puerto


def configuracion_mongo(
    region_id: int, entorno: Mapping[str, str]
) -> ConfiguracionMongo:
    """Lee del entorno cómo conectarse al MongoDB de una región.

    Variables (``<NOMBRE>`` es NORTE, CENTRO o SUR):

    * ``API_MONGO_<NOMBRE>_HOST``: dirección para la API; si falta se usa
      ``MONGO_<NOMBRE>_HOST``. (Dos nombres por la misma razón que en
      PostgreSQL: entre nodos y desde tu computadora la dirección no es la
      misma.)
    * ``API_MONGO_<NOMBRE>_PUERTO``: 27017 si falta.
    * ``MONGO_BASE`` (``plantas``), ``MONGO_USUARIO_API`` (``plantas_api``),
      ``MONGO_AUTH_BASE`` (la misma que ``MONGO_BASE``) y ``MONGO_PASS_API``
      (obligatoria).

    ``ConfiguracionInvalida`` dice qué variable falla, nunca su valor.
    """
    region = validar_region(region_id)
    nombre = NODOS[region].upper()
    preferida = entorno.get(f"API_MONGO_{nombre}_HOST", "").strip()
    host = preferida or _leer(entorno, f"MONGO_{nombre}_HOST")
    base = _leer(entorno, "MONGO_BASE", BASE_POR_DEFECTO)
    return ConfiguracionMongo(
        region_id=region,
        host=host,
        puerto=_leer_puerto(entorno, f"API_MONGO_{nombre}_PUERTO"),
        base=base,
        usuario=_leer(entorno, "MONGO_USUARIO_API", USUARIO_POR_DEFECTO),
        base_de_autenticacion=_leer(entorno, "MONGO_AUTH_BASE", base),
        password=_leer(entorno, "MONGO_PASS_API"),
    )


def _cargar_controlador() -> Any:
    try:
        return importlib.import_module("pymongo")
    except ImportError as error:
        raise ConfiguracionInvalida(
            "pymongo", "no está instalado (pip install -r requirements.txt)"
        ) from error


class NodosMongo:
    """Los MongoDB de las tres regiones, vistos desde la API.

    Un ``MongoClient`` es seguro entre hilos y mantiene su propio pool de
    conexiones, así que se crea **uno por región** y se reutiliza. Se crea la
    primera vez que se necesita: si falta una variable, la API arranca igual
    y falla la primera lectura de esa región (``ConfiguracionInvalida``).
    """

    def __init__(
        self,
        entorno: Mapping[str, str] | None = None,
        *,
        controlador: Any = None,
    ) -> None:
        self._entorno = os.environ if entorno is None else entorno
        self._controlador = controlador
        self._clientes: dict[int, Any] = {}
        self._candado = threading.Lock()

    @property
    def controlador(self) -> Any:
        if self._controlador is None:
            self._controlador = _cargar_controlador()
        return self._controlador

    def coleccion(self, region_id: int) -> Any:
        """La colección de lecturas del MongoDB de la región."""
        region = validar_region(region_id)
        with self._candado:
            cliente = self._clientes.get(region)
            if cliente is None:
                config = configuracion_mongo(region, self._entorno)
                cliente = self.controlador.MongoClient(
                    host=config.host,
                    port=config.puerto,
                    username=config.usuario,
                    password=config.password,
                    authSource=config.base_de_autenticacion,
                    tz_aware=True,
                    appname="plantas-api",
                    serverSelectionTimeoutMS=MS_PARA_ELEGIR_SERVIDOR,
                    connectTimeoutMS=MS_PARA_CONECTAR,
                    socketTimeoutMS=MS_MAXIMO_POR_OPERACION,
                )
                self._clientes[region] = (cliente, config.base)
            cliente, base = self._clientes[region]
        return cliente[base][COLECCION]

    def cerrar(self) -> None:
        """Cierra los clientes (para apagar la API o limpiar pruebas)."""
        with self._candado:
            clientes, self._clientes = self._clientes, {}
        for cliente, _ in clientes.values():
            try:
                cliente.close()
            except Exception:  # nosec B110 (ya no hay nada que salvar)
                pass


# --- lecturas ----------------------------------------------------------------


def _a_milisegundos(momento: datetime) -> datetime:
    """El mismo instante recortado a milisegundos (lo que BSON puede
    guardar)."""
    return momento.replace(microsecond=momento.microsecond // 1000 * 1000)


def id_del_documento(sensor_id: UUID, momento: datetime) -> str:
    """``_id`` del documento: el sensor y el instante en milisegundos UTC.

    Dos lecturas del mismo sensor en el mismo instante tienen el mismo
    ``_id``: la segunda se rechaza como duplicado (B8 hace lo mismo con los
    archivos) y reintentar una escritura que sí llegó no la repite.
    """
    milisegundos = int(momento.astimezone(UTC).timestamp() * 1000)
    return f"{sensor_id}|{milisegundos}"


class RepositorioDeLecturas:
    """Guarda y lee lecturas en el MongoDB de su región."""

    def __init__(
        self,
        nodos: NodosMongo,
        *,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self._nodos = nodos
        self._esperar = esperar

    # --- guardar -----------------------------------------------------------

    def guardar_lectura(self, lectura: LecturaSensor) -> bool:
        """Guarda la lectura en el MongoDB de su región.

        Regresa ``True`` si es nueva y ``False`` si ya estaba (mismo sensor
        e instante). Si el nodo no responde tras los reintentos, lanza
        ``LecturaNoGuardada``.
        """
        region = lectura.region_id
        momento = _a_milisegundos(lectura.timestamp)
        documento = lectura.a_documento()
        documento["timestamp"] = momento
        documento["_id"] = id_del_documento(lectura.sensor_id, momento)
        errores = self._nodos.controlador.errors
        for intento in range(1, INTENTOS_AL_GUARDAR + 1):
            try:
                self._nodos.coleccion(region).insert_one(documento)
                return True
            except errores.DuplicateKeyError:
                return False
            except errores.ConnectionFailure:
                registro.warning(
                    "MongoDB de la región %s no respondió al guardar "
                    "(intento %s de %s)",
                    region,
                    intento,
                    INTENTOS_AL_GUARDAR,
                )
                if intento < INTENTOS_AL_GUARDAR:
                    self._esperar(SEGUNDOS_ENTRE_INTENTOS)
            except errores.PyMongoError as error:
                raise self._error_inesperado(error, region) from None
        raise LecturaNoGuardada(lectura.sensor_id, INTENTOS_AL_GUARDAR)

    # --- leer --------------------------------------------------------------

    def ultimas_lecturas_de_sensor(
        self,
        region_id: int,
        sensor_id: UUID | str,
        limite: int = LIMITE_POR_DEFECTO,
    ) -> list[LecturaSensor]:
        """Q8: las últimas lecturas de un sensor, la más nueva primero."""
        region = validar_region(region_id)
        sensor = validar_uuid(sensor_id, "sensor_id")
        filtro = {"sensor_id": str(sensor)}
        return self._buscar(
            region, filtro, [("timestamp", -1)], _validar_limite(limite)
        )

    def lecturas_de_planta(
        self,
        region_id: int,
        planta_id: UUID | str,
        desde: datetime,
        hasta: datetime,
        limite: int = LIMITE_POR_DEFECTO,
    ) -> list[LecturaSensor]:
        """Q9: las lecturas de una planta entre ``desde`` (incluida) y
        ``hasta`` (excluida), de la más vieja a la más nueva.

        Si hay más de ``limite``, se regresan las **más recientes** del rango.
        """
        region = validar_region(region_id)
        planta = validar_uuid(planta_id, "planta_id")
        _validar_rango(desde, hasta)
        filtro = {
            "planta_id": str(planta),
            "timestamp": {"$gte": desde, "$lt": hasta},
        }
        encontradas = self._buscar(
            region, filtro, [("timestamp", -1)], _validar_limite(limite)
        )
        encontradas.reverse()
        return encontradas

    def _buscar(
        self,
        region: int,
        filtro: dict[str, object],
        orden: list[tuple[str, int]],
        limite: int,
    ) -> list[LecturaSensor]:
        errores = self._nodos.controlador.errors
        for intento in range(1, INTENTOS_AL_LEER + 1):
            try:
                cursor = (
                    self._nodos.coleccion(region)
                    .find(filtro)
                    .sort(orden)
                    .limit(limite)
                )
                documentos = list(cursor)
                break
            except errores.ConnectionFailure:
                registro.warning(
                    "MongoDB de la región %s no respondió al leer "
                    "(intento %s de %s)",
                    region,
                    intento,
                    INTENTOS_AL_LEER,
                )
                if intento == INTENTOS_AL_LEER:
                    raise NodoNoDisponible(region, "MongoDB") from None
                self._esperar(SEGUNDOS_ENTRE_INTENTOS)
            except errores.PyMongoError as error:
                raise self._error_inesperado(error, region) from None
        return self._a_lecturas(documentos, region)

    @staticmethod
    def _a_lecturas(
        documentos: list[Mapping[str, object]], region: int
    ) -> list[LecturaSensor]:
        """Convierte los documentos; uno dañado se omite y se anota, para que
        un solo documento malo no deje sin gráficas a una planta."""
        lecturas: list[LecturaSensor] = []
        omitidos = 0
        for documento in documentos:
            try:
                lecturas.append(LecturaSensor.desde_documento(documento))
            except ErrorDeValidacion:
                omitidos += 1
        if omitidos:
            registro.warning(
                "Se omitieron %s documentos de lectura no válidos en la "
                "región %s",
                omitidos,
                region,
            )
        return lecturas

    @staticmethod
    def _error_inesperado(error: BaseException, region: int) -> Exception:
        # Solo el tipo: el mensaje de MongoDB puede traer datos o nombres.
        registro.error(
            "Error de MongoDB en la región %s (%s)",
            region,
            type(error).__name__,
        )
        return ErrorDeBaseDeDatos()


# --- validación de lo que pide el cliente ------------------------------------


def _validar_limite(limite: object) -> int:
    if (
        isinstance(limite, bool)
        or not isinstance(limite, int)
        or not 1 <= limite <= LIMITE_MAXIMO
    ):
        raise ValorFueraDeRango(
            f"El límite debe ser un entero de 1 a {LIMITE_MAXIMO}",
            "limite",
            limite,
        )
    return limite


def _fecha_con_zona(valor: object, campo: str) -> datetime:
    if not isinstance(valor, datetime):
        raise TipoDeDatoInvalido(
            f"{campo} debe ser una fecha con hora", campo, valor
        )
    if valor.tzinfo is None:
        raise FechaInvalida(f"{campo} debe incluir zona horaria", campo, valor)
    return valor


def _validar_rango(desde: object, hasta: object) -> None:
    primera = _fecha_con_zona(desde, "desde")
    ultima = _fecha_con_zona(hasta, "hasta")
    if ultima <= primera:
        raise FechaInvalida("hasta debe ser posterior a desde", "hasta", hasta)
    if (ultima - primera).days >= DIAS_MAXIMOS_POR_CONSULTA:
        raise FechaInvalida(
            f"El rango no puede ser de {DIAS_MAXIMOS_POR_CONSULTA} días o más",
            "hasta",
            hasta,
        )
