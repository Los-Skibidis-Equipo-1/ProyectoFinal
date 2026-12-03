"""Tres gráficas del sistema con Matplotlib (B16) y su proceso de análisis.

Qué se grafica y de dónde sale cada dato:

1. **Humedad promedio por planta**: el promedio de las lecturas de humedad del
   suelo (el CSV limpio de B8, que viene de las lecturas de MongoDB) de cada
   planta activa con al menos ``MINIMO_DE_LECTURAS`` lecturas, de la más seca a
   la más húmeda. Se marca en otro color la que queda **fuera del rango ideal
   de su especie** (``especie.humedad_ideal_min`` y ``_max``).
2. **Plantas con más alertas de riego**: cuántas alertas de ``humedad_baja`` y
   de ``riego_pendiente`` tuvo cada planta (pendientes y atendidas), de
   PostgreSQL.
3. **Especies por región**: cuántas plantas activas hay de cada especie en
   cada región, de PostgreSQL. Se muestran las ``tope`` especies con más
   plantas.

PostgreSQL se consulta con la cuenta de reportes (``plantas.datos.reportes``),
una región a la vez. Aquí no hay conexiones: las funciones reciben tablas de
pandas, así que se prueban sin base de datos.

Cada gráfica sale como PNG y con su tabla en CSV (la misma información en
texto: la gráfica no es la única forma de leerla). Reglas de diseño: una barra
de a lo sumo 24 px, rejilla y ejes discretos, el texto en gris oscuro (no en el
color de la serie), leyenda siempre que hay más de una serie y el valor
escrito al final de cada barra. Los colores azul, naranja y aqua son las
primeras tres posiciones de una paleta categórica; el validador de paletas
pasó con todas las parejas para daltonismo. Naranja y aqua tienen poco
contraste con el blanco (menos de 3:1), así que el valor va escrito en cada
barra y cada gráfica trae su tabla en CSV.

Uso (desde ``api/``, con ``PG_PASS_REPORTES`` y las direcciones de los nodos en
el entorno)::

    python -m plantas.analisis.graficas --lecturas lecturas_limpias.csv \\
        --salida ../docs/graficas

    python -m plantas.analisis.graficas --ejemplo \\
        --salida ../docs/graficas/ejemplo

``--ejemplo`` usa datos inventados (con semilla fija) para ver cómo quedan; sus
gráficas lo dicen al pie y **no son resultados del sistema**.
"""

import argparse
import os
import random
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

from plantas.analisis.limpieza import leer_lecturas_crudas
from plantas.datos.archivos import escribir_csv
from plantas.datos.reportes import (
    TIPOS_DE_ALERTA_DE_RIEGO,
    AlertaDeReporte,
    PlantaDeReporte,
    leer_region,
)
from plantas.dominio.excepciones import ErrorPlantas

REGIONES = {1: "Norte", 2: "Centro", 3: "Sur"}
MINIMO_DE_LECTURAS = 5
TOPE_DE_PLANTAS = 15
TOPE_DE_ALERTAS = 10
TOPE_DE_ESPECIES = 8
CARACTERES_DE_ID = 8

# Paleta (tres primeras posiciones categóricas, validadas con todas las
# parejas) y tintas de la superficie clara.
AZUL = "#257de0"
NARANJA = "#f47230"
AQUA = "#00b894"
SUPERFICIE = "#ffffff"
TINTA = "#191919"
TINTA_SECUNDARIA = "#666666"
REJILLA = "#e7e7e7"
EJE = "#c2c2c2"

DPI = 150
PIXEL = 72 / DPI  # un píxel, en puntos
ALTO_DE_FILA = 0.42  # pulgadas por barra
GROSOR_DE_BARRA = 0.16  # 24 px a 150 dpi
ANCHO = 8.4
MARGEN_IZQUIERDO = 2.7  # pulgadas, para los nombres de las plantas
MARGEN_DERECHO = 0.7


class SinDatosError(ValueError):
    """No hay nada que graficar (por ejemplo, ninguna planta con lecturas)."""


# ---------------------------------------------------------------------------
# Preparación de los datos (pandas)
# ---------------------------------------------------------------------------


