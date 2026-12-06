"""Plantas, cuidados, recordatorios y alertas de una persona (B10).

Todas las operaciones reciben ``region_id`` y ``usuario_id`` **del token**, no
de lo que mande el cliente, y solo tocan datos de esa persona: una planta o
una alerta ajena se comporta igual que una que no existe (nadie averigua qué
ids ajenos existen). Cada operación es una transacción en el nodo de la región
de la persona (``Nodos.transaccion``), con ``app.usuario_id`` fijado para la
auditoría.

Las notas de un cuidado (``cuidado.notas``) son texto libre y pueden traer
datos personales, así que se guardan **cifradas** (B18, AES-256-GCM): el
servicio las cifra antes de llegar al repositorio y las descifra al leerlas.
La base de datos y sus respaldos solo ven el token ``c1.…``.
"""

import logging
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
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    DescifradoFallido,
    PlantaNoEncontrada,
    ValorFueraDeRango,
)
from plantas.dominio.planta import Planta
from plantas.seguridad.cifrado import PREFIJO, Cifrador
from plantas.servicios.nodos import Nodos

registro = logging.getLogger(__name__)

# Contexto del cifrado: se le agrega la planta, así una nota cifrada copiada
# a otra planta (o a otra columna) ya no se puede descifrar.
CONTEXTO_NOTAS = "cuidado.notas"
# La columna cuidado.notas es varchar(500). Un texto de n bytes se vuelve un
# token de 3 + ceil(4 * (n + 28) / 3) caracteres (prefijo "c1.", nonce de 12
# bytes y etiqueta de 16); con n = 344 mide 499 y con 345 ya pasa de 500.
NOTAS_BYTES_MAXIMO = 344
# Lo que se muestra si una nota cifrada no se puede descifrar (llave distinta
# o dato alterado): la lista de cuidados no se cae por una sola nota.
NOTA_ILEGIBLE = "[nota no disponible]"


class ServicioDePlantas:
    """Lo que una persona hace con sus plantas."""

    def __init__(self, nodos: Nodos, cifrador: Cifrador | None = None) -> None:
        self._nodos = nodos
        # Sin cifrador no se guarda ninguna nota (nunca en texto): ver
        # _proteger_notas.
        self._cifrador = cifrador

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
        # Lo que se guarda lleva la nota cifrada; lo que se regresa, no.
        guardado = self._proteger_notas(cuidado)
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, planta_id=planta_id
        ) as cursor:
            self._de_la_persona(cursor, region_id, usuario_id, planta_id)
            cuidado_id = registrar_cuidado(cursor, guardado)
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
            cuidados = listar_cuidados(cursor, region_id, planta_id, limite)
        return [self._revelar_notas(cuidado) for cuidado in cuidados]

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

    def _proteger_notas(self, cuidado: Cuidado) -> Cuidado:
        """El mismo cuidado con la nota cifrada (o igual si no hay nota)."""
        if cuidado.notas is None:
            return cuidado
        if len(cuidado.notas.encode("utf-8")) > NOTAS_BYTES_MAXIMO:
            raise ValorFueraDeRango(
                "las notas no pueden pasar de "
                f"{NOTAS_BYTES_MAXIMO} bytes (unas 300 letras; los acentos "
                "y los emojis ocupan más)",
                "notas",
            )
        if self._cifrador is None:
            # Mejor negarse que guardar una nota en texto.
            raise ConfiguracionInvalida(
                "CIFRADO_LLAVE", "no está definida; no se guardan notas"
            )
        token = self._cifrador.cifrar(
            cuidado.notas, _contexto_de_notas(cuidado.planta_id)
        )
        return _con_notas(cuidado, token)

    def _revelar_notas(self, cuidado: Cuidado) -> Cuidado:
        """El mismo cuidado con la nota descifrada.

        Una nota que no empieza con ``c1.`` es de antes del cifrado (texto
        normal) y se deja como está.
        """
        notas = cuidado.notas
        if notas is None or not notas.startswith(f"{PREFIJO}."):
            return cuidado
        if self._cifrador is None:
            raise ConfiguracionInvalida(
                "CIFRADO_LLAVE", "no está definida; no se leen notas"
            )
        try:
            texto = self._cifrador.descifrar(
                notas, _contexto_de_notas(cuidado.planta_id)
            )
        except DescifradoFallido:
            # Se avisa en el registro (sin el contenido) y se sigue.
            registro.warning(
                "nota ilegible en el cuidado %s: llave distinta o dato "
                "alterado",
                cuidado.cuidado_id,
            )
            texto = NOTA_ILEGIBLE
        return _con_notas(cuidado, texto)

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


def _contexto_de_notas(planta_id: UUID) -> str:
    return f"{CONTEXTO_NOTAS}|{planta_id}"


def _con_notas(cuidado: Cuidado, notas: str) -> Cuidado:
    """Copia de un cuidado (que es inmutable) con otras notas."""
    return Cuidado(
        region_id=cuidado.region_id,
        cuidado_id=cuidado.cuidado_id,
        planta_id=cuidado.planta_id,
        tipo=cuidado.tipo,
        fecha_hora=cuidado.fecha_hora,
        cantidad_ml=cuidado.cantidad_ml,
        notas=notas,
    )
