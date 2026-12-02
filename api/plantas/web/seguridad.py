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

from plantas.dominio.excepciones import TokenInvalido
from plantas.seguridad.tokens import DatosDelToken, ServicioDeTokens

# auto_error=False: el error lo da nuestro manejador, con el mismo formato
# y mensaje que cualquier otro 401.
_esquema = HTTPBearer(auto_error=False, description="Token de /sesion")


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
    return tokens.verificar(credenciales.credentials)
