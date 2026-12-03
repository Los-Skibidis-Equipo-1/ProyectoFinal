"""Autenticación de las peticiones (B10): el token Bearer.

``sesion_actual`` lee la cabecera ``Authorization: Bearer <token>``, verifica
la firma y la vigencia y regresa ``DatosDelToken``. La región y el usuario que
usan las rutas salen **del token**, nunca de la ruta ni del cuerpo: nadie
puede pedir los datos de otra persona cambiando un id.

El token dura 7 días y no se puede revocar (decisión de B6): una cuenta
desactivada o un rol cambiado se nota hasta que venza. Las operaciones de
administración (B11) vuelven a leer el rol de la base de datos.
"""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from plantas.dominio.excepciones import AccesoDenegado, TokenInvalido
from plantas.seguridad.tokens import DatosDelToken, ServicioDeTokens

# auto_error=False: el error lo da nuestro manejador, con el mismo formato
# y mensaje que cualquier otro 401.
_esquema = HTTPBearer(auto_error=False, description="Token de /sesion")
_esquema_de_dispositivo = HTTPBearer(
    auto_error=False,
    scheme_name="Dispositivo",
    description="Credencial de un sensor (python -m "
    "plantas.seguridad.dispositivos)",
)


def sesion_actual(
    peticion: Request,
    credenciales: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_esquema)
    ],
) -> DatosDelToken:
    """Los datos del token de la petición, o 401 si falta o no vale."""
    if credenciales is None:
        raise TokenInvalido
    tokens: ServicioDeTokens = peticion.app.state.servicios.tokens
    datos = tokens.verificar(credenciales.credentials)
    # Para la bitácora de accesos (B13): quién hizo la petición.
    peticion.state.usuario_id = datos.usuario_id
    peticion.state.region_id = datos.region_id
    return datos


def administrador_actual(
    peticion: Request,
    sesion: Annotated[DatosDelToken, Depends(sesion_actual)],
) -> DatosDelToken:
    """Solo pasa un administrador, comprobado **contra la base de datos**.

    1. Si el token dice que no es administrador, 403 sin consultar nada: un
       usuario común no puede darse el rol.
    2. Si el token dice que sí, se vuelve a leer el rol en la base: un token
       de 7 días no puede conservar un permiso que ya se quitó, ni a una
       cuenta desactivada o borrada (401).
    """
    if not sesion.es_admin:
        raise AccesoDenegado
    servicios = peticion.app.state.servicios
    servicios.administracion.exigir_admin(sesion.region_id, sesion.usuario_id)
    return sesion


def credencial_de_dispositivo(
    credenciales: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_esquema_de_dispositivo)
    ],
) -> str:
    """El texto de la credencial de dispositivo, o 401 si no viene.

    Aquí solo se exige que venga; quien la comprueba es el servicio de
    ingesta, que además revisa en la base que el sensor siga activo.
    """
    if credenciales is None:
        raise TokenInvalido
    return credenciales.credentials
