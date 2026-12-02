"""Alerta que genera la base de datos cuando algo necesita atención."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class Alerta:
    """Una alerta de una planta (humedad baja o alta, riego pendiente...).

    Solo la crea la base de datos (trigger de A6) y la API únicamente la lee o
    la marca como atendida, así que es de solo lectura y no valida: lo que
    llega de PostgreSQL ya cumplió sus restricciones.
    """

    region_id: int
    alerta_id: UUID
    planta_id: UUID
    tipo: str
    mensaje: str
    fecha_generada: datetime
    estado: str
    fecha_atendida: datetime | None = None

    @property
    def atendida(self) -> bool:
        return self.estado == "atendida"