def _etiqueta(especie: pd.Series, planta_id: pd.Series) -> pd.Series:
    """«Especie · primeros caracteres del id»: sin apodo (dato privado)."""
    return especie + " · " + planta_id.str.slice(0, CARACTERES_DE_ID)


def tabla_de_plantas(plantas: Sequence[PlantaDeReporte]) -> pd.DataFrame:
    """Las plantas como tabla, con el id como texto."""
    columnas = [
        "region_id",
        "planta_id",
        "especie_id",
        "especie",
        "humedad_ideal_min",
        "humedad_ideal_max",
        "estatus",
        "humedad_actual",
    ]
    tabla = pd.DataFrame([asdict(p) for p in plantas], columns=columnas)
    tabla["planta_id"] = tabla["planta_id"].astype(str)
    return tabla


def tabla_de_alertas(alertas: Sequence[AlertaDeReporte]) -> pd.DataFrame:
    tabla = pd.DataFrame(
        [asdict(a) for a in alertas],
        columns=["region_id", "planta_id", "tipo", "estado"],
    )
    tabla["planta_id"] = tabla["planta_id"].astype(str)
    return tabla


def _exigir_columnas(tabla: pd.DataFrame, columnas: Sequence[str]) -> None:
    faltan = [c for c in columnas if c not in tabla.columns]
    if faltan:
        raise ValueError(f"A la tabla le faltan columnas: {', '.join(faltan)}")


def humedad_promedio_por_planta(
    lecturas: pd.DataFrame,
    plantas: pd.DataFrame,
    *,
    tope: int = TOPE_DE_PLANTAS,
    minimo_de_lecturas: int = MINIMO_DE_LECTURAS,
) -> pd.DataFrame:
    """Promedio de humedad del suelo por planta activa, de la más seca a la
    más húmeda (empates por id), con las ``tope`` primeras.

    ``lecturas`` necesita ``planta_id``, ``tipo`` y ``humedad_suelo_pct`` (como
    sale del CSV de B8, aunque sean textos). Los valores atípicos **se
    cuentan**: B8 solo los marca, porque una planta que se seca de golpe es lo
    que se quiere ver. Las lecturas de plantas que no están activas en
    PostgreSQL (o que no existen) no entran.
    """
    _exigir_columnas(lecturas, ["planta_id", "tipo", "humedad_suelo_pct"])
    medidas = lecturas.loc[lecturas["tipo"] == "humedad"].copy()
    medidas["humedad"] = pd.to_numeric(
        medidas["humedad_suelo_pct"], errors="coerce"
    )
    medidas = medidas.dropna(subset=["humedad"])
    medidas["planta_id"] = medidas["planta_id"].astype(str).str.lower()
    resumen = (
        medidas.groupby("planta_id")["humedad"]
        .agg(promedio="mean", lecturas="size")
        .reset_index()
    )
    resumen = resumen[resumen["lecturas"] >= minimo_de_lecturas]
    activas = plantas[plantas["estatus"] == "activa"]
    union = resumen.merge(activas, on="planta_id", how="inner")
    if union.empty:
        raise SinDatosError(
            "Ninguna planta activa tiene al menos "
            f"{minimo_de_lecturas} lecturas de humedad"
        )
    union["fuera_del_rango"] = (
        union["promedio"] < union["humedad_ideal_min"]
    ) | (union["promedio"] > union["humedad_ideal_max"])
    union = union.sort_values(["promedio", "planta_id"]).head(tope)
    union["promedio"] = union["promedio"].round(1)
    union["planta"] = _etiqueta(union["especie"], union["planta_id"])
    union["region"] = union["region_id"].map(REGIONES)
    return union[
        ["planta", "region", "promedio", "lecturas", "fuera_del_rango"]
    ].reset_index(drop=True)


