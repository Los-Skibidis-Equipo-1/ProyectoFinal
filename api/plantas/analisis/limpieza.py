"""Limpieza de lecturas de sensores con pandas (B8).

Toma el CSV de lecturas (las columnas de ``COLUMNAS_LECTURAS``, B7), corrige
lo que se puede corregir sin inventar datos, descarta lo que no sirve y
entrega dos cosas: el CSV limpio y un reporte de todo lo que se hizo.

Qué se corrige (la fila se queda; el reporte solo cuenta las correcciones
de las filas que quedan en el archivo limpio):

- espacios sobrantes en cualquier celda;
- ``tipo`` escrito con mayúsculas (se pasa a minúsculas);
- UUID en otra forma que ``uuid.UUID`` entiende (mayúsculas, con llaves, sin
  guiones): se deja en minúsculas y con guiones;
- coma como separador decimal (``22,5`` pasa a ``22.5``);
- medidas que no corresponden al tipo (una lectura de humedad con
  temperatura): se vacían.

Qué se descarta (la fila se elimina), cada fila por un solo motivo, el
primero de esta lista:

1. ``dato_faltante``: falta un dato obligatorio o la medida de su tipo.
   No se rellena con la media ni con el valor anterior: una lectura
   inventada podría disparar una alerta falsa.
2. ``tipo_invalido``, ``uuid_invalido``, ``region_invalida``.
3. ``fecha_sin_zona``, ``fecha_invalida``, ``fecha_futura``: las mismas
   reglas que ``LecturaSensor`` (B4).
4. ``numero_invalido`` y ``fuera_de_rango``: los límites físicos del
   esquema (humedad de 0 a 100, temperatura de -20 a 60 °C).
5. ``duplicado_exacto`` y ``duplicado_de_clave``: la misma lectura repetida,
   o dos lecturas del mismo sensor en el mismo instante con valores
   distintos. Se conserva la primera que aparece, porque el archivo no dice
   cuál se midió después.

Valores atípicos: una medida es atípica si queda más lejos de
``factor_iqr`` rangos intercuartílicos de los cuartiles de **su propio
sensor** (con 3 solo se marcan los extremos). Es un valor posible pero raro,
no un error: por omisión **se marca** (columna ``atipico``) y no se borra,
porque una planta que se seca de golpe es justo lo que el sistema debe ver.
Con ``atipicos="eliminar"`` se descartan.

Todo lo que sale limpio se puede cargar con ``cargar_lecturas_csv`` sin
errores (hay una prueba que lo comprueba contra la validación del dominio).
"""

import math
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

import pandas as pd

from plantas.datos.archivos import (
    TAMANO_MAXIMO_BYTES,
    Ruta,
    escribir_csv,
    escribir_json,
    leer_csv,
)
from plantas.datos.lecturas_archivo import (
    COLUMNAS_LECTURAS,
    COLUMNAS_OBLIGATORIAS,
)
from plantas.dominio.catalogos import (
    HUMEDAD_MAX,
    HUMEDAD_MIN,
    TEMPERATURA_MAX,
    TEMPERATURA_MIN,
)
from plantas.dominio.excepciones import (
    FechaInvalida,
    FormatoInvalido,
    OpcionNoPermitida,
)

TIPOS = ("humedad", "ambiente")
# Qué medidas lleva cada tipo y entre qué valores es posible cada una.
MEDIDAS_POR_TIPO = {
    "humedad": ("humedad_suelo_pct",),
    "ambiente": ("temperatura_c", "humedad_relativa_pct"),
}
LIMITES = {
    "humedad_suelo_pct": (HUMEDAD_MIN, HUMEDAD_MAX),
    "temperatura_c": (TEMPERATURA_MIN, TEMPERATURA_MAX),
    "humedad_relativa_pct": (HUMEDAD_MIN, HUMEDAD_MAX),
}
COLUMNA_ATIPICO = "atipico"
ACCIONES_ATIPICOS = ("marcar", "eliminar")
REGIONES = (1, 2, 3)

_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


