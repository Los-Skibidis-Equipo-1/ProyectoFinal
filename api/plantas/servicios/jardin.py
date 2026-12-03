"""Plantas, cuidados, recordatorios y alertas de una persona (B10).

Todas las operaciones reciben ``region_id`` y ``usuario_id`` **del token**, no
de lo que mande el cliente, y solo tocan datos de esa persona: una planta o
una alerta ajena se comporta igual que una que no existe (nadie averigua qué
ids ajenos existen). Cada operación es una transacción en el nodo de la región
de la persona (``Nodos.transaccion``), con ``app.usuario_id`` fijado para la
auditoría.
"""

from datetime import date, datetime
from uuid import UUID

from plantas.datos.repositorio import (
    atender_alerta,
    cambiar_estatus_planta,
    insertar_planta,
    listar_alertas,
    listar_cuidados,
    listar_especies,
    listar_plantas,
    obtener_planta,
    proximo_riego,
    registrar_cuidado,
)
from plantas.dominio.alerta import Alerta
from plantas.dominio.cuidado import Cuidado
from plantas.dominio.especie import Especie
from plantas.dominio.excepciones import PlantaNoEncontrada
from plantas.dominio.planta import Planta
from plantas.servicios.nodos import Nodos


class ServicioDePlantas:
    """Lo que una persona hace con sus plantas."""

    def __init__(self, nodos: Nodos) -> None:
        self._nodos = nodos

    # --- catálogo -----------------------------------------------------------

    def listar_especies(
        self, region_id: int, usuario_id: UUID
    ) -> list[Especie]:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            return listar_especies(cursor)

    # --- plantas ------------------------------------------------------------

    def listar_plantas(self, region_id: int, usuario_id: UUID) -> list[Planta]:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            return listar_plantas(cursor, region_id, usuario_id)

    def obtener_planta(
        self, region_id: int, usuario_id: UUID, planta_id: UUID
    ) -> Planta:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            return self._de_la_persona(
                cursor, region_id, usuario_id, planta_id
            )

    def crear_planta(
        self,
        region_id: int,
        usuario_id: UUID,
        *,
        especie_id: int,
        apodo: str,
        tipo_espacio: str,
        ubicacion_descripcion: str | None = None,
        fecha_adquisicion: date | None = None,
    ) -> Planta:
        """Registra una planta nueva. Si la especie no existe, el error es
        ``ErrorDeValidacion`` (lo traduce la capa de datos)."""
        planta = Planta(
            region_id=region_id,
            usuario_id=usuario_id,
            especie_id=especie_id,
            apodo=apodo,
            tipo_espacio=tipo_espacio,
            ubicacion_descripcion=ubicacion_descripcion,
            fecha_adquisicion=fecha_adquisicion,
        )
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id
        ) as cursor:
            insertar_planta(cursor, planta)
        return planta

    def cambiar_estatus(
        self,
        region_id: int,
        usuario_id: UUID,
        planta_id: UUID,
        estatus: str,
    ) -> Planta:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id
        ) as cursor:
            planta = self._de_la_persona(
                cursor, region_id, usuario_id, planta_id
            )
            cambiar_estatus_planta(cursor, planta, estatus)
        return planta

    # --- cuidados y recordatorio -------------------------------------------

    def registrar_cuidado(
        self,
        region_id: int,
        usuario_id: UUID,
        planta_id: UUID,
        *,
        tipo: str,
        cantidad_ml: int | None = None,
        notas: str | None = None,
        fecha_hora: datetime | None = None,
    ) -> tuple[UUID, Cuidado]:
        """Anota un cuidado y regresa su id y el cuidado.

        Un riego atiende los recordatorios de riego pendientes de la planta.
        """
        # Se valida antes de abrir la conexión: un dato malo no la gasta.
        cuidado = Cuidado(
            region_id=region_id,
            planta_id=planta_id,
            tipo=tipo,
            fecha_hora=fecha_hora,
            cantidad_ml=cantidad_ml,
            notas=notas,
        )
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, planta_id=planta_id
        ) as cursor:
            self._de_la_persona(cursor, region_id, usuario_id, planta_id)
            cuidado_id = registrar_cuidado(cursor, cuidado)
        return cuidado_id, cuidado

    def listar_cuidados(
        self,
        region_id: int,
        usuario_id: UUID,
        planta_id: UUID,
        limite: int = 50,
    ) -> list[Cuidado]:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            self._de_la_persona(cursor, region_id, usuario_id, planta_id)
            return listar_cuidados(cursor, region_id, planta_id, limite)

    def proximo_riego(
        self, region_id: int, usuario_id: UUID, planta_id: UUID
    ) -> datetime | None:
        """Cuándo toca regar la planta: último riego + frecuencia (A5)."""
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            self._de_la_persona(cursor, region_id, usuario_id, planta_id)
            return proximo_riego(cursor, region_id, planta_id)

    # --- alertas ------------------------------------------------------------

    def listar_alertas(
        self,
        region_id: int,
        usuario_id: UUID,
        *,
        estado: str | None = None,
    ) -> list[Alerta]:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            return listar_alertas(cursor, region_id, usuario_id, estado=estado)

    def atender_alerta(
        self, region_id: int, usuario_id: UUID, alerta_id: UUID
    ) -> None:
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id
        ) as cursor:
            atender_alerta(cursor, region_id, alerta_id, usuario_id)

    # --- ayuda --------------------------------------------------------------

    @staticmethod
    def _de_la_persona(
        cursor: object, region_id: int, usuario_id: UUID, planta_id: UUID
    ) -> Planta:
        planta = obtener_planta(
            cursor, region_id, planta_id, usuario_id=usuario_id
        )
        if planta is None:
            raise PlantaNoEncontrada(planta_id, region_id)
        return planta