def plantas_con_mas_alertas_de_riego(
    alertas: pd.DataFrame,
    plantas: pd.DataFrame,
    *,
    tope: int = TOPE_DE_ALERTAS,
) -> pd.DataFrame:
    """Las ``tope`` plantas con más alertas de riego (``humedad_baja`` y
    ``riego_pendiente``, pendientes y atendidas), de mayor a menor."""
    _exigir_columnas(alertas, ["planta_id", "tipo"])
    de_riego = alertas.loc[alertas["tipo"].isin(TIPOS_DE_ALERTA_DE_RIEGO)]
    if de_riego.empty:
        raise SinDatosError("No hay alertas de riego")
    conteo = (
        de_riego.groupby(["planta_id", "tipo"])
        .size()
        .unstack("tipo", fill_value=0)
        .reindex(columns=list(TIPOS_DE_ALERTA_DE_RIEGO), fill_value=0)
        .reset_index()
    )
    conteo["total"] = conteo[list(TIPOS_DE_ALERTA_DE_RIEGO)].sum(axis=1)
    union = conteo.merge(plantas, on="planta_id", how="inner")
    if union.empty:
        raise SinDatosError("Ninguna alerta es de una planta conocida")
    union = union.sort_values(
        ["total", "planta_id"], ascending=[False, True]
    ).head(tope)
    union["planta"] = _etiqueta(union["especie"], union["planta_id"])
    union["region"] = union["region_id"].map(REGIONES)
    columnas = ["planta", "region", *TIPOS_DE_ALERTA_DE_RIEGO, "total"]
    return union[columnas].reset_index(drop=True)


def especies_por_region(
    plantas: pd.DataFrame, *, tope: int = TOPE_DE_ESPECIES
) -> pd.DataFrame:
    """Plantas activas por especie y región: las ``tope`` especies con más
    plantas (empates por nombre), con una columna por región."""
    _exigir_columnas(plantas, ["region_id", "especie", "estatus"])
    activas = plantas[plantas["estatus"] == "activa"]
    if activas.empty:
        raise SinDatosError("No hay plantas activas")
    tabla = (
        activas.groupby(["especie", "region_id"])
        .size()
        .unstack("region_id", fill_value=0)
        .reindex(columns=list(REGIONES), fill_value=0)
    )
    tabla.columns = [REGIONES[r] for r in tabla.columns]
    tabla["total"] = tabla.sum(axis=1)
    tabla = tabla.reset_index().sort_values(
        ["total", "especie"], ascending=[False, True]
    )
    return tabla.head(tope).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Dibujo
# ---------------------------------------------------------------------------


