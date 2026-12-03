"""Pruebas de la limpieza de lecturas con pandas (B8)."""

import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from plantas.analisis.limpieza import (
    COLUMNA_ATIPICO,
    TIPOS,
    ReporteLimpieza,
    leer_lecturas_crudas,
    limpiar_archivo,
    limpiar_lecturas,
)
from plantas.datos.lecturas_archivo import (
    COLUMNAS_LECTURAS,
    cargar_lecturas_csv,
)
from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    FechaInvalida,
    FormatoInvalido,
    OpcionNoPermitida,
)
from plantas.dominio.lecturas import LecturaSensor

EJEMPLOS = Path(__file__).resolve().parents[2] / "ejemplos"
AHORA = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)
# Después de todas las lecturas de los archivos de ejemplo.
DESPUES = datetime(2026, 12, 1, tzinfo=UTC)
S1 = "a1a1a1a1-0000-4000-8000-000000000001"
S2 = "a1a1a1a1-0000-4000-8000-000000000002"
P1 = "b2b2b2b2-0000-4000-8000-000000000001"
INICIO = datetime(2026, 11, 1, tzinfo=UTC)


def fila(**cambios):
    """Una lectura de humedad válida, como texto, igual que sale del CSV."""
    datos = {
        "sensor_id": S1,
        "planta_id": P1,
        "region_id": "2",
        "tipo": "humedad",
        "timestamp": "2026-11-27T10:00:00Z",
        "humedad_suelo_pct": "45.5",
        "temperatura_c": "",
        "humedad_relativa_pct": "",
    }
    datos.update(cambios)
    return datos


def ambiente(**cambios):
    datos = {
        "tipo": "ambiente",
        "sensor_id": S2,
        "humedad_suelo_pct": "",
        "temperatura_c": "22.5",
        "humedad_relativa_pct": "55",
    }
    datos.update(cambios)
    return fila(**datos)


def tabla(*filas):
    return pd.DataFrame(list(filas), columns=list(COLUMNAS_LECTURAS))


def limpiar(*filas, **opciones):
    opciones.setdefault("ahora", AHORA)
    return limpiar_lecturas(tabla(*filas), **opciones)


def escribir_csv_crudo(ruta, filas):
    """CSV escrito con el módulo csv, para que las comas lleven comillas."""
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(COLUMNAS_LECTURAS)
        for una in filas:
            escritor.writerow([una.get(c, "") for c in COLUMNAS_LECTURAS])
    return ruta


# --- una lectura buena pasa sin cambios -------------------------------------


def test_una_lectura_valida_queda_igual():
    limpio, reporte = limpiar(fila())

    assert len(limpio) == 1
    assert limpio.loc[0, "sensor_id"] == S1
    assert limpio.loc[0, "region_id"] == 2
    assert limpio.loc[0, "humedad_suelo_pct"] == 45.5
    assert limpio.loc[0, "timestamp"] == "2026-11-27T10:00:00Z"
    assert not limpio.loc[0, COLUMNA_ATIPICO]
    assert reporte.filas_entrada == 1
    assert reporte.filas_salida == 1
    assert reporte.eliminadas == {}
    assert reporte.corregidas == {}


def test_el_ejemplo_limpio_no_pierde_nada():
    crudo = leer_lecturas_crudas(EJEMPLOS / "lecturas.csv")

    limpio, reporte = limpiar_lecturas(crudo, ahora=DESPUES)

    assert reporte.filas_salida == 6
    assert reporte.eliminadas == {}


def test_el_ejemplo_con_errores_elimina_las_siete_filas_malas():
    crudo = leer_lecturas_crudas(EJEMPLOS / "lecturas_con_errores.csv")

    limpio, reporte = limpiar_lecturas(crudo, ahora=DESPUES)

    assert reporte.filas_entrada == 9
    assert reporte.filas_salida == 2
    assert reporte.eliminadas == {
        "tipo_invalido": 1,
        "uuid_invalido": 1,
        "region_invalida": 1,
        "fecha_sin_zona": 1,
        "fecha_futura": 1,
        "numero_invalido": 1,
        "fuera_de_rango": 1,
    }
    # la coma decimal de la lectura de ambiente se corrigió
    assert reporte.corregidas == {"coma_decimal": 2}
    assert limpio["temperatura_c"].dropna().tolist() == [22.5]


# --- cada motivo de descarte -------------------------------------------------