@dataclass
class ReporteLimpieza:
    """Qué se hizo con el archivo, para que nada pase en silencio."""

    filas_entrada: int = 0
    filas_salida: int = 0
    # motivo -> filas eliminadas (cada fila cuenta en un solo motivo)
    eliminadas: dict[str, int] = field(default_factory=dict)
    # tipo de corrección -> celdas corregidas
    corregidas: dict[str, int] = field(default_factory=dict)
    atipicas_marcadas: int = 0

    @property
    def total_eliminadas(self) -> int:
        return sum(self.eliminadas.values())

    def a_diccionario(self) -> dict[str, object]:
        return {
            "filas_entrada": self.filas_entrada,
            "filas_salida": self.filas_salida,
            "filas_eliminadas": self.total_eliminadas,
            "eliminadas_por_motivo": dict(self.eliminadas),
            "celdas_corregidas": dict(self.corregidas),
            "atipicas_marcadas": self.atipicas_marcadas,
        }


# ---------------------------------------------------------------------------
# Lectura del archivo crudo
# ---------------------------------------------------------------------------


def leer_lecturas_crudas(
    ruta: Ruta, *, tamano_maximo: int = TAMANO_MAXIMO_BYTES
) -> pd.DataFrame:
    """Lee el CSV sin interpretar nada: todo queda como texto.

    Usa el mismo lector estricto de B7 (``leer_csv``) y no ``pd.read_csv``:
    pandas convierte la primera columna en índice, en silencio, cuando una
    fila trae una celda de más. Aquí un archivo mal construido (UTF-8
    inválido, filas con más o menos celdas que el encabezado, sin las columnas
    obligatorias) se rechaza completo.
    """
    filas = leer_csv(
        ruta,
        columnas_requeridas=COLUMNAS_OBLIGATORIAS,
        tamano_maximo=tamano_maximo,
    )
    if not filas:
        return pd.DataFrame(columns=list(COLUMNAS_LECTURAS), dtype="str")
    return pd.DataFrame(filas, dtype="str")


# ---------------------------------------------------------------------------
# Limpieza
# ---------------------------------------------------------------------------


class _Correcciones:
    """Cuenta las celdas corregidas por fila, para contar solo las que quedan.

    Una celda corregida en una fila que luego se elimina no cuenta: el reporte
    describe el archivo que sale, no el trabajo intermedio.
    """

    def __init__(self, indice: pd.Index) -> None:
        self._indice = indice
        self._por_fila: dict[str, pd.Series] = {}

    def anotar(self, clave: str, celdas: pd.Series) -> None:
        cuenta = celdas.fillna(False).astype("int64")
        anterior = self._por_fila.get(clave)
        self._por_fila[clave] = (
            cuenta if anterior is None else anterior + cuenta
        )

    def total(self, conservar: pd.Series) -> dict[str, int]:
        sumas = {c: int(v[conservar].sum()) for c, v in self._por_fila.items()}
        return {
            clave: cantidad for clave, cantidad in sumas.items() if cantidad
        }


def _normalizar_uuid(texto: str) -> str | None:
    """El UUID en su forma canónica, o ``None`` si no es un UUID."""
    try:
        return str(UUID(texto))
    except ValueError:
        return None


def _cambio(antes: pd.Series, despues: pd.Series) -> pd.Series:
    """Qué celdas con dato cambiaron de valor."""
    return antes.notna() & despues.notna() & (antes != despues)