class _Lienzo:
    """Una figura con el título, el subtítulo, la leyenda y el pie ya puestos
    y un solo eje; las tres gráficas comparten el mismo esqueleto."""

    def __init__(
        self,
        *,
        titulo: str,
        subtitulo: str,
        pie: str,
        filas: int,
        alto_por_fila: float,
        con_leyenda: bool,
        titulo_del_eje: str,
    ) -> None:
        self.arriba = 1.05 if con_leyenda else 0.85
        self.abajo = 0.95
        alto = self.arriba + filas * alto_por_fila + self.abajo
        self.alto = alto
        self.figura = Figure(
            figsize=(ANCHO, alto), dpi=DPI, facecolor=SUPERFICIE
        )
        FigureCanvasAgg(self.figura)
        self.eje = self.figura.add_axes(
            (
                MARGEN_IZQUIERDO / ANCHO,
                self.abajo / alto,
                (ANCHO - MARGEN_IZQUIERDO - MARGEN_DERECHO) / ANCHO,
                filas * alto_por_fila / alto,
            ),
            facecolor=SUPERFICIE,
        )
        self.ancho_del_eje_en_px = (
            ANCHO - MARGEN_IZQUIERDO - MARGEN_DERECHO
        ) * DPI
        self.figura.text(
            0.02,
            1 - 0.30 / alto,
            titulo,
            color=TINTA,
            fontsize=13,
            fontweight="bold",
            va="center",
        )
        self.figura.text(
            0.02,
            1 - 0.58 / alto,
            subtitulo,
            color=TINTA_SECUNDARIA,
            fontsize=9,
            va="center",
        )
        self.figura.text(
            0.02,
            0.22 / alto,
            pie,
            color=TINTA_SECUNDARIA,
            fontsize=7.5,
            va="center",
        )
        self.eje.set_xlabel(
            titulo_del_eje, color=TINTA_SECUNDARIA, fontsize=9, labelpad=8
        )
        self.eje.tick_params(
            colors=TINTA_SECUNDARIA, labelsize=8.5, length=0, pad=6
        )
        for lado in ("top", "right", "bottom"):
            self.eje.spines[lado].set_visible(False)
        self.eje.spines["left"].set_color(EJE)
        self.eje.spines["left"].set_linewidth(PIXEL)
        self.eje.xaxis.grid(True, color=REJILLA, linewidth=PIXEL, zorder=0)
        self.eje.set_axisbelow(True)

    def leyenda(self, entradas: Sequence[tuple[str, str]]) -> None:
        """Una leyenda en una fila bajo el subtítulo (nombre y color)."""
        manejadores = [
            Patch(facecolor=c, edgecolor="none") for _, c in entradas
        ]
        leyenda = self.figura.legend(
            manejadores,
            [n for n, _ in entradas],
            loc="center left",
            bbox_to_anchor=(0.02, 1 - 0.84 / self.alto),
            ncol=len(entradas),
            frameon=False,
            fontsize=8.5,
            handlelength=1.0,
            handleheight=1.0,
            columnspacing=1.6,
        )
        for texto in leyenda.get_texts():
            texto.set_color(TINTA_SECUNDARIA)

    def separacion_en_datos(self, maximo: float, pixeles: float = 2) -> float:
        """Dos píxeles, en unidades del eje X (el espacio entre segmentos)."""
        return maximo * pixeles / self.ancho_del_eje_en_px

    def poner_filas(self, nombres: Sequence[str]) -> None:
        self.eje.set_ylim(len(nombres) - 0.5, -0.5)  # la primera, arriba
        self.eje.set_yticks(range(len(nombres)))
        self.eje.set_yticklabels(nombres, color=TINTA, fontsize=8.5)

    def valor(self, x: float, y: float, texto: str) -> None:
        self.eje.annotate(
            texto,
            (x, y),
            xytext=(5, 0),
            textcoords="offset points",
            va="center",
            ha="left",
            color=TINTA,
            fontsize=8.5,
        )


def dibujar_humedad_promedio(datos: pd.DataFrame, *, pie: str = "") -> Figure:
    """Barras horizontales: una por planta, de la más seca a la más húmeda."""
    if datos.empty:
        raise SinDatosError("No hay plantas que graficar")
    lienzo = _Lienzo(
        titulo="Humedad promedio por planta",
        subtitulo="Promedio de la humedad del suelo; solo plantas activas con "
        f"{MINIMO_DE_LECTURAS} lecturas o más, de la más seca a la más húmeda",
        pie=pie,
        filas=len(datos),
        alto_por_fila=ALTO_DE_FILA,
        con_leyenda=True,
        titulo_del_eje="Humedad del suelo (%)",
    )
    lienzo.leyenda(
        [
            ("Dentro del rango ideal de su especie", AZUL),
            ("Fuera del rango ideal", NARANJA),
        ]
    )
    lienzo.poner_filas(list(datos["planta"]))
    lienzo.eje.set_xlim(0, 100)
    colores = [NARANJA if f else AZUL for f in datos["fuera_del_rango"]]
    lienzo.eje.barh(
        range(len(datos)),
        datos["promedio"],
        height=GROSOR_DE_BARRA / ALTO_DE_FILA,
        color=colores,
        linewidth=0,
        zorder=3,
    )
    for fila, promedio in enumerate(datos["promedio"]):
        lienzo.valor(promedio, fila, f"{promedio:.1f} %")
    return lienzo.figura