MALAS = [
    # (cambios a la fila válida, motivo esperado)
    ({"sensor_id": ""}, "dato_faltante"),
    ({"planta_id": ""}, "dato_faltante"),
    ({"region_id": ""}, "dato_faltante"),
    ({"tipo": ""}, "dato_faltante"),
    ({"timestamp": ""}, "dato_faltante"),
    ({"humedad_suelo_pct": ""}, "dato_faltante"),
    ({"tipo": "viento"}, "tipo_invalido"),
    ({"tipo": "humedad2"}, "tipo_invalido"),
    ({"sensor_id": "no-es-uuid"}, "uuid_invalido"),
    ({"sensor_id": "{" + S1 + "x}"}, "uuid_invalido"),
    ({"sensor_id": S1[:-1]}, "uuid_invalido"),
    ({"planta_id": "123"}, "uuid_invalido"),
    ({"region_id": "0"}, "region_invalida"),
    ({"region_id": "4"}, "region_invalida"),
    ({"region_id": "-1"}, "region_invalida"),
    ({"region_id": "2.5"}, "region_invalida"),
    ({"region_id": "x"}, "region_invalida"),
    ({"timestamp": "2026-11-27T10:00:00"}, "fecha_sin_zona"),
    ({"timestamp": "2026-11-27"}, "fecha_sin_zona"),
    ({"timestamp": "ayer"}, "fecha_invalida"),
    ({"timestamp": "2026-11-27 10:00:00z"}, "fecha_invalida"),
    ({"timestamp": "27/11/2026"}, "fecha_invalida"),
    ({"timestamp": "2026-13-45T10:00:00Z"}, "fecha_invalida"),
    ({"timestamp": "2026-11-27T25:00:00Z"}, "fecha_invalida"),
    ({"timestamp": "2026-11-27T12:00:01Z"}, "fecha_futura"),
    ({"timestamp": "2999-01-01T00:00:00Z"}, "fecha_futura"),
    ({"humedad_suelo_pct": "mucha"}, "numero_invalido"),
    ({"humedad_suelo_pct": "nan"}, "numero_invalido"),
    ({"humedad_suelo_pct": "inf"}, "numero_invalido"),
    ({"humedad_suelo_pct": "-inf"}, "numero_invalido"),
    ({"humedad_suelo_pct": "45.5.5"}, "numero_invalido"),
    ({"humedad_suelo_pct": "-0.1"}, "fuera_de_rango"),
    ({"humedad_suelo_pct": "100.1"}, "fuera_de_rango"),
    ({"humedad_suelo_pct": "1e3"}, "fuera_de_rango"),
]


@pytest.mark.parametrize(("cambios", "motivo"), MALAS)
def test_cada_fila_mala_se_elimina_por_su_motivo(cambios, motivo):
    # Cada fila lleva su propio instante, para que no se confundan con
    # duplicados.
    mala = {"timestamp": "2026-11-27T11:00:00Z", **cambios}

    limpio, reporte = limpiar(fila(), fila(**mala))

    assert reporte.eliminadas == {motivo: 1}
    assert len(limpio) == 1
    assert limpio.loc[0, "timestamp"] == "2026-11-27T10:00:00Z"


AMBIENTE_MALO = [
    ({"temperatura_c": ""}, "dato_faltante"),
    ({"humedad_relativa_pct": ""}, "dato_faltante"),
    ({"temperatura_c": "mucho"}, "numero_invalido"),
    ({"temperatura_c": "-20.1"}, "fuera_de_rango"),
    ({"temperatura_c": "60.1"}, "fuera_de_rango"),
    ({"humedad_relativa_pct": "-0.1"}, "fuera_de_rango"),
    ({"humedad_relativa_pct": "100.1"}, "fuera_de_rango"),
]


@pytest.mark.parametrize(("cambios", "motivo"), AMBIENTE_MALO)
def test_las_medidas_de_ambiente_se_revisan(cambios, motivo):
    limpio, reporte = limpiar(ambiente(**cambios))

    assert reporte.eliminadas == {motivo: 1}
    assert limpio.empty


@pytest.mark.parametrize(
    "cambios",
    [
        {"humedad_suelo_pct": "0"},
        {"humedad_suelo_pct": "100"},
        {"timestamp": "2026-11-27T12:00:00Z"},  # justo ahora
        {"region_id": "1"},
        {"region_id": "3"},
        {"region_id": "3.0"},
    ],
)
def test_los_valores_justo_en_el_limite_se_quedan(cambios):
    limpio, reporte = limpiar(fila(**cambios))

    assert reporte.eliminadas == {}
    assert len(limpio) == 1


@pytest.mark.parametrize(
    "cambios",
    [
        {"temperatura_c": "-20"},
        {"temperatura_c": "60"},
        {"humedad_relativa_pct": "0"},
        {"humedad_relativa_pct": "100"},
    ],
)
def test_los_limites_de_ambiente_se_quedan(cambios):
    limpio, reporte = limpiar(ambiente(**cambios))

    assert reporte.eliminadas == {}
    assert len(limpio) == 1


