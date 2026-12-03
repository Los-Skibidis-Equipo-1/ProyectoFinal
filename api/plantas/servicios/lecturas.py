"""Lecturas de sensores de una planta (B14).

Las lecturas viven en MongoDB, pero **de quién es la planta** lo sabe
PostgreSQL. Por eso cada consulta tiene dos pasos y en este orden:

1. En PostgreSQL (nodo de la región de la persona): la planta es de esa
   persona. Si no, ``PlantaNoEncontrada``: una planta ajena se comporta igual
   que una que no existe, y MongoDB ni se consulta.
2. En el MongoDB de la región: las lecturas de esa planta.

La región y la persona salen del token, nunca de lo que mande el cliente.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from plantas.datos.mongo import LIMITE_POR_DEFECTO, RepositorioDeLecturas
from plantas.datos.repositorio import obtener_planta
from plantas.dominio.excepciones import PlantaNoEncontrada
from plantas.dominio.lecturas import LecturaSensor
from plantas.servicios.nodos import Nodos

# Si no se pide un rango, las últimas 24 horas.
HORAS_POR_DEFECTO = 24


class ServicioDeLecturas:
    """Lo que una persona consulta de las lecturas de sus plantas."""

    def __init__(
        self,
        nodos: Nodos,
        repositorio: RepositorioDeLecturas,
        *,
        ahora: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._nodos = nodos
        self._repositorio = repositorio
        self._ahora = ahora

    def de_la_planta(
        self,
        region_id: int,
        usuario_id: UUID,
        planta_id: UUID,
        *,
        desde: datetime | None = None,
        hasta: datetime | None = None,
        limite: int = LIMITE_POR_DEFECTO,
    ) -> list[LecturaSensor]:
        """Lecturas de una planta de la persona, de la más vieja a la más
        nueva. Sin ``desde`` y ``hasta``, las últimas 24 horas."""
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            planta = obtener_planta(
                cursor, region_id, planta_id, usuario_id=usuario_id
            )
        if planta is None:
            raise PlantaNoEncontrada(planta_id, region_id)
        if hasta is None:
            hasta = self._ahora()
        if desde is None:
            desde = hasta - timedelta(hours=HORAS_POR_DEFECTO)
        return self._repositorio.lecturas_de_planta(
            region_id, planta_id, desde, hasta, limite
        )
