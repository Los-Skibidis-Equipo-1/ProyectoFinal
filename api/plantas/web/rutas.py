"""Rutas de la API (B10).

Cada ruta es corta: valida la forma de la entrada (esquemas), llama a un
servicio con la región y el usuario **del token** y da forma a la respuesta.
Las rutas son síncronas a propósito: la conexión a PostgreSQL bloquea y
FastAPI corre las funciones ``def`` en un hilo aparte, sin frenar el resto.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Path,
    Query,
    Request,
    Response,
    status,
)

from plantas.datos.mongo import LIMITE_MAXIMO, LIMITE_POR_DEFECTO
from plantas.dominio.excepciones import ConfiguracionInvalida
from plantas.seguridad.tokens import DatosDelToken
from plantas.web import esquemas as e
from plantas.web.seguridad import (
    administrador_actual,
    credencial_de_dispositivo,
    sesion_actual,
)

if TYPE_CHECKING:
    from plantas.web.aplicacion import Servicios

router = APIRouter()

Sesion = Annotated[DatosDelToken, Depends(sesion_actual)]
Administrador = Annotated[DatosDelToken, Depends(administrador_actual)]
Dispositivo = Annotated[str, Depends(credencial_de_dispositivo)]

_RESPUESTAS_PRIVADAS = {
    401: {"model": e.ErrorSalida, "description": "Falta o no vale el token"},
}
_RESPUESTAS_DE_PLANTA = {
    **_RESPUESTAS_PRIVADAS,
    404: {"model": e.ErrorSalida, "description": "No existe o no es tuya"},
}


def _servicios(peticion: Request) -> "Servicios":
    return peticion.app.state.servicios


@router.get("/salud", tags=["sistema"], summary="¿La API está viva?")
def salud() -> dict[str, str]:
    """No toca la base de datos: solo dice que el proceso responde."""
    return {"estado": "ok"}


# --- cuentas ----------------------------------------------------------------


@router.post(
    "/registro",
    tags=["cuentas"],
    status_code=status.HTTP_201_CREATED,
    response_model=e.UsuarioSalida,
    summary="Crear una cuenta",
    responses={
        409: {"model": e.ErrorSalida, "description": "Correo ya registrado"},
        503: {"model": e.ErrorSalida, "description": "Un nodo no responde"},
    },
)
def registrar(datos: e.RegistroEntrada, peticion: Request):
    cuentas = _servicios(peticion).cuentas
    peticion.state.huella_correo = cuentas.huella_de_correo(datos.correo)
    return cuentas.registrar(
        nombre=datos.nombre,
        apellidos=datos.apellidos,
        correo=datos.correo,
        password=datos.password,
        estado_id=datos.estado_id,
    )


@router.post(
    "/sesion",
    tags=["cuentas"],
    response_model=e.SesionSalida,
    summary="Iniciar sesión",
    responses={401: {"model": e.ErrorSalida, "description": "Credenciales"}},
)
def iniciar_sesion(datos: e.SesionEntrada, peticion: Request):
    cuentas = _servicios(peticion).cuentas
    peticion.state.huella_correo = cuentas.huella_de_correo(datos.correo)
    token, usuario = cuentas.iniciar_sesion(datos.correo, datos.password)
    return {"token": token, "tipo": "bearer", "usuario": usuario}


@router.get(
    "/yo",
    tags=["cuentas"],
    response_model=e.UsuarioSalida,
    summary="Mi perfil",
    responses=_RESPUESTAS_PRIVADAS,
)
def mi_perfil(sesion: Sesion, peticion: Request):
    return _servicios(peticion).cuentas.obtener_perfil(
        sesion.region_id, sesion.usuario_id
    )


# --- catálogo ---------------------------------------------------------------


@router.get(
    "/especies",
    tags=["catálogo"],
    response_model=list[e.EspecieSalida],
    summary="Catálogo de especies",
    responses=_RESPUESTAS_PRIVADAS,
)
def especies(sesion: Sesion, peticion: Request):
    return _servicios(peticion).jardin.listar_especies(
        sesion.region_id, sesion.usuario_id
    )


# --- plantas ----------------------------------------------------------------


@router.get(
    "/plantas",
    tags=["plantas"],
    response_model=list[e.PlantaSalida],
    summary="Mis plantas",
    responses=_RESPUESTAS_PRIVADAS,
)
def mis_plantas(sesion: Sesion, peticion: Request):
    return _servicios(peticion).jardin.listar_plantas(
        sesion.region_id, sesion.usuario_id
    )


@router.post(
    "/plantas",
    tags=["plantas"],
    status_code=status.HTTP_201_CREATED,
    response_model=e.PlantaSalida,
    summary="Registrar una planta",
    responses=_RESPUESTAS_PRIVADAS,
)
def crear_planta(datos: e.PlantaEntrada, sesion: Sesion, peticion: Request):
    return _servicios(peticion).jardin.crear_planta(
        sesion.region_id,
        sesion.usuario_id,
        especie_id=datos.especie_id,
        apodo=datos.apodo,
        tipo_espacio=datos.tipo_espacio,
        ubicacion_descripcion=datos.ubicacion_descripcion,
        fecha_adquisicion=datos.fecha_adquisicion,
    )


@router.get(
    "/plantas/{planta_id}",
    tags=["plantas"],
    response_model=e.PlantaSalida,
    summary="Una de mis plantas",
    responses=_RESPUESTAS_DE_PLANTA,
)
def una_planta(planta_id: UUID, sesion: Sesion, peticion: Request):
    return _servicios(peticion).jardin.obtener_planta(
        sesion.region_id, sesion.usuario_id, planta_id
    )


@router.patch(
    "/plantas/{planta_id}/estatus",
    tags=["plantas"],
    response_model=e.PlantaSalida,
    summary="Cambiar el estatus de una planta",
    responses=_RESPUESTAS_DE_PLANTA,
)
def cambiar_estatus(
    planta_id: UUID,
    datos: e.EstatusEntrada,
    sesion: Sesion,
    peticion: Request,
):
    return _servicios(peticion).jardin.cambiar_estatus(
        sesion.region_id, sesion.usuario_id, planta_id, datos.estatus
    )


# --- cuidados y recordatorio -----------------------------------------------


@router.post(
    "/plantas/{planta_id}/cuidados",
    tags=["cuidados"],
    status_code=status.HTTP_201_CREATED,
    response_model=e.CuidadoCreado,
    summary="Anotar un cuidado (riego, poda…)",
    responses={
        **_RESPUESTAS_DE_PLANTA,
        409: {
            "model": e.ErrorSalida,
            "description": "La planta no está activa",
        },
    },
)
def anotar_cuidado(
    planta_id: UUID,
    datos: e.CuidadoEntrada,
    sesion: Sesion,
    peticion: Request,
):
    cuidado_id, cuidado = _servicios(peticion).jardin.registrar_cuidado(
        sesion.region_id,
        sesion.usuario_id,
        planta_id,
        tipo=datos.tipo,
        cantidad_ml=datos.cantidad_ml,
        notas=datos.notas,
        fecha_hora=datos.fecha_hora,
    )
    return {
        "cuidado_id": cuidado_id,
        "planta_id": planta_id,
        "tipo": cuidado.tipo,
        "fecha_hora": cuidado.fecha_hora,
    }


@router.get(
    "/plantas/{planta_id}/cuidados",
    tags=["cuidados"],
    response_model=list[e.CuidadoSalida],
    summary="Historial de cuidados",
    responses=_RESPUESTAS_DE_PLANTA,
)
def cuidados(
    planta_id: UUID,
    sesion: Sesion,
    peticion: Request,
    limite: Annotated[int, Query(ge=1, le=200)] = 50,
):
    return _servicios(peticion).jardin.listar_cuidados(
        sesion.region_id, sesion.usuario_id, planta_id, limite
    )


@router.get(
    "/plantas/{planta_id}/proximo-riego",
    tags=["cuidados"],
    response_model=e.ProximoRiegoSalida,
    summary="Recordatorio: cuándo toca regar",
    responses=_RESPUESTAS_DE_PLANTA,
)
def proximo_riego(planta_id: UUID, sesion: Sesion, peticion: Request):
    cuando = _servicios(peticion).jardin.proximo_riego(
        sesion.region_id, sesion.usuario_id, planta_id
    )
    return {"planta_id": planta_id, "proximo_riego": cuando}


# --- lecturas de sensores (MongoDB) ------------------------------------------


@router.get(
    "/plantas/{planta_id}/lecturas",
    tags=["lecturas"],
    response_model=list[e.LecturaSalida],
    summary="Lecturas de los sensores de una planta",
    responses={
        **_RESPUESTAS_DE_PLANTA,
        503: {"model": e.ErrorSalida, "description": "Un nodo no responde"},
    },
)
def lecturas_de_la_planta(
    planta_id: UUID,
    sesion: Sesion,
    peticion: Request,
    desde: Annotated[
        datetime | None,
        Query(description="Inicio del rango, con zona horaria (ISO 8601)"),
    ] = None,
    hasta: Annotated[
        datetime | None,
        Query(description="Fin del rango (no incluido), con zona horaria"),
    ] = None,
    limite: Annotated[
        int, Query(ge=1, le=LIMITE_MAXIMO, description="Máximo a devolver")
    ] = LIMITE_POR_DEFECTO,
):
    """De la más vieja a la más nueva. Sin ``desde`` y ``hasta``, las
    últimas 24 horas. Si hay más de ``limite``, las más recientes."""
    servicio = _servicios(peticion).lecturas
    if servicio is None:
        raise ConfiguracionInvalida("lecturas", "no está configurado")
    return servicio.de_la_planta(
        sesion.region_id,
        sesion.usuario_id,
        planta_id,
        desde=desde,
        hasta=hasta,
        limite=limite,
    )


# --- ingesta de lecturas (sensores) -----------------------------------------


@router.post(
    "/lecturas",
    tags=["ingesta"],
    response_model=e.IngestaSalida,
    status_code=status.HTTP_201_CREATED,
    summary="Un sensor manda una lectura",
    responses={
        200: {
            "model": e.IngestaSalida,
            "description": "La lectura ya estaba guardada",
        },
        401: {
            "model": e.ErrorSalida,
            "description": "Credencial de dispositivo mala, o sensor "
            "desactivado",
        },
        409: {
            "model": e.ErrorSalida,
            "description": "La planta no está activa",
        },
        503: {"model": e.ErrorSalida, "description": "Un nodo no responde"},
    },
)
def recibir_lectura(
    cuerpo: e.LecturaEntrada,
    credencial: Dispositivo,
    peticion: Request,
    respuesta: Response,
):
    """Con la credencial del sensor (no un token de persona). La planta y la
    región salen de la base. Si es humedad del suelo, se actualiza la planta y
    el trigger de la base crea la alerta si hace falta."""
    servicio = _servicios(peticion).ingesta
    if servicio is None:
        raise ConfiguracionInvalida("ingesta", "no está configurada")
    resultado = servicio.registrar(
        credencial, cuerpo.model_dump(exclude_none=True)
    )
    if not resultado.guardada:
        respuesta.status_code = status.HTTP_200_OK
    return resultado


# --- alertas ----------------------------------------------------------------


@router.get(
    "/alertas",
    tags=["alertas"],
    response_model=list[e.AlertaSalida],
    summary="Mis alertas",
    responses=_RESPUESTAS_PRIVADAS,
)
def alertas(
    sesion: Sesion,
    peticion: Request,
    estado: Annotated[str | None, Query(max_length=30)] = None,
):
    return _servicios(peticion).jardin.listar_alertas(
        sesion.region_id, sesion.usuario_id, estado=estado
    )


@router.post(
    "/alertas/{alerta_id}/atender",
    tags=["alertas"],
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Marcar una alerta como atendida",
    responses={
        **_RESPUESTAS_PRIVADAS,
        404: {
            "model": e.ErrorSalida,
            "description": "No existe o ya se atendió",
        },
    },
)
def atender_alerta(alerta_id: UUID, sesion: Sesion, peticion: Request) -> None:
    _servicios(peticion).jardin.atender_alerta(
        sesion.region_id, sesion.usuario_id, alerta_id
    )


# --- administración (solo rol admin, releído de la base) ---------------------

_RESPUESTAS_DE_ADMIN = {
    **_RESPUESTAS_PRIVADAS,
    403: {"model": e.ErrorSalida, "description": "No eres administrador"},
}


@router.get(
    "/admin/regiones/{region_id}/usuarios",
    tags=["administración"],
    response_model=list[e.UsuarioAdminSalida],
    summary="Usuarios de una región (hasta 200)",
    responses=_RESPUESTAS_DE_ADMIN,
)
def admin_listar_usuarios(
    region_id: Annotated[int, Path(ge=1, le=3)],
    sesion: Administrador,
    peticion: Request,
):
    return _servicios(peticion).administracion.listar_usuarios(
        sesion.usuario_id, region_id
    )


@router.patch(
    "/admin/regiones/{region_id}/usuarios/{usuario_id}",
    tags=["administración"],
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Activar o desactivar una cuenta",
    responses={
        **_RESPUESTAS_DE_ADMIN,
        404: {"model": e.ErrorSalida, "description": "El usuario no existe"},
    },
)
def admin_cambiar_activo(
    region_id: Annotated[int, Path(ge=1, le=3)],
    usuario_id: UUID,
    datos: e.ActivoEntrada,
    sesion: Administrador,
    peticion: Request,
) -> None:
    _servicios(peticion).administracion.cambiar_activo(
        sesion.usuario_id, region_id, usuario_id, datos.activo
    )
