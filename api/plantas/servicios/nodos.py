"""Acceso a los tres nodos de PostgreSQL (B10).

``Nodos.transaccion`` abre una conexión al nodo de una región, corre un
bloque de todo o nada (``plantas.datos.postgres.transaccion``) y cierra la
conexión. Cada petición abre y cierra la suya; no hay pool todavía (D-02).
"""

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any
from uuid import UUID

from plantas.datos.postgres import (
    NODOS,
    conexion_a,
    region_del_escritor,
    transaccion,
)

REGIONES = tuple(NODOS)


class Nodos:
    """Los nodos de la base de datos, vistos desde la API."""

    def __init__(
        self,
        entorno: Mapping[str, str] | None = None,
        *,
        controlador: Any = None,
    ) -> None:
        self._entorno = os.environ if entorno is None else entorno
        self._controlador = controlador

    @property
    def escritor(self) -> int:
        """Región del nodo que escribe las tablas globales y el directorio."""
        return region_del_escritor(self._entorno)

    @property
    def regiones(self) -> tuple[int, ...]:
        return REGIONES

    @contextmanager
    def transaccion(
        self,
        region_id: int,
        *,
        usuario_id: UUID | str | None = None,
        solo_lectura: bool = False,
        plazo_commit: float | None = None,
        planta_id: UUID | None = None,
    ) -> Iterator[Any]:
        """Un cursor dentro de una transacción en el nodo de ``region_id``."""
        with conexion_a(
            region_id, self._entorno, controlador=self._controlador
        ) as conexion:
            with transaccion(
                conexion,
                region_id=region_id,
                usuario_id=usuario_id,
                solo_lectura=solo_lectura,
                plazo_commit=plazo_commit,
                planta_id=planta_id,
            ) as cursor:
                yield cursor