def test_una_fila_con_varios_problemas_cuenta_solo_el_primero():
    mala = fila(
        tipo="viento", sensor_id="x", region_id="9", humedad_suelo_pct="500"
    )

    limpio, reporte = limpiar(mala)

    assert reporte.eliminadas == {"tipo_invalido": 1}
    assert (
        reporte.total_eliminadas
        == reporte.filas_entrada - reporte.filas_salida
    )


def test_una_medida_dañada_que_no_corresponde_al_tipo_no_mata_la_fila():
    # Una lectura de humedad con basura en la columna de temperatura.
    limpio, reporte = limpiar(
        fila(temperatura_c="muy caliente", humedad_relativa_pct="500")
    )

    assert len(limpio) == 1
    assert reporte.eliminadas == {}
    assert reporte.corregidas == {"medida_que_no_aplica": 2}
    assert pd.isna(limpio.loc[0, "temperatura_c"])
    assert pd.isna(limpio.loc[0, "humedad_relativa_pct"])


# --- correcciones ------------------------------------------------------------


def test_se_quitan_los_espacios_sobrantes():
    limpio, reporte = limpiar(
        fila(
            sensor_id=f"  {S1} ",
            tipo=" humedad",
            region_id="2 ",
            humedad_suelo_pct=" 45.5",
        )
    )

    assert limpio.loc[0, "sensor_id"] == S1
    assert limpio.loc[0, "tipo"] == "humedad"
    assert reporte.corregidas == {"espacios_sobrantes": 4}


def test_el_tipo_con_mayusculas_pasa_a_minusculas():
    limpio, reporte = limpiar(fila(tipo="HUMEDAD"))

    assert limpio.loc[0, "tipo"] == "humedad"
    assert reporte.corregidas == {"mayusculas_a_minusculas": 1}


@pytest.mark.parametrize(
    "forma",
    [
        S1.upper(),
        "{" + S1 + "}",
        S1.replace("-", ""),
        "urn:uuid:" + S1,
        S1.upper().replace("-", ""),
    ],
)
def test_un_uuid_en_otra_forma_se_deja_en_la_forma_de_siempre(forma):
    limpio, reporte = limpiar(fila(sensor_id=forma, planta_id=P1.upper()))

    assert limpio.loc[0, "sensor_id"] == S1
    assert limpio.loc[0, "planta_id"] == P1
    assert reporte.corregidas == {"uuid_normalizado": 2}


def test_la_coma_decimal_pasa_a_punto():
    limpio, reporte = limpiar(
        ambiente(temperatura_c="22,5", humedad_relativa_pct="55,25")
    )

    assert limpio.loc[0, "temperatura_c"] == 22.5
    assert limpio.loc[0, "humedad_relativa_pct"] == 55.25
    assert reporte.corregidas == {"coma_decimal": 2}


def test_las_correcciones_de_una_fila_eliminada_no_se_cuentan():
    mala = fila(tipo=" viento ", humedad_suelo_pct="4,5")

    limpio, reporte = limpiar(fila(), mala)

    assert reporte.eliminadas == {"tipo_invalido": 1}
    assert reporte.corregidas == {}


def test_una_fecha_con_zona_distinta_se_pasa_a_utc():
    limpio, _ = limpiar(fila(timestamp="2026-11-27T04:00:00-06:00"))

    assert limpio.loc[0, "timestamp"] == "2026-11-27T10:00:00Z"


@pytest.mark.parametrize(
    ("entrada", "salida"),
    [
        ("2026-11-27T10:00:00.5Z", "2026-11-27T10:00:00.5Z"),
        ("2026-11-27T10:00:00.250000Z", "2026-11-27T10:00:00.25Z"),
        ("2026-11-27T10:00:00.000001Z", "2026-11-27T10:00:00.000001Z"),
        ("2026-11-27 10:00:00Z", "2026-11-27T10:00:00Z"),
        ("2026-11-27t10:00:00Z", "2026-11-27T10:00:00Z"),
        ("2026-11-27T10Z", "2026-11-27T10:00:00Z"),
        ("2026-11-27T10:00Z", "2026-11-27T10:00:00Z"),
        ("2026-11-27T10:00:00+0000", "2026-11-27T10:00:00Z"),
    ],
)
def test_formas_de_escribir_la_fecha(entrada, salida):
    limpio, reporte = limpiar(fila(timestamp=entrada))

    assert reporte.eliminadas == {}
    assert limpio.loc[0, "timestamp"] == salida