def _preparar_texto(
    datos: pd.DataFrame, correcciones: _Correcciones
) -> pd.DataFrame:
    """Espacios, mayúsculas y comas decimales; vacío pasa a «sin dato»."""
    df = pd.DataFrame(index=datos.index)
    for columna in COLUMNAS_LECTURAS:
        if columna in datos.columns:
            df[columna] = datos[columna].astype("str")
        else:
            df[columna] = pd.Series(None, index=datos.index, dtype="str")

    for columna in COLUMNAS_LECTURAS:
        original = df[columna]
        limpio = original.str.strip()
        correcciones.anotar("espacios_sobrantes", _cambio(original, limpio))
        df[columna] = limpio.mask(limpio == "")

    tipo = df["tipo"].str.lower()
    correcciones.anotar("mayusculas_a_minusculas", _cambio(df["tipo"], tipo))
    df["tipo"] = tipo

    # Un UUID válido se deja en su forma de siempre (minúsculas, con guiones),
    # igual que lo entiende ``uuid.UUID``. Uno inválido se deja como venía y
    # se descarta más adelante.
    for columna in ("sensor_id", "planta_id"):
        original = df[columna]
        normal = original.map(_normalizar_uuid, na_action="ignore")
        correcciones.anotar("uuid_normalizado", _cambio(original, normal))
        df[columna] = normal.where(normal.notna(), original)

    for columna in LIMITES:
        original = df[columna]
        con_punto = original.str.replace(",", ".", regex=False)
        correcciones.anotar("coma_decimal", _cambio(original, con_punto))
        df[columna] = con_punto
    return df


class _Motivos:
    """Anota por qué se elimina cada fila: solo cuenta el primer motivo."""

    def __init__(self, indice: pd.Index) -> None:
        self._motivo = pd.Series(None, index=indice, dtype=object)
        self.conteo: dict[str, int] = {}

    def anotar(self, condicion: pd.Series, etiqueta: str) -> None:
        nuevas = condicion.fillna(False).astype(bool) & self._motivo.isna()
        cantidad = int(nuevas.sum())
        if cantidad:
            self._motivo.loc[nuevas] = etiqueta
            self.conteo[etiqueta] = self.conteo.get(etiqueta, 0) + cantidad

    @property
    def descartadas(self) -> pd.Series:
        return self._motivo.notna()


def _a_numero(columna: pd.Series) -> pd.Series:
    return pd.to_numeric(columna, errors="coerce").astype("float64")


def _interpretar_fecha(texto: str) -> tuple[datetime | None, str | None]:
    """La fecha y, si no sirve, por qué.

    Usa ``datetime.fromisoformat``, igual que la validación del dominio (B7),
    para que las dos acepten exactamente las mismas fechas.
    """
    try:
        fecha = datetime.fromisoformat(texto)
    except ValueError:
        return None, "fecha_invalida"
    if fecha.tzinfo is None:
        return None, "fecha_sin_zona"
    return fecha, None


def _validar_formato(
    df: pd.DataFrame, motivos: _Motivos, ahora: datetime
) -> tuple[pd.Series, pd.Series]:
    """Revisa tipo, UUID, región y fecha. Devuelve región y fecha ya listas."""
    faltan = df[list(COLUMNAS_OBLIGATORIAS)].isna().any(axis=1)
    motivos.anotar(faltan, "dato_faltante")

    motivos.anotar(~df["tipo"].isin(TIPOS), "tipo_invalido")
    for columna in ("sensor_id", "planta_id"):
        # Ya vienen normalizados: uno inválido no tiene la forma canónica.
        valido = df[columna].str.match(_UUID).fillna(False).astype(bool)
        motivos.anotar(~valido, "uuid_invalido")

    region = _a_numero(df["region_id"])
    region_valida = region.isin(REGIONES)
    motivos.anotar(~region_valida, "region_invalida")

    interpretadas = df["timestamp"].map(_interpretar_fecha, na_action="ignore")
    fecha = pd.to_datetime(
        interpretadas.map(lambda r: r[0] if isinstance(r, tuple) else None),
        utc=True,
    )
    problema = interpretadas.map(
        lambda r: r[1] if isinstance(r, tuple) else None
    )
    motivos.anotar(problema == "fecha_sin_zona", "fecha_sin_zona")
    motivos.anotar(problema == "fecha_invalida", "fecha_invalida")
    motivos.anotar(fecha > pd.Timestamp(ahora), "fecha_futura")
    return region, fecha


