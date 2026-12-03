"""Ingesta de lecturas de sensores (B15).

Un sensor manda una lectura con su credencial de dispositivo. Los pasos, en
este orden y por una razón cada uno:

1. **Credencial** (HMAC): dice qué sensor y qué región. No se acepta ningún
   dato de identidad en el cuerpo: ni ``planta_id``, ni ``region_id``, ni
   ``sensor_id``.
2. **PostgreSQL (solo lectura)**: el sensor existe, está activo y su planta
   también. De ahí salen la planta, el tipo de sensor y la dueña. Un sensor
   desconocido o desactivado es un 401 igual que una credencial mala: no se
   revela cuáles sensores existen, y así se **revoca** un dispositivo.
3. **Validación**: se arma la lectura con las reglas del dominio (rangos,
   fecha con zona horaria y no futura). Solo se aceptan las medidas del tipo
   del sensor.
4. **MongoDB**: se guarda la lectura (idempotente, con reintentos).
5. **PostgreSQL (escritura)**: solo si la lectura es de humedad del suelo, se
   actualiza ``planta.humedad_actual`` y ``fecha_ultima_lectura``. **Sobre ese
   UPDATE se dispara el trigger de alertas (A6)**: la API nunca inserta una
   alerta. Va después de MongoDB para que la planta no muestre una lectura
   que no quedó guardada.

Si el paso 5 falla, la lectura ya está en MongoDB y el sensor reintenta: el
reintento se ve como duplicado en el paso 4 (``guardada = False``) pero el
paso 5 se ejecuta otra vez, y como solo cambia la planta si la lectura es más
nueva, repetirlo no hace daño.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from plantas.datos.mongo import RepositorioDeLecturas
from plantas.datos.repositorio import (
    actualizar_humedad_de_planta,
    obtener_sensor_para_ingesta,
)
from plantas.dominio.excepciones import (
    OpcionNoPermitida,
    PlantaInactiva,
    TokenInvalido,
)
from plantas.dominio.lecturas import (
    LecturaAmbiente,
    LecturaHumedad,
    LecturaSensor,
)
from plantas.seguridad.dispositivos import CredencialesDeDispositivo
from plantas.servicios.nodos import Nodos

# Un sensor con el reloj unos segundos adelantado no debe perder lecturas.
TOLERANCIA_DE_RELOJ = timedelta(seconds=60)

# Medidas que acepta cada tipo de sensor (los nombres del documento).
MEDIDAS_POR_TIPO = {
    "humedad": ("humedad_suelo_pct",),
    "ambiente": ("temperatura_c", "humedad_relativa_pct"),
}
_CLASES = {"humedad": LecturaHumedad, "ambiente": LecturaAmbiente}


@dataclass(frozen=True)
class ResultadoDeIngesta:
    """Qué pasó con la lectura."""

    guardada: bool  # False: ya estaba (mismo sensor y mismo instante)
    planta_actualizada: bool  # True: cambió planta.humedad_actual


class ServicioDeIngesta:
    """Recibe lecturas de sensores y las deja donde corresponde."""

    def __init__(
        self,
        nodos: Nodos,
        repositorio: RepositorioDeLecturas,
        credenciales: CredencialesDeDispositivo,
        *,
        ahora: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._nodos = nodos
        self._repositorio = repositorio
        self._credenciales = credenciales
        self._ahora = ahora

    def registrar(
        self, credencial: object, datos: Mapping[str, object]
    ) -> ResultadoDeIngesta:
        """Valida y guarda una lectura. Ver el módulo para los pasos."""
        identidad = self._credenciales.verificar(credencial)
        region = identidad.region_id

        with self._nodos.transaccion(region, solo_lectura=True) as cursor:
            sensor = obtener_sensor_para_ingesta(
                cursor, region, identidad.sensor_id
            )
        if sensor is None or not sensor.activo:
            raise TokenInvalido
        if sensor.estatus_de_la_planta != "activa":
            raise PlantaInactiva(sensor.planta_id, sensor.estatus_de_la_planta)

        lectura = self._armar_lectura(
            region, identidad.sensor_id, sensor.planta_id, sensor.tipo, datos
        )

        guardada = self._repositorio.guardar_lectura(lectura)

        humedad = lectura.humedad_para_planta()
        actualizada = False
        if humedad is not None:
            with self._nodos.transaccion(
                region, usuario_id=sensor.usuario_id
            ) as cursor:
                actualizada = actualizar_humedad_de_planta(
                    cursor,
                    region,
                    sensor.planta_id,
                    humedad,
                    lectura.timestamp,
                )
        return ResultadoDeIngesta(guardada, actualizada)

    def _armar_lectura(
        self,
        region: int,
        sensor_id: object,
        planta_id: object,
        tipo: str,
        datos: Mapping[str, object],
    ) -> LecturaSensor:
        permitidos = {"timestamp", *MEDIDAS_POR_TIPO[tipo]}
        sobran = sorted(set(datos) - permitidos)
        if sobran:
            raise OpcionNoPermitida(
                f"Un sensor de {tipo} no manda: {', '.join(sobran)}",
                sobran[0],
                None,
            )
        ahora = self._ahora()
        momento = datos.get("timestamp")
        if momento is None:
            momento = ahora
        medidas = {campo: datos.get(campo) for campo in MEDIDAS_POR_TIPO[tipo]}
        return _CLASES[tipo](
            sensor_id=sensor_id,  # type: ignore[arg-type]
            planta_id=planta_id,  # type: ignore[arg-type]
            region_id=region,
            timestamp=momento,  # type: ignore[arg-type]
            ahora=ahora + TOLERANCIA_DE_RELOJ,
            **medidas,  # type: ignore[arg-type]
        )