# --- duplicados --------------------------------------------------------------


def test_un_duplicado_exacto_se_elimina_y_queda_la_primera():
    limpio, reporte = limpiar(
        fila(), fila(), fila(timestamp="2026-11-27T11:00:00Z")
    )

    assert reporte.eliminadas == {"duplicado_exacto": 1}
    assert limpio["timestamp"].tolist() == [
        "2026-11-27T10:00:00Z",
        "2026-11-27T11:00:00Z",
    ]


def test_45_5_y_45_50_son_la_misma_medida():
    limpio, reporte = limpiar(
        fila(humedad_suelo_pct="45.5"), fila(humedad_suelo_pct="45.50")
    )

    assert reporte.eliminadas == {"duplicado_exacto": 1}


def test_mismo_sensor_y_mismo_instante_con_otro_valor_conserva_la_primera():
    limpio, reporte = limpiar(
        fila(humedad_suelo_pct="40"), fila(humedad_suelo_pct="60")
    )

    assert reporte.eliminadas == {"duplicado_de_clave": 1}
    assert limpio["humedad_suelo_pct"].tolist() == [40.0]


def test_el_mismo_instante_con_la_misma_zona_escrita_distinto_es_duplicado():
    limpio, reporte = limpiar(
        fila(timestamp="2026-11-27T10:00:00Z"),
        fila(timestamp="2026-11-27T04:00:00-06:00"),
    )

    assert reporte.eliminadas == {"duplicado_exacto": 1}


def test_distinto_sensor_o_distinto_instante_no_es_duplicado():
    limpio, reporte = limpiar(
        fila(),
        fila(sensor_id=S2),
        fila(timestamp="2026-11-27T10:00:01Z"),
    )

    assert reporte.eliminadas == {}
    assert len(limpio) == 3


def test_las_filas_malas_repetidas_cuentan_por_su_error_y_no_como_duplicado():
    mala = fila(humedad_suelo_pct="500")

    limpio, reporte = limpiar(mala, mala, fila())

    assert reporte.eliminadas == {"fuera_de_rango": 2}


def test_una_lectura_buena_igual_a_una_mala_no_se_pierde():
    # La mala (fuera de rango) está primero: no debe "ganarle" a la buena.
    limpio, reporte = limpiar(fila(humedad_suelo_pct="500"), fila())

    assert len(limpio) == 1
    assert limpio.loc[0, "humedad_suelo_pct"] == 45.5


# --- valores atípicos --------------------------------------------------------