def _validar_medidas(
    df: pd.DataFrame, motivos: _Motivos, correcciones: _Correcciones
) -> pd.DataFrame:
    """Vacía las medidas que no son del tipo y revisa las que sí lo son."""
    numeros = pd.DataFrame(index=df.index)
    for columna in LIMITES:
        numeros[columna] = _a_numero(df[columna])

    aplica = {
        columna: df["tipo"].isin(
            [
                tipo
                for tipo, medidas in MEDIDAS_POR_TIPO.items()
                if columna in medidas
            ]
        )
        for columna in LIMITES
    }
    for columna in LIMITES:
        sobrante = ~aplica[columna] & df[columna].notna()
        correcciones.anotar("medida_que_no_aplica", sobrante)
        df.loc[~aplica[columna], columna] = None
        numeros.loc[~aplica[columna], columna] = math.nan

    faltan = pd.Series(False, index=df.index)
    for columna in LIMITES:
        faltan |= aplica[columna] & df[columna].isna()
    motivos.anotar(faltan, "dato_faltante")

    for columna in LIMITES:
        con_texto = df[columna].notna()
        infinito = numeros[columna].isin([math.inf, -math.inf])
        motivos.anotar(
            con_texto & (numeros[columna].isna() | infinito), "numero_invalido"
        )
    for columna, (minimo, maximo) in LIMITES.items():
        fuera = (numeros[columna] < minimo) | (numeros[columna] > maximo)
        motivos.anotar(aplica[columna] & fuera, "fuera_de_rango")
    return numeros


def _marcar_atipicos(
    numeros: pd.DataFrame,
    sensor: pd.Series,
    factor_iqr: float,
    minimo_por_sensor: int,
) -> pd.Series:
    """Marca las medidas muy lejos de los cuartiles de su propio sensor."""
    atipico = pd.Series(False, index=numeros.index)
    for columna in LIMITES:
        valores = numeros[columna]
        grupos = valores.groupby(sensor)
        q1 = sensor.map(grupos.quantile(0.25))
        q3 = sensor.map(grupos.quantile(0.75))
        cuantas = sensor.map(grupos.count())
        rango = q3 - q1
        # Con rango 0 (casi todo igual) cualquier cambio sería «atípico».
        usable = (rango > 0) & (cuantas >= minimo_por_sensor)
        lejos = (valores < q1 - factor_iqr * rango) | (
            valores > q3 + factor_iqr * rango
        )
        atipico |= (usable & lejos).fillna(False).astype(bool)
    return atipico


def _fecha_a_texto(fecha: pd.Series) -> pd.Series:
    """ISO 8601 en UTC con Z, con fracción solo si la lectura la tiene."""
    base = fecha.dt.strftime("%Y-%m-%dT%H:%M:%S")
    micro = fecha.dt.microsecond.astype("int64")
    fraccion = micro.map(lambda m: f".{m:06d}".rstrip("0") if m else "")
    return base + fraccion + "Z"