def dibujar_alertas_de_riego(datos: pd.DataFrame, *, pie: str = "") -> Figure:
    """Barras apiladas: alertas de riego por planta, separadas por tipo."""
    if datos.empty:
        raise SinDatosError("No hay alertas que graficar")
    lienzo = _Lienzo(
        titulo="Plantas con más alertas de riego",
        subtitulo="Alertas de humedad baja y de riego pendiente "
        "(pendientes y atendidas)",
        pie=pie,
        filas=len(datos),
        alto_por_fila=ALTO_DE_FILA,
        con_leyenda=True,
        titulo_del_eje="Número de alertas",
    )
    lienzo.leyenda([("Humedad baja", AZUL), ("Riego pendiente", NARANJA)])
    lienzo.poner_filas(list(datos["planta"]))
    maximo = float(datos["total"].max())
    lienzo.eje.set_xlim(0, maximo * 1.12)
    lienzo.eje.xaxis.set_major_locator(_enteros())
    hueco = lienzo.separacion_en_datos(maximo * 1.12)
    inicio = pd.Series(0.0, index=datos.index)
    for tipo, color in zip(
        TIPOS_DE_ALERTA_DE_RIEGO, (AZUL, NARANJA), strict=True
    ):
        ancho = (datos[tipo] - hueco).clip(lower=0).where(datos[tipo] > 0, 0)
        lienzo.eje.barh(
            range(len(datos)),
            ancho,
            left=inicio,
            height=GROSOR_DE_BARRA / ALTO_DE_FILA,
            color=color,
            linewidth=0,
            zorder=3,
        )
        inicio = inicio + datos[tipo]
    for fila, total in enumerate(datos["total"]):
        lienzo.valor(float(total), fila, f"{total}")
    return lienzo.figura


def dibujar_especies_por_region(
    datos: pd.DataFrame, *, pie: str = ""
) -> Figure:
    """Barras agrupadas: plantas activas de cada especie, una barra por
    región."""
    if datos.empty:
        raise SinDatosError("No hay especies que graficar")
    regiones = list(REGIONES.values())
    alto_de_grupo = 0.78
    lienzo = _Lienzo(
        titulo="Especies por región",
        subtitulo=f"Plantas activas de las {len(datos)} especies más "
        "frecuentes, por región",
        pie=pie,
        filas=len(datos),
        alto_por_fila=alto_de_grupo,
        con_leyenda=True,
        titulo_del_eje="Plantas activas",
    )
    lienzo.leyenda(list(zip(regiones, (AZUL, NARANJA, AQUA), strict=True)))
    lienzo.poner_filas(list(datos["especie"]))
    maximo = float(datos[regiones].to_numpy().max())
    lienzo.eje.set_xlim(0, max(maximo, 1) * 1.12)
    lienzo.eje.xaxis.set_major_locator(_enteros())
    alto_barra = GROSOR_DE_BARRA / alto_de_grupo
    paso = alto_barra + 0.03
    for posicion, (region, color) in enumerate(
        zip(regiones, (AZUL, NARANJA, AQUA), strict=True)
    ):
        desplazamiento = (posicion - 1) * paso
        filas = [f + desplazamiento for f in range(len(datos))]
        lienzo.eje.barh(
            filas,
            datos[region],
            height=alto_barra,
            color=color,
            linewidth=0,
            zorder=3,
        )
        for fila, valor in zip(filas, datos[region], strict=True):
            lienzo.valor(float(valor), fila, f"{valor}")
    return lienzo.figura


def _enteros() -> MaxNLocator:
    return MaxNLocator(integer=True)


# ---------------------------------------------------------------------------
# Salida a archivos
# ---------------------------------------------------------------------------