def serie_de_humedad(sensor, valores, planta=P1):
    return [
        fila(
            sensor_id=sensor,
            planta_id=planta,
            timestamp=(INICIO + timedelta(hours=n)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            humedad_suelo_pct=str(valor),
        )
        for n, valor in enumerate(valores)
    ]


NORMALES = [40, 42, 44, 41, 43, 45, 42, 44, 41, 43]


def test_un_pico_se_marca_pero_no_se_borra():
    limpio, reporte = limpiar(*serie_de_humedad(S1, [*NORMALES, 99]))

    assert len(limpio) == 11
    assert limpio[COLUMNA_ATIPICO].sum() == 1
    assert limpio.loc[
        limpio[COLUMNA_ATIPICO], "humedad_suelo_pct"
    ].tolist() == [99.0]
    assert reporte.atipicas_marcadas == 1
    assert reporte.eliminadas == {}


def test_con_eliminar_el_pico_se_descarta():
    limpio, reporte = limpiar(
        *serie_de_humedad(S1, [*NORMALES, 99]), atipicos="eliminar"
    )

    assert len(limpio) == 10
    assert not limpio[COLUMNA_ATIPICO].any()
    assert reporte.eliminadas == {"atipico": 1}
    assert reporte.atipicas_marcadas == 0


def test_un_valor_bajo_tambien_es_atipico():
    limpio, _ = limpiar(*serie_de_humedad(S1, [*NORMALES, 1]))

    assert limpio.loc[
        limpio[COLUMNA_ATIPICO], "humedad_suelo_pct"
    ].tolist() == [1.0]


def test_atipico_es_respecto_a_su_propio_sensor():
    # 90 es normal para el sensor B y raro para el sensor A.
    sensor_b = "a1a1a1a1-0000-4000-8000-0000000000bb"
    filas = serie_de_humedad(S1, [*NORMALES, 90]) + serie_de_humedad(
        sensor_b, [88, 90, 92, 89, 91, 90, 93, 88, 92, 90]
    )

    limpio, reporte = limpiar(*filas)

    marcados = limpio[limpio[COLUMNA_ATIPICO]]
    assert marcados["sensor_id"].tolist() == [S1]
    assert reporte.atipicas_marcadas == 1


def test_con_pocos_datos_por_sensor_no_se_marca_nada():
    limpio, reporte = limpiar(
        *serie_de_humedad(S1, [40, 41, 42, 43, 44, 45, 99])
    )

    assert reporte.atipicas_marcadas == 0


def test_con_justo_el_minimo_de_lecturas_ya_se_marca():
    # El mínimo por omisión es 8: con 8 lecturas sí, con 7 no.
    con_ocho = serie_de_humedad(S1, [40, 41, 42, 43, 44, 45, 46, 99])
    con_siete = serie_de_humedad(S1, [40, 41, 42, 43, 44, 45, 99])

    _, ocho = limpiar(*con_ocho)
    _, siete = limpiar(*con_siete)

    assert ocho.atipicas_marcadas == 1
    assert siete.atipicas_marcadas == 0


def test_el_minimo_por_sensor_se_puede_cambiar():
    filas = serie_de_humedad(S1, [40, 41, 42, 43, 44, 45, 99])

    _, reporte = limpiar(*filas, minimo_por_sensor=5)

    assert reporte.atipicas_marcadas == 1


def test_si_casi_todo_es_igual_no_se_marca_nada():
    # Rango intercuartílico de 0: cualquier cambio parecería «extremo».
    _, reporte = limpiar(*serie_de_humedad(S1, [40] * 10 + [41]))

    assert reporte.atipicas_marcadas == 0


def test_un_factor_mas_chico_marca_mas():
    filas = serie_de_humedad(S1, [*NORMALES, 49])

    _, estricto = limpiar(*filas, factor_iqr=3.0)
    _, sensible = limpiar(*filas, factor_iqr=1.0)

    assert estricto.atipicas_marcadas == 0
    assert sensible.atipicas_marcadas == 1


def test_las_filas_malas_no_cuentan_para_decidir_que_es_atipico():
    buenas = serie_de_humedad(S1, [*NORMALES, 99])
    basura = [
        fila(
            sensor_id=S1,
            timestamp=f"2026-12-0{n}T00:00:00Z",
            humedad_suelo_pct="500",
        )
        for n in range(1, 6)
    ]

    sola, _ = limpiar(*buenas)
    con_basura, _ = limpiar(
        *buenas, *basura, ahora=datetime(2027, 1, 1, tzinfo=UTC)
    )

    assert (
        con_basura[COLUMNA_ATIPICO].tolist() == sola[COLUMNA_ATIPICO].tolist()
    )


def test_los_atipicos_de_ambiente_se_marcan_por_cada_medida():
    filas = [
        ambiente(
            timestamp=(INICIO + timedelta(hours=n)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            temperatura_c=str(t),
            humedad_relativa_pct=str(h),
        )
        for n, (t, h) in enumerate(
            [
                (22, 55),
                (23, 56),
                (22, 54),
                (24, 55),
                (23, 57),
                (22, 55),
                (23, 54),
                (24, 56),
                (22, 55),
                (55, 55),
            ]
        )
    ]

    limpio, reporte = limpiar(*filas)

    assert reporte.atipicas_marcadas == 1
    assert limpio.loc[limpio[COLUMNA_ATIPICO], "temperatura_c"].tolist() == [
        55.0
    ]


def test_las_opciones_de_atipicos_se_validan():
    with pytest.raises(OpcionNoPermitida):
        limpiar(fila(), atipicos="borrar")
    with pytest.raises(FormatoInvalido):
        limpiar(fila(), factor_iqr=0)
    with pytest.raises(FormatoInvalido):
        limpiar(fila(), minimo_por_sensor=0)


# --- forma de la entrada y de la salida -------------------------------------


def test_la_salida_tiene_los_tipos_correctos():
    limpio, _ = limpiar(fila(), ambiente())

    assert str(limpio["region_id"].dtype) == "int64"
    assert str(limpio["humedad_suelo_pct"].dtype) == "float64"
    assert str(limpio[COLUMNA_ATIPICO].dtype) == "bool"
    assert list(limpio.columns) == [*COLUMNAS_LECTURAS, COLUMNA_ATIPICO]


def test_el_indice_de_la_salida_es_consecutivo():
    limpio, _ = limpiar(fila(tipo="viento"), fila(), fila(sensor_id=S2))

    assert limpio.index.tolist() == [0, 1]


def test_no_modifica_la_tabla_de_entrada():
    entrada = tabla(fila(sensor_id=f" {S1.upper()} "), fila(tipo="viento"))
    copia = entrada.copy()

    limpiar_lecturas(entrada, ahora=AHORA)

    pd.testing.assert_frame_equal(entrada, copia)


def test_una_tabla_vacia():
    limpio, reporte = limpiar_lecturas(tabla(), ahora=AHORA)

    assert limpio.empty
    assert reporte.filas_entrada == 0
    assert reporte.filas_salida == 0


def test_si_todo_se_elimina_queda_una_tabla_vacia_con_sus_columnas():
    limpio, reporte = limpiar(fila(tipo="viento"))

    assert limpio.empty
    assert list(limpio.columns) == [*COLUMNAS_LECTURAS, COLUMNA_ATIPICO]
    assert reporte.filas_salida == 0


def test_faltan_columnas_obligatorias():
    with pytest.raises(FormatoInvalido) as error:
        limpiar_lecturas(pd.DataFrame({"sensor_id": [S1]}), ahora=AHORA)

    assert "region_id" in str(error.value)


def test_las_columnas_de_medidas_pueden_faltar():
    minima = pd.DataFrame(
        [
            {
                "sensor_id": S1,
                "planta_id": P1,
                "region_id": "2",
                "tipo": "humedad",
                "timestamp": "2026-11-27T10:00:00Z",
                "humedad_suelo_pct": "45.5",
            }
        ]
    )

    limpio, reporte = limpiar_lecturas(minima, ahora=AHORA)

    assert reporte.eliminadas == {}
    assert len(limpio) == 1


def test_ahora_debe_tener_zona_horaria():
    with pytest.raises(FechaInvalida):
        limpiar_lecturas(tabla(fila()), ahora=datetime(2026, 11, 27, 12))


def test_sin_ahora_usa_la_hora_real():
    limpio, _ = limpiar_lecturas(tabla(fila(timestamp="2999-01-01T00:00:00Z")))

    assert limpio.empty


def test_los_tipos_conocidos_son_los_del_dominio():
    assert set(TIPOS) == set(LecturaSensor._registro)  # noqa: SLF001


# --- el reporte ---


def test_el_reporte_cuadra_siempre():
    _, reporte = limpiar(
        fila(),
        fila(),
        fila(tipo="viento"),
        fila(humedad_suelo_pct="500"),
        fila(sensor_id=S2),
    )

    assert reporte.filas_entrada == 5
    assert reporte.filas_salida == 2
    assert reporte.total_eliminadas == 3
    assert (
        reporte.filas_entrada
        == reporte.filas_salida + reporte.total_eliminadas
    )


def test_el_reporte_como_diccionario():
    _, reporte = limpiar(fila(), fila(tipo="viento"))

    assert reporte.a_diccionario() == {
        "filas_entrada": 2,
        "filas_salida": 1,
        "filas_eliminadas": 1,
        "eliminadas_por_motivo": {"tipo_invalido": 1},
        "celdas_corregidas": {},
        "atipicas_marcadas": 0,
    }


def test_dos_reportes_no_comparten_sus_diccionarios():
    uno = ReporteLimpieza()
    otro = ReporteLimpieza()

    uno.eliminadas["x"] = 1

    assert otro.eliminadas == {}


# --- leer el archivo crudo ---------------------------------------------------


def test_lo_crudo_se_lee_como_texto_sin_interpretar():
    ruta = Path(EJEMPLOS / "lecturas.csv")

    crudo = leer_lecturas_crudas(ruta)

    assert crudo.shape == (6, 8)
    assert crudo.loc[0, "humedad_suelo_pct"] == "45.5"
    assert crudo.loc[0, "temperatura_c"] == ""


def test_lo_crudo_no_convierte_ceros_a_la_izquierda_ni_exponentes(tmp_path):
    ruta = escribir_csv_crudo(
        tmp_path / "x.csv", [fila(region_id="007", humedad_suelo_pct="1e3")]
    )

    crudo = leer_lecturas_crudas(ruta)

    assert crudo.loc[0, "region_id"] == "007"
    assert crudo.loc[0, "humedad_suelo_pct"] == "1e3"


def test_lo_crudo_acepta_el_bom_de_excel(tmp_path):
    ruta = tmp_path / "bom.csv"
    contenido = ",".join(COLUMNAS_LECTURAS) + "\n"
    ruta.write_bytes(contenido.encode("utf-8-sig"))

    crudo = leer_lecturas_crudas(ruta)

    assert list(crudo.columns) == list(COLUMNAS_LECTURAS)


def test_una_fila_corta_rechaza_el_archivo_completo(tmp_path):
    ruta = tmp_path / "corta.csv"
    encabezado = ",".join(COLUMNAS_LECTURAS)
    ruta.write_text(
        f"{encabezado}\n{S1},{P1},2,humedad,2026-11-27T10:00:00Z\n",
        encoding="utf-8",
    )

    with pytest.raises(FormatoInvalido):
        leer_lecturas_crudas(ruta)


def test_un_csv_solo_con_encabezado_da_una_tabla_vacia(tmp_path):
    ruta = tmp_path / "vacio.csv"
    ruta.write_text(",".join(COLUMNAS_LECTURAS) + "\n", encoding="utf-8")

    crudo = leer_lecturas_crudas(ruta)
    limpio, reporte = limpiar_lecturas(crudo, ahora=AHORA)

    assert crudo.empty
    assert limpio.empty
    assert reporte.filas_entrada == 0


def test_a_un_csv_sin_las_columnas_obligatorias_se_le_avisa(tmp_path):
    ruta = tmp_path / "otro.csv"
    ruta.write_text("a,b\n1,2\n", encoding="utf-8")

    with pytest.raises(FormatoInvalido) as error:
        leer_lecturas_crudas(ruta)

    assert "sensor_id" in str(error.value)


@pytest.mark.parametrize(
    "contenido",
    [
        b"",
        b"sensor_id,planta_id,region_id,tipo,timestamp\n1,2,3,4,5,6\n",
        b"\xff\xfe\x00no es utf8",
    ],
)
def test_lo_crudo_mal_construido_se_rechaza(tmp_path, contenido):
    ruta = tmp_path / "malo.csv"
    ruta.write_bytes(contenido)

    with pytest.raises(FormatoInvalido):
        leer_lecturas_crudas(ruta)


def test_lo_crudo_que_no_existe(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        leer_lecturas_crudas(tmp_path / "falta.csv")


def test_lo_crudo_demasiado_grande_se_rechaza(tmp_path):
    ruta = escribir_csv_crudo(tmp_path / "x.csv", [fila()])

    with pytest.raises(ArchivoDemasiadoGrande):
        leer_lecturas_crudas(ruta, tamano_maximo=10)


def test_lo_crudo_se_puede_borrar_enseguida(tmp_path):
    """El archivo se abrió con with: en Windows no queda bloqueado."""
    ruta = escribir_csv_crudo(tmp_path / "x.csv", [fila()])
    leer_lecturas_crudas(ruta)

    ruta.unlink()

    assert not ruta.exists()


# --- de archivo a archivo ---


def test_limpiar_archivo_escribe_el_csv_y_el_reporte(tmp_path):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv",
        [fila(), fila(), fila(tipo="viento"), ambiente(temperatura_c="22,5")],
    )
    salida = tmp_path / "limpio.csv"
    informe = tmp_path / "reporte.json"

    reporte = limpiar_archivo(entrada, salida, informe, ahora=AHORA)

    assert reporte.filas_salida == 2
    escrito = json.loads(informe.read_text(encoding="utf-8"))
    assert escrito == reporte.a_diccionario()
    assert escrito["eliminadas_por_motivo"] == {
        "duplicado_exacto": 1,
        "tipo_invalido": 1,
    }
    limpio = pd.read_csv(salida, dtype=str, keep_default_na=False)
    assert len(limpio) == 2
    assert list(limpio.columns) == [*COLUMNAS_LECTURAS, COLUMNA_ATIPICO]


def test_el_csv_limpio_se_carga_sin_errores_con_la_validacion_del_dominio(
    tmp_path,
):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv",
        [
            fila(),
            fila(tipo="viento"),
            ambiente(temperatura_c="22,5"),
            fila(region_id="9"),
        ],
    )
    salida = tmp_path / "limpio.csv"

    reporte = limpiar_archivo(entrada, salida, ahora=AHORA)
    cargado = cargar_lecturas_csv(salida)

    assert cargado.errores == []
    assert len(cargado.lecturas) == reporte.filas_salida == 2


def test_sin_ruta_de_reporte_no_se_escribe_el_json(tmp_path):
    entrada = escribir_csv_crudo(tmp_path / "crudo.csv", [fila()])

    limpiar_archivo(entrada, tmp_path / "limpio.csv", ahora=AHORA)

    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "crudo.csv",
        "limpio.csv",
    ]