def limpiar_lecturas(
    datos: pd.DataFrame,
    *,
    ahora: datetime | None = None,
    atipicos: str = "marcar",
    factor_iqr: float = 3.0,
    minimo_por_sensor: int = 8,
) -> tuple[pd.DataFrame, ReporteLimpieza]:
    """Limpia un ``DataFrame`` de lecturas y dice qué hizo.

    ``datos`` debe traer como texto al menos las columnas obligatorias
    (``COLUMNAS_OBLIGATORIAS``); las medidas que falten se tratan como vacías.
    No modifica ``datos``. Devuelve el ``DataFrame`` limpio, con las columnas
    de ``COLUMNAS_LECTURAS`` más ``atipico``, y el reporte.
    """
    if atipicos not in ACCIONES_ATIPICOS:
        raise OpcionNoPermitida(
            f"atipicos debe ser uno de {', '.join(ACCIONES_ATIPICOS)} "
            f"(recibido: {atipicos!r})",
            "atipicos",
            atipicos,
        )
    if factor_iqr <= 0 or minimo_por_sensor < 1:
        raise FormatoInvalido(
            "factor_iqr debe ser positivo y minimo_por_sensor, al menos 1",
            "parametros",
            None,
        )
    faltantes = [c for c in COLUMNAS_OBLIGATORIAS if c not in datos.columns]
    if faltantes:
        raise FormatoInvalido(
            f"Faltan las columnas: {', '.join(faltantes)}",
            "columnas",
            faltantes,
        )
    ahora = datetime.now(UTC) if ahora is None else ahora
    if ahora.tzinfo is None:
        raise FechaInvalida("ahora debe tener zona horaria", "ahora", ahora)

    reporte = ReporteLimpieza(filas_entrada=len(datos))
    correcciones = _Correcciones(datos.index)
    df = _preparar_texto(datos, correcciones)
    motivos = _Motivos(df.index)

    region, fecha = _validar_formato(df, motivos, ahora)
    numeros = _validar_medidas(df, motivos, correcciones)

    # Duplicados: solo entre las filas que siguen en pie. Una fila ya
    # descartada no puede «ganarle» a una buena que se le parece.
    clave = df.assign(
        region_id=region,
        timestamp=fecha,
        **{columna: numeros[columna] for columna in LIMITES},
    )
    for motivo, subconjunto in (
        ("duplicado_exacto", list(COLUMNAS_LECTURAS)),
        ("duplicado_de_clave", ["sensor_id", "timestamp"]),
    ):
        vigentes = ~motivos.descartadas
        repetida = clave[vigentes].duplicated(subset=subconjunto, keep="first")
        motivos.anotar(repetida.reindex(df.index, fill_value=False), motivo)

    # Atípicos: solo con las filas que sobrevivieron a todo lo anterior.
    vigentes = ~motivos.descartadas
    marca = pd.Series(False, index=df.index)
    marca.loc[vigentes] = _marcar_atipicos(
        numeros[vigentes],
        df.loc[vigentes, "sensor_id"],
        factor_iqr,
        minimo_por_sensor,
    )
    if atipicos == "eliminar":
        motivos.anotar(marca, "atipico")
        marca = pd.Series(False, index=df.index)

    conservar = ~motivos.descartadas
    limpio = pd.DataFrame(
        {
            "sensor_id": df["sensor_id"],
            "planta_id": df["planta_id"],
            "region_id": region,
            "tipo": df["tipo"],
            "timestamp": fecha,
            **{c: numeros[c] for c in LIMITES},
            COLUMNA_ATIPICO: marca,
        }
    )[conservar].copy()
    limpio["region_id"] = limpio["region_id"].astype("int64")
    limpio["timestamp"] = _fecha_a_texto(limpio["timestamp"])
    limpio = limpio.reset_index(drop=True)

    reporte.eliminadas = motivos.conteo
    reporte.corregidas = correcciones.total(conservar)
    reporte.atipicas_marcadas = int(limpio[COLUMNA_ATIPICO].sum())
    reporte.filas_salida = len(limpio)
    return limpio, reporte


# ---------------------------------------------------------------------------
# De archivo a archivo
# ---------------------------------------------------------------------------


def limpiar_archivo(
    entrada: Ruta,
    salida: Ruta,
    reporte: Ruta | None = None,
    **opciones: object,
) -> ReporteLimpieza:
    """Lee un CSV de lecturas, lo limpia y escribe el CSV y el reporte JSON.

    ``opciones`` son las de ``limpiar_lecturas``. Si no se da ``reporte`` no se
    escribe el JSON, pero el reporte siempre se devuelve.
    """
    crudo = leer_lecturas_crudas(entrada)
    limpio, resumen = limpiar_lecturas(crudo, **opciones)  # type: ignore[arg-type]
    columnas = [*COLUMNAS_LECTURAS, COLUMNA_ATIPICO]
    escribir_csv(salida, _filas(limpio, columnas), columnas)
    if reporte is not None:
        escribir_json(reporte, resumen.a_diccionario())
    return resumen


def _filas(limpio: pd.DataFrame, columnas: list[str]):
    """Filas como diccionarios; ``NaN`` pasa a ``None`` (celda vacía)."""
    for fila in limpio[columnas].itertuples(index=False, name=None):
        yield {
            columna: None if pd.isna(valor) else valor
            for columna, valor in zip(columnas, fila, strict=True)
        }
