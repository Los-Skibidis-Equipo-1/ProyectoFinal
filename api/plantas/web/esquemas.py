"""Esquemas (pydantic) de lo que entra y sale por HTTP (B10).

Entrada: **estrictos**. ``strict=True`` no convierte tipos (un ``"5"`` no
vale como entero ni un ``{"$ne": ""}`` como texto) y ``extra="forbid"``
rechaza campos que no existen. Con eso un objeto con operadores tipo NoSQL
(``$ne``, ``$gt``…) nunca llega a la capa de datos: se corta aquí con 422. Las
reglas de negocio (largos, formatos, opciones) las vuelve a validar el
dominio; aquí solo se acota el tamaño para no procesar textos enormes.

Salida: solo los campos que se quieren mostrar. Nunca el hash de la
contraseña ni el HMAC del correo.
"""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
)

# strict=True: sin conversiones de tipo. extra=forbid: sin campos de más.
_ESTRICTO = ConfigDict(strict=True, extra="forbid")

Texto = Annotated[str, Field(max_length=500)]


class _Entrada(BaseModel):
    model_config = _ESTRICTO


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- cuentas ----------------------------------------------------------------


class RegistroEntrada(_Entrada):
    nombre: Annotated[str, Field(max_length=80)]
    apellidos: Annotated[str, Field(max_length=120)]
    correo: Annotated[str, Field(max_length=254)]
    password: Annotated[str, Field(max_length=128)]
    estado_id: int


class SesionEntrada(_Entrada):
    correo: Annotated[str, Field(max_length=254)]
    password: Annotated[str, Field(max_length=128)]


class UsuarioSalida(_Salida):
    usuario_id: UUID
    region_id: int
    nombre: str
    apellidos: str
    correo: str
    estado_id: int
    rol: str


class SesionSalida(BaseModel):
    token: str
    tipo: str = "bearer"
    usuario: UsuarioSalida


# --- administración -------------------------------------------------------


class ActivoEntrada(_Entrada):
    activo: bool


class UsuarioAdminSalida(UsuarioSalida):
    activo: bool


# --- catálogo ---------------------------------------------------------------


class EspecieSalida(_Salida):
    especie_id: int | None
    nombre_cientifico: str
    nombre_comun: str
    frecuencia_riego_dias: int
    luz: str
    fuente: str
    cuidados: str | None = None


# --- plantas ----------------------------------------------------------------


class PlantaEntrada(_Entrada):
    especie_id: int
    apodo: Annotated[str, Field(max_length=80)]
    tipo_espacio: Annotated[str, Field(max_length=30)]
    ubicacion_descripcion: Annotated[str, Field(max_length=200)] | None = None
    fecha_adquisicion: date | None = Field(default=None, strict=False)


class EstatusEntrada(_Entrada):
    estatus: Annotated[str, Field(max_length=30)]


class PlantaSalida(_Salida):
    planta_id: UUID
    especie_id: int
    apodo: str
    tipo_espacio: str
    ubicacion_descripcion: str | None = None
    fecha_adquisicion: date | None = None
    estatus: str
    humedad_actual: float | None = None
    fecha_ultima_lectura: datetime | None = None
    tiene_sensor_humedad: bool = False


# --- cuidados ---------------------------------------------------------------


class CuidadoEntrada(_Entrada):
    tipo: Annotated[str, Field(max_length=30)]
    cantidad_ml: int | None = None
    notas: Texto | None = None
    fecha_hora: datetime | None = Field(default=None, strict=False)


class CuidadoSalida(_Salida):
    tipo: str
    fecha_hora: datetime
    cantidad_ml: int | None = None
    notas: str | None = None


class CuidadoCreado(BaseModel):
    cuidado_id: UUID
    planta_id: UUID
    tipo: str
    fecha_hora: datetime


class ProximoRiegoSalida(BaseModel):
    planta_id: UUID
    proximo_riego: datetime | None


# --- alertas ----------------------------------------------------------------


class AlertaSalida(_Salida):
    alerta_id: UUID
    planta_id: UUID
    tipo: str
    mensaje: str
    fecha_generada: datetime
    estado: str
    fecha_atendida: datetime | None = None


# --- errores ----------------------------------------------------------------


class ErrorSalida(BaseModel):
    """Forma de todos los errores: un mensaje y, a veces, el campo."""

    detalle: str
    campo: str | None = None


# --- lecturas ---------------------------------------------------------------


class LecturaSalida(_Salida):
    """Una lectura. Solo trae las medidas de su tipo (``humedad`` o
    ``ambiente``); las demás van en ``null``."""

    sensor_id: UUID
    tipo: str
    timestamp: datetime
    humedad_suelo_pct: float | None = None
    temperatura_c: float | None = None
    humedad_relativa_pct: float | None = None


def _solo_texto_iso(valor: object) -> object:
    """El instante llega como texto ISO 8601, no como número (epoch)."""
    if not isinstance(valor, str):
        raise ValueError("debe ser un texto con fecha y hora ISO 8601")
    return valor


InstanteConZona = Annotated[
    AwareDatetime, BeforeValidator(_solo_texto_iso), Field(strict=False)
]


class LecturaEntrada(_Entrada):
    """Lo que manda un sensor. Solo las medidas de su tipo (humedad: la del
    suelo; ambiente: temperatura y humedad relativa) y, si quiere, el
    instante de la medición. Nunca la planta, la región ni el sensor: salen de
    la credencial y de la base."""

    timestamp: InstanteConZona | None = None
    humedad_suelo_pct: Annotated[float, Field(allow_inf_nan=False)] | None = (
        None
    )
    temperatura_c: Annotated[float, Field(allow_inf_nan=False)] | None = None
    humedad_relativa_pct: (
        Annotated[float, Field(allow_inf_nan=False)] | None
    ) = None


class IngestaSalida(_Salida):
    guardada: bool
    planta_actualizada: bool