def test_limpiar_archivo_no_toca_el_original(tmp_path):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv", [fila(), fila(tipo="viento")]
    )
    antes = entrada.read_bytes()

    limpiar_archivo(entrada, tmp_path / "limpio.csv", ahora=AHORA)

    assert entrada.read_bytes() == antes


def test_si_el_crudo_no_existe_no_se_crea_nada(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        limpiar_archivo(tmp_path / "falta.csv", tmp_path / "limpio.csv")

    assert list(tmp_path.iterdir()) == []


def test_limpiar_archivo_pasa_las_opciones(tmp_path):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv", serie_de_humedad(S1, [*NORMALES, 99])
    )

    reporte = limpiar_archivo(
        entrada, tmp_path / "limpio.csv", atipicos="eliminar", ahora=AHORA
    )

    assert reporte.eliminadas == {"atipico": 1}


# --- contra la validación del dominio (B4/B7), con datos sucios al azar ------


def datos_sucios(semilla, cantidad):
    """Filas con fallas al azar. Cada una trae un sensor y un instante únicos.

    Así ningún duplicado ni atípico interviene: lo único que cuenta es si la
    fila es válida o no.
    """
    azar = random.Random(semilla)
    filas = []
    for n in range(cantidad):
        una = (
            fila(humedad_suelo_pct=str(azar.randint(0, 100)))
            if azar.random() < 0.6
            else ambiente(
                temperatura_c=str(azar.randint(-20, 60)),
                humedad_relativa_pct=str(azar.randint(0, 100)),
            )
        )
        una["sensor_id"] = f"a1a1a1a1-0000-4000-8000-{n:012d}"
        una["timestamp"] = (INICIO + timedelta(minutes=n)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        for _ in range(azar.choice([0, 0, 1, 2])):
            una.update(azar.choice(FALLAS))
        filas.append(una)
    return filas


FALLAS = [
    {"tipo": "viento"},
    {"tipo": ""},
    {"tipo": "HUMEDAD"},
    {"sensor_id": "x"},
    {"planta_id": ""},
    {"region_id": "9"},
    {"region_id": "dos"},
    {"humedad_suelo_pct": "500"},
    {"humedad_suelo_pct": "4,5"},
    {"humedad_suelo_pct": "mucha"},
    {"humedad_suelo_pct": ""},
    {"temperatura_c": "99"},
    {"temperatura_c": "22,5"},
    {"temperatura_c": ""},
    {"humedad_relativa_pct": "-3"},
    {"timestamp": "2026-11-27T10:00:00"},
    {"timestamp": "2999-01-01T00:00:00Z"},
    {"timestamp": "ayer"},
    {"timestamp": "2026-11-27T10Z"},
    {"timestamp": "2026-11-27 10:00:00-06:00"},
    {"planta_id": "{" + P1.upper() + "}"},
    {"planta_id": P1.replace("-", "")},
    {"tipo": " humedad "},
]


@pytest.mark.parametrize("semilla", [1, 2, 3, 4, 5])
def test_todo_lo_que_sale_limpio_pasa_la_validacion_del_dominio(
    tmp_path, semilla
):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv", datos_sucios(semilla, 400)
    )
    salida = tmp_path / "limpio.csv"

    reporte = limpiar_archivo(entrada, salida, ahora=DESPUES)
    cargado = cargar_lecturas_csv(salida)

    assert cargado.errores == []
    assert len(cargado.lecturas) == reporte.filas_salida
    assert (
        reporte.filas_entrada
        == reporte.filas_salida + reporte.total_eliminadas
    )
    assert reporte.filas_salida > 100  # el generador no elimina casi todo