def guardar_figura(figura: Figure, ruta: Path) -> None:
    """Guarda el PNG de forma atómica y sin datos de la herramienta (así el
    mismo dato da el mismo archivo)."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    try:
        figura.savefig(
            temporal,
            format="png",
            dpi=DPI,
            facecolor=SUPERFICIE,
            metadata={"Software": None},
        )
        os.replace(temporal, ruta)
    finally:
        temporal.unlink(missing_ok=True)


def _filas_para_csv(datos: pd.DataFrame) -> list[dict[str, object]]:
    return [
        {
            columna: valor.item() if hasattr(valor, "item") else valor
            for columna, valor in fila.items()
        }
        for fila in datos.to_dict(orient="records")
    ]


def generar_graficas(
    lecturas: pd.DataFrame,
    plantas: Sequence[PlantaDeReporte],
    alertas: Sequence[AlertaDeReporte],
    carpeta: Path,
    *,
    pie: str,
) -> list[Path]:
    """Dibuja las tres gráficas y las guarda con su tabla en ``carpeta``.

    Regresa los archivos escritos. Si a una gráfica no le alcanzan los datos
    se lanza ``SinDatosError`` y no se escribe ninguna: un juego a medias
    confunde.
    """
    tabla_plantas = tabla_de_plantas(plantas)
    tabla_alertas = tabla_de_alertas(alertas)
    juegos = [
        (
            "01_humedad_promedio_por_planta",
            humedad_promedio_por_planta(lecturas, tabla_plantas),
            dibujar_humedad_promedio,
        ),
        (
            "02_plantas_con_mas_alertas_de_riego",
            plantas_con_mas_alertas_de_riego(tabla_alertas, tabla_plantas),
            dibujar_alertas_de_riego,
        ),
        (
            "03_especies_por_region",
            especies_por_region(tabla_plantas),
            dibujar_especies_por_region,
        ),
    ]
    figuras = [(n, d, dibujar(d, pie=pie)) for n, d, dibujar in juegos]
    carpeta.mkdir(parents=True, exist_ok=True)
    escritos: list[Path] = []
    for nombre, datos, figura in figuras:
        png = carpeta / f"{nombre}.png"
        csv = carpeta / f"{nombre}.csv"
        guardar_figura(figura, png)
        escribir_csv(csv, _filas_para_csv(datos), list(datos.columns))
        escritos += [png, csv]
    return escritos


# ---------------------------------------------------------------------------
# Datos de ejemplo (inventados) y línea de comandos
# ---------------------------------------------------------------------------

_ESPECIES_DE_EJEMPLO = (
    ("Pothos", 40.0, 60.0),
    ("Cactus", 10.0, 30.0),
    ("Helecho", 60.0, 80.0),
    ("Suculenta", 15.0, 35.0),
    ("Orquídea", 50.0, 70.0),
    ("Menta", 55.0, 75.0),
    ("Lavanda", 20.0, 40.0),
    ("Aloe vera", 15.0, 40.0),
    ("Costilla de Adán", 45.0, 65.0),
)
PIE_DE_EJEMPLO = (
    "EJEMPLO con datos inventados (semilla fija): no son resultados del "
    "sistema"
)


def datos_de_ejemplo(
    semilla: int = 2026,
) -> tuple[pd.DataFrame, list[PlantaDeReporte], list[AlertaDeReporte]]:
    """Datos inventados para ver cómo quedan las gráficas. Con la misma
    semilla salen los mismos datos."""
    azar = random.Random(semilla)  # nosec B311 (no es criptografía)
    plantas: list[PlantaDeReporte] = []
    for numero in range(1, 46):
        region = azar.choices([1, 2, 3], weights=[36, 36, 28])[0]
        indice = azar.randrange(len(_ESPECIES_DE_EJEMPLO))
        nombre, minimo, maximo = _ESPECIES_DE_EJEMPLO[indice]
        plantas.append(
            PlantaDeReporte(
                region_id=region,
                planta_id=UUID(int=azar.getrandbits(128), version=4),
                especie_id=indice + 1,
                especie=nombre,
                humedad_ideal_min=minimo,
                humedad_ideal_max=maximo,
                estatus="activa" if numero % 11 else "fallecida",
                humedad_actual=None,
            )
        )
    filas = []
    for planta in plantas:
        centro = azar.uniform(
            planta.humedad_ideal_min - 15, planta.humedad_ideal_max + 10
        )
        for _ in range(azar.randint(4, 30)):
            filas.append(
                {
                    "planta_id": str(planta.planta_id),
                    "tipo": "humedad",
                    "humedad_suelo_pct": str(
                        round(min(max(azar.gauss(centro, 4), 0), 100), 1)
                    ),
                }
            )
    alertas = [
        AlertaDeReporte(
            region_id=planta.region_id,
            planta_id=planta.planta_id,
            tipo=azar.choice(TIPOS_DE_ALERTA_DE_RIEGO),
            estado=azar.choice(("pendiente", "atendida")),
        )
        for planta in plantas
        for _ in range(azar.choice((0, 0, 1, 2, 3, 5, 8)))
    ]
    return pd.DataFrame(filas), plantas, alertas


def _argumentos(argumentos: Sequence[str] | None) -> argparse.Namespace:
    analizador = argparse.ArgumentParser(
        prog="python -m plantas.analisis.graficas",
        description="Genera las tres gráficas del sistema (PNG y CSV).",
    )
    origen = analizador.add_mutually_exclusive_group(required=True)
    origen.add_argument(
        "--lecturas", help="CSV de lecturas limpias (la salida de B8)"
    )
    origen.add_argument(
        "--ejemplo",
        action="store_true",
        help="datos inventados, solo de prueba",
    )
    analizador.add_argument(
        "--salida", required=True, help="carpeta de salida"
    )
    analizador.add_argument(
        "--regiones",
        type=int,
        nargs="+",
        choices=sorted(REGIONES),
        default=sorted(REGIONES),
        help="regiones a consultar (por omisión, las tres)",
    )
    analizador.add_argument(
        "--permitir-regiones-caidas",
        action="store_true",
        help="seguir si un nodo no responde y decirlo al pie de la gráfica",
    )
    return analizador.parse_args(argumentos)


def main(
    argumentos: Sequence[str] | None = None,
    entorno: Mapping[str, str] | None = None,
    *,
    controlador: object = None,
) -> int:
    """Genera las gráficas. Regresa 0 si todo salió bien y 1 si no."""
    datos = _argumentos(argumentos)
    entorno = os.environ if entorno is None else entorno
    carpeta = Path(datos.salida)
    try:
        if datos.ejemplo:
            lecturas, plantas, alertas = datos_de_ejemplo()
            pie = PIE_DE_EJEMPLO
        else:
            lecturas = leer_lecturas_crudas(datos.lecturas)
            plantas, alertas, sin_datos = _leer_regiones(
                datos.regiones,
                entorno,
                controlador,
                permitir_caidas=datos.permitir_regiones_caidas,
            )
            pie = _pie_de_resultados(datos, sin_datos)
        escritos = generar_graficas(
            lecturas, plantas, alertas, carpeta, pie=pie
        )
    except (ErrorPlantas, SinDatosError, ValueError, OSError) as error:
        # El mensaje no lleva contraseñas: las excepciones de configuración
        # solo nombran la variable.
        print(f"No se pudieron generar las gráficas: {error}", file=sys.stderr)
        return 1
    for ruta in escritos:
        print(ruta)
    return 0


def _leer_regiones(
    regiones: Sequence[int],
    entorno: Mapping[str, str],
    controlador: object,
    *,
    permitir_caidas: bool,
) -> tuple[list[PlantaDeReporte], list[AlertaDeReporte], list[int]]:
    plantas: list[PlantaDeReporte] = []
    alertas: list[AlertaDeReporte] = []
    sin_datos: list[int] = []
    for region in regiones:
        try:
            de_plantas, de_alertas = leer_region(
                region, entorno, controlador=controlador
            )
        except ErrorPlantas:
            if not permitir_caidas:
                raise
            sin_datos.append(region)
            continue
        plantas += de_plantas
        alertas += de_alertas
    return plantas, alertas, sin_datos


def _pie_de_resultados(
    datos: argparse.Namespace, sin_datos: Sequence[int]
) -> str:
    fecha = datetime.now(UTC).strftime("%Y-%m-%d")
    archivo = Path(datos.lecturas).name
    pie = f"Fuente: PostgreSQL (cuenta de reportes) y {archivo} · {fecha}"
    if sin_datos:
        nombres = ", ".join(REGIONES[r] for r in sin_datos)
        pie += f" · SIN DATOS de: {nombres}"
    elif set(datos.regiones) != set(REGIONES):
        pie += " · solo " + ", ".join(REGIONES[r] for r in datos.regiones)
    return pie


if __name__ == "__main__":
    sys.exit(main())
