"""Operaciones de administración (B11).

Solo las usa la capa web después de comprobar, **con una lectura nueva de la
base**, que quien llama sigue siendo administrador. El rol del token puede
estar viejo (dura 7 días y no se revoca, decisión de B6), así que no basta.

Un administrador puede actuar sobre cualquier región: cada operación abre la
transacción en el nodo de la región pedida. Todas fijan ``app.usuario_id`` con
el administrador, para que la auditoría diga quién hizo el cambio.
"""

from uuid import UUID

from plantas.datos.repositorio import (
    cambiar_activo_usuario,
    listar_usuarios,
    obtener_usuario,
)
from plantas.dominio.excepciones import (
    AccesoDenegado,
    CredencialesInvalidas,
    ErrorDeValidacion,
)
from plantas.dominio.usuario import Usuario
from plantas.dominio.validaciones import validar_region
from plantas.servicios.nodos import Nodos


class ServicioDeAdministracion:
    def __init__(self, nodos: Nodos) -> None:
        self._nodos = nodos

    def exigir_admin(self, region_id: int, usuario_id: UUID) -> Usuario:
        """Regresa al administrador, leído ahora de la base.

        - La cuenta ya no existe o está desactivada: ``CredencialesInvalidas``
          (401), igual que en cualquier otra ruta.
        - Existe pero su rol hoy no es administrador: ``AccesoDenegado`` (403),
          aunque el token diga que lo es.
        """
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            usuario = obtener_usuario(cursor, region_id, usuario_id)
        if usuario is None or not usuario.activo:
            raise CredencialesInvalidas
        if usuario.rol != "admin":
            raise AccesoDenegado
        return usuario

    def listar_usuarios(self, admin_id: UUID, region_id: int) -> list[Usuario]:
        """Los usuarios de una región (la validación de la región va antes)."""
        region = validar_region(region_id)
        with self._nodos.transaccion(
            region, usuario_id=admin_id, solo_lectura=True
        ) as cursor:
            return listar_usuarios(cursor, region)

    def cambiar_activo(
        self,
        admin_id: UUID,
        region_id: int,
        usuario_id: UUID,
        activo: bool,
    ) -> None:
        """Activa o desactiva una cuenta. Nadie desactiva la suya: un
        administrador podría dejar el sistema sin administradores."""
        region = validar_region(region_id)
        if not activo and usuario_id == admin_id:
            raise ErrorDeValidacion(
                "No puedes desactivar tu propia cuenta", "activo"
            )
        with self._nodos.transaccion(region, usuario_id=admin_id) as cursor:
            cambiar_activo_usuario(cursor, region, usuario_id, activo)