@pytest.mark.parametrize("semilla", [1, 2, 3, 4, 5])
def test_lo_que_el_dominio_acepta_nunca_se_pierde_en_la_limpieza(
    tmp_path, semilla
):
    entrada = escribir_csv_crudo(
        tmp_path / "crudo.csv", datos_sucios(semilla, 400)
    )
    salida = tmp_path / "limpio.csv"

    # El dominio carga el archivo tal cual (con el reloj real, que ya pasó de
    # DESPUES); la limpieza lo repara además.
    aceptadas = {
        (str(x.sensor_id), x.timestamp)
        for x in cargar_lecturas_csv(entrada).lecturas
    }
    limpiar_archivo(entrada, salida, ahora=DESPUES)
    quedaron = {
        (str(x.sensor_id), x.timestamp)
        for x in cargar_lecturas_csv(salida).lecturas
    }

    assert aceptadas <= quedaron


def test_con_muchas_filas_las_cuentas_cuadran():
    azar = random.Random(7)
    filas = datos_sucios(7, 20_000)
    azar.shuffle(filas)

    limpio, reporte = limpiar(*filas, ahora=DESPUES)

    assert reporte.filas_entrada == 20_000
    assert len(limpio) == reporte.filas_salida
    assert (
        reporte.filas_entrada
        == reporte.filas_salida + reporte.total_eliminadas
    )
