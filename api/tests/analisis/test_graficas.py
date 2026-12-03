"""Pruebas de las gráficas (plantas.analisis.graficas).

Tres partes: los números que salen de la preparación de datos (con tablas
pequeñas cuyo resultado se calcula a mano), lo que dibuja cada gráfica (lo
que está en la figura, no cómo se ve) y los archivos que se escriben.
"""

import csv
from pathlib import Path
from uuid import UUID

import pandas as pd
import pytest

from plantas.analisis import graficas as g
from plantas.analisis.graficas import SinDatosError
from plantas.datos.lecturas_archivo import COLUMNAS_LECTURAS
from plantas.datos.reportes import AlertaDeReporte, PlantaDeReporte
from tests.datos.falsos import ConexionFalsa, OperationalError


def uuid(n):
    return UUID(int=n)


def planta(n, region=1, especie="Pothos", minimo=40.0, maximo=60.0, **c):
    datos = {
        "region_id": region,
        "planta_id": uuid(n),
        "especie_id": 1,
        "especie": especie,
        "humedad_ideal_min": minimo,
        "humedad_ideal_max": maximo,
        "estatus": "activa",
        "humedad_actual": None,
    }
    datos.update(c)
    return PlantaDeReporte(**datos)


def alerta(n, tipo="humedad_baja", estado="pendiente", region=1):
    return AlertaDeReporte(region, uuid(n), tipo, estado)


def lecturas(*filas):
    """(planta, tipo, valor) -> tabla como sale del CSV de B8 (textos)."""
    return pd.DataFrame(
        [
            {
                "planta_id": str(uuid(p)),
                "tipo": tipo,
                "humedad_suelo_pct": None if v is None else str(v),
            }
            for p, tipo, v in filas
        ],
        columns=["planta_id", "tipo", "humedad_suelo_pct"],
    )


def tabla(*plantas):
    return g.tabla_de_plantas(list(plantas))


def repetidas(n, valores, tipo="humedad"):
    return [(n, tipo, v) for v in valores]


# --- humedad promedio por planta ---


def test_el_promedio_es_el_de_las_lecturas_de_humedad_de_cada_planta():
    datos = lecturas(
        *repetidas(1, [10, 20, 30, 40, 50]),  # promedio 30
        *repetidas(2, [50, 60, 70, 80, 90]),  # promedio 70
    )

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1), planta(2)))

    assert list(r["promedio"]) == [30.0, 70.0]
    assert list(r["lecturas"]) == [5, 5]


def test_van_de_la_mas_seca_a_la_mas_humeda_con_empate_por_id():
    datos = lecturas(
        *repetidas(3, [50] * 5),
        *repetidas(1, [20] * 5),
        *repetidas(2, [20] * 5),
    )

    r = g.humedad_promedio_por_planta(
        datos, tabla(planta(1), planta(2), planta(3))
    )

    assert list(r["promedio"]) == [20.0, 20.0, 50.0]
    assert [e[-8:] for e in r["planta"]] == [
        str(uuid(1))[:8],
        str(uuid(2))[:8],
        str(uuid(3))[:8],
    ]


def test_las_lecturas_de_ambiente_no_cuentan():
    datos = lecturas(
        *repetidas(1, [10] * 5), *repetidas(1, [90] * 5, "ambiente")
    )

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1)))

    assert list(r["promedio"]) == [10.0]
    assert list(r["lecturas"]) == [5]


def test_las_celdas_vacias_o_con_basura_no_cuentan():
    datos = lecturas(
        *repetidas(1, [10] * 5), (1, "humedad", None), (1, "humedad", "mucha")
    )

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1)))

    assert list(r["lecturas"]) == [5]
    assert list(r["promedio"]) == [10.0]


def test_con_menos_lecturas_que_el_minimo_no_sale():
    datos = lecturas(
        *repetidas(1, [10] * (g.MINIMO_DE_LECTURAS - 1)),
        *repetidas(2, [10] * g.MINIMO_DE_LECTURAS),
    )

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1), planta(2)))

    assert len(r) == 1
    assert r["planta"][0].endswith(str(uuid(2))[:8])


def test_el_minimo_de_lecturas_se_puede_cambiar():
    datos = lecturas(*repetidas(1, [10, 20]))

    r = g.humedad_promedio_por_planta(
        datos, tabla(planta(1)), minimo_de_lecturas=2
    )

    assert list(r["promedio"]) == [15.0]


def test_solo_cuentan_las_plantas_activas_y_conocidas():
    datos = lecturas(
        *repetidas(1, [10] * 5),
        *repetidas(2, [10] * 5),
        *repetidas(3, [10] * 5),  # no está en PostgreSQL
    )

    r = g.humedad_promedio_por_planta(
        datos, tabla(planta(1), planta(2, estatus="fallecida"))
    )

    assert len(r) == 1
    assert r["planta"][0].endswith(str(uuid(1))[:8])


def test_el_id_de_las_lecturas_en_mayusculas_encuentra_su_planta():
    # Un UUID con letras: en mayúsculas es distinto de en minúsculas.
    n = 0xABCDEF
    datos = lecturas(*repetidas(n, [10] * 5))
    assert datos["planta_id"][0] != datos["planta_id"][0].upper()
    datos["planta_id"] = datos["planta_id"].str.upper()

    r = g.humedad_promedio_por_planta(datos, tabla(planta(n)))

    assert len(r) == 1


def test_fuera_del_rango_ideal_de_su_especie():
    datos = lecturas(
        *repetidas(1, [39.9] * 5),  # debajo del mínimo (40)
        *repetidas(2, [40] * 5),  # justo en el mínimo: dentro
        *repetidas(3, [60] * 5),  # justo en el máximo: dentro
        *repetidas(4, [60.1] * 5),  # arriba del máximo
    )

    r = g.humedad_promedio_por_planta(
        datos, tabla(*[planta(n) for n in (1, 2, 3, 4)])
    )

    fuera = dict(zip(r["promedio"], r["fuera_del_rango"], strict=True))
    assert fuera == {39.9: True, 40.0: False, 60.0: False, 60.1: True}


def test_cada_planta_usa_el_rango_de_su_propia_especie():
    datos = lecturas(*repetidas(1, [20] * 5), *repetidas(2, [20] * 5))

    r = g.humedad_promedio_por_planta(
        datos,
        tabla(
            planta(1, especie="Cactus", minimo=10, maximo=30),
            planta(2, especie="Helecho", minimo=60, maximo=80),
        ),
    )

    por_especie = {
        e.split(" · ")[0]: f
        for e, f in zip(r["planta"], r["fuera_del_rango"], strict=True)
    }
    assert por_especie == {"Cactus": False, "Helecho": True}


def test_el_tope_recorta_a_las_mas_secas():
    datos = lecturas(
        *[x for n in range(1, 6) for x in repetidas(n, [n * 10] * 5)]
    )

    r = g.humedad_promedio_por_planta(
        datos, tabla(*[planta(n) for n in range(1, 6)]), tope=2
    )

    assert list(r["promedio"]) == [10.0, 20.0]


def test_la_etiqueta_lleva_la_especie_y_el_id_corto_pero_no_un_apodo():
    datos = lecturas(*repetidas(1, [10] * 5))

    r = g.humedad_promedio_por_planta(
        datos, tabla(planta(1, especie="Cactus"))
    )

    assert r["planta"][0] == f"Cactus · {str(uuid(1))[: g.CARACTERES_DE_ID]}"


def test_el_promedio_se_redondea_a_un_decimal():
    datos = lecturas(*repetidas(1, [10, 10, 10, 10, 11]))

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1)))

    assert list(r["promedio"]) == [10.2]


def test_trae_la_region_con_su_nombre():
    datos = lecturas(*repetidas(1, [10] * 5))

    r = g.humedad_promedio_por_planta(datos, tabla(planta(1, region=3)))

    assert list(r["region"]) == ["Sur"]


def test_sin_plantas_con_lecturas_suficientes_no_hay_grafica():
    with pytest.raises(SinDatosError):
        g.humedad_promedio_por_planta(
            lecturas(*repetidas(1, [10, 20])), tabla(planta(1))
        )
    with pytest.raises(SinDatosError):
        g.humedad_promedio_por_planta(lecturas(), tabla(planta(1)))


def test_la_tabla_de_lecturas_debe_traer_sus_columnas():
    with pytest.raises(ValueError, match="humedad_suelo_pct"):
        g.humedad_promedio_por_planta(
            pd.DataFrame({"planta_id": [], "tipo": []}), tabla(planta(1))
        )


# --- plantas con más alertas de riego ---


def test_cuenta_las_alertas_de_cada_tipo_y_el_total():
    alertas = g.tabla_de_alertas(
        [
            alerta(1, "humedad_baja"),
            alerta(1, "humedad_baja", "atendida"),
            alerta(1, "riego_pendiente"),
            alerta(2, "riego_pendiente"),
        ]
    )

    r = g.plantas_con_mas_alertas_de_riego(
        alertas, tabla(planta(1), planta(2))
    )

    primero, segundo = r.to_dict("records")
    assert (
        primero["humedad_baja"],
        primero["riego_pendiente"],
        primero["total"],
    ) == (2, 1, 3)
    assert (
        segundo["humedad_baja"],
        segundo["riego_pendiente"],
        segundo["total"],
    ) == (0, 1, 1)


def test_otros_tipos_de_alerta_no_cuentan():
    alertas = g.tabla_de_alertas(
        [
            alerta(1, "humedad_alta"),
            alerta(1, "temperatura"),
            alerta(2, "humedad_baja"),
        ]
    )

    r = g.plantas_con_mas_alertas_de_riego(
        alertas, tabla(planta(1), planta(2))
    )

    assert len(r) == 1
    assert r["planta"][0].endswith(str(uuid(2))[:8])


def test_van_de_mas_a_menos_alertas_con_empate_por_id():
    alertas = g.tabla_de_alertas(
        [alerta(3), alerta(3), alerta(2), alerta(2), alerta(1)]
    )

    r = g.plantas_con_mas_alertas_de_riego(
        alertas, tabla(planta(1), planta(2), planta(3))
    )

    assert list(r["total"]) == [2, 2, 1]
    assert r["planta"][0].endswith(str(uuid(2))[:8])
    assert r["planta"][1].endswith(str(uuid(3))[:8])


def test_el_tope_recorta_a_las_que_mas_tienen():
    alertas = g.tabla_de_alertas(
        [alerta(n) for n in range(1, 6) for _ in range(n)]
    )

    r = g.plantas_con_mas_alertas_de_riego(
        alertas, tabla(*[planta(n) for n in range(1, 6)]), tope=2
    )

    assert list(r["total"]) == [5, 4]


def test_las_alertas_de_una_planta_desconocida_no_salen():
    alertas = g.tabla_de_alertas([alerta(1), alerta(9)])

    r = g.plantas_con_mas_alertas_de_riego(alertas, tabla(planta(1)))

    assert len(r) == 1


def test_siempre_trae_las_dos_columnas_de_tipo_aunque_solo_haya_una():
    alertas = g.tabla_de_alertas([alerta(1, "riego_pendiente")])

    r = g.plantas_con_mas_alertas_de_riego(alertas, tabla(planta(1)))

    assert list(r.columns) == [
        "planta",
        "region",
        "humedad_baja",
        "riego_pendiente",
        "total",
    ]
    assert r["humedad_baja"][0] == 0


def test_sin_alertas_de_riego_no_hay_grafica():
    with pytest.raises(SinDatosError):
        g.plantas_con_mas_alertas_de_riego(
            g.tabla_de_alertas([]), tabla(planta(1))
        )
    with pytest.raises(SinDatosError):
        g.plantas_con_mas_alertas_de_riego(
            g.tabla_de_alertas([alerta(9)]), tabla(planta(1))
        )
    with pytest.raises(SinDatosError):
        g.plantas_con_mas_alertas_de_riego(
            g.tabla_de_alertas([alerta(1, "temperatura")]), tabla(planta(1))
        )


# --- especies por región ---


def test_cuenta_plantas_por_especie_y_region_con_las_tres_regiones():
    plantas = tabla(
        planta(1, region=1, especie="Cactus"),
        planta(2, region=1, especie="Cactus"),
        planta(3, region=3, especie="Cactus"),
        planta(4, region=2, especie="Menta"),
    )

    r = g.especies_por_region(plantas)

    assert r.to_dict("records") == [
        {"especie": "Cactus", "Norte": 2, "Centro": 0, "Sur": 1, "total": 3},
        {"especie": "Menta", "Norte": 0, "Centro": 1, "Sur": 0, "total": 1},
    ]


def test_siempre_aparecen_las_tres_regiones_aunque_falte_una():
    r = g.especies_por_region(tabla(planta(1, region=2)))

    assert list(r.columns) == ["especie", "Norte", "Centro", "Sur", "total"]


def test_las_plantas_que_no_estan_activas_no_cuentan():
    plantas = tabla(
        planta(1, especie="A"),
        planta(2, especie="B", estatus="fallecida"),
        planta(3, especie="C", estatus="regalada"),
    )

    r = g.especies_por_region(plantas)

    assert list(r["especie"]) == ["A"]


def test_ordena_por_total_y_desempata_por_nombre_y_recorta_al_tope():
    plantas = tabla(
        planta(1, especie="Zeta"),
        planta(2, especie="Zeta"),
        planta(3, especie="Beta"),
        planta(4, especie="Alfa"),
        planta(5, especie="Omega"),
    )

    r = g.especies_por_region(plantas, tope=3)

    assert list(r["especie"]) == ["Zeta", "Alfa", "Beta"]


def test_sin_plantas_activas_no_hay_grafica():
    with pytest.raises(SinDatosError):
        g.especies_por_region(tabla(planta(1, estatus="fallecida")))
    with pytest.raises(SinDatosError):
        g.especies_por_region(tabla())


# --- dibujo ---


def textos(figura):
    """Todo el texto visible de una figura."""
    encontrados = [t.get_text() for t in figura.texts]
    for eje in figura.axes:
        encontrados += [t.get_text() for t in eje.get_yticklabels()]
        encontrados += [t.get_text() for t in eje.texts]
        encontrados.append(eje.get_xlabel())
    for leyenda in figura.legends:
        encontrados += [t.get_text() for t in leyenda.get_texts()]
    return [t for t in encontrados if t]


def barras(figura):
    return figura.axes[0].patches


def pixeles(figura, barra):
    figura.canvas.draw()
    caja = barra.get_window_extent()
    return caja.height


def datos_de_humedad():
    lect = lecturas(
        *repetidas(1, [20] * 5),
        *repetidas(2, [50] * 5),
        *repetidas(3, [90] * 5),
    )
    return g.humedad_promedio_por_planta(
        lect, tabla(planta(1), planta(2), planta(3))
    )


def test_humedad_una_barra_por_planta_con_su_valor():
    datos = datos_de_humedad()

    figura = g.dibujar_humedad_promedio(datos, pie="pie de prueba")

    assert [b.get_width() for b in barras(figura)] == [20.0, 50.0, 90.0]
    visibles = textos(figura)
    assert "Humedad promedio por planta" in visibles
    assert "20.0 %" in visibles and "90.0 %" in visibles
    assert "pie de prueba" in visibles
    assert "Humedad del suelo (%)" in visibles


def test_humedad_la_primera_fila_es_la_mas_seca_y_va_arriba():
    figura = g.dibujar_humedad_promedio(datos_de_humedad())

    eje = figura.axes[0]
    etiquetas = [t.get_text() for t in eje.get_yticklabels()]
    assert etiquetas == list(datos_de_humedad()["planta"])
    assert eje.get_ylim()[0] > eje.get_ylim()[1]  # eje invertido


def test_humedad_color_distinto_para_lo_que_queda_fuera_del_rango():
    from matplotlib.colors import to_hex

    figura = g.dibujar_humedad_promedio(datos_de_humedad())

    colores = [b.get_facecolor() for b in barras(figura)]
    assert [to_hex(c) for c in colores] == [g.NARANJA, g.AZUL, g.NARANJA]


def test_humedad_eje_de_0_a_100_y_leyenda_de_dos_entradas():
    figura = g.dibujar_humedad_promedio(datos_de_humedad())

    assert figura.axes[0].get_xlim() == (0, 100)
    (leyenda,) = figura.legends
    assert len(leyenda.get_texts()) == 2


def test_ninguna_barra_pasa_de_24_pixeles_ni_baja_de_12():
    for dibujar, datos in (
        (g.dibujar_humedad_promedio, datos_de_humedad()),
        (g.dibujar_alertas_de_riego, datos_de_alertas()),
        (g.dibujar_especies_por_region, datos_de_especies()),
    ):
        figura = dibujar(datos)

        alturas = {round(pixeles(figura, b)) for b in barras(figura)}

        assert max(alturas) <= 24, dibujar.__name__
        assert min(alturas) >= 12, dibujar.__name__


def datos_de_alertas():
    alertas = g.tabla_de_alertas(
        [alerta(1, "humedad_baja")] * 3
        + [alerta(1, "riego_pendiente")] * 2
        + [alerta(2, "riego_pendiente")]
    )
    return g.plantas_con_mas_alertas_de_riego(
        alertas, tabla(planta(1), planta(2))
    )


def test_alertas_apila_los_dos_tipos_con_el_total_al_final():
    figura = g.dibujar_alertas_de_riego(datos_de_alertas())

    # Dos grupos de barras (un tipo cada uno): primero humedad_baja y luego
    # riego_pendiente; cada una empieza donde termina la anterior.
    baja = barras(figura)[:2]
    riego = barras(figura)[2:]
    # Planta 1: 3 de humedad baja y 2 de riego; planta 2: 1 de riego. Cada
    # segmento mide su cuenta menos el hueco de ~2 px.
    assert 2.9 < baja[0].get_width() < 3
    assert baja[1].get_width() == 0
    assert 1.9 < riego[0].get_width() < 2
    assert 0.9 < riego[1].get_width() < 1
    assert riego[1].get_x() == 0
    assert baja[0].get_x() == 0
    assert riego[0].get_x() == 3.0
    visibles = textos(figura)
    assert visibles.count("5") == 1 and visibles.count("1") == 1
    assert "Plantas con más alertas de riego" in visibles


def test_alertas_leyenda_con_los_dos_tipos_y_eje_de_enteros():
    figura = g.dibujar_alertas_de_riego(datos_de_alertas())

    (leyenda,) = figura.legends
    assert [t.get_text() for t in leyenda.get_texts()] == [
        "Humedad baja",
        "Riego pendiente",
    ]
    marcas = list(figura.axes[0].get_xticks())
    assert all(float(m).is_integer() for m in marcas)


def test_alertas_el_hueco_entre_segmentos_es_de_unos_dos_pixeles():
    figura = g.dibujar_alertas_de_riego(datos_de_alertas())
    figura.canvas.draw()

    baja = barras(figura)[0]  # 3 alertas de humedad baja
    riego = barras(figura)[2]  # empieza en 3
    fin_de_baja = baja.get_window_extent().x1
    inicio_de_riego = riego.get_window_extent().x0

    assert 1.0 <= inicio_de_riego - fin_de_baja <= 3.0


def datos_de_especies():
    plantas = tabla(
        planta(1, region=1, especie="Cactus"),
        planta(2, region=2, especie="Cactus"),
        planta(3, region=2, especie="Cactus"),
        planta(4, region=3, especie="Menta"),
    )
    return g.especies_por_region(plantas)


def test_especies_una_barra_por_region_en_cada_especie():
    figura = g.dibujar_especies_por_region(datos_de_especies())

    assert len(barras(figura)) == 2 * 3
    anchos = [b.get_width() for b in barras(figura)]
    # Norte (Cactus, Menta), Centro (Cactus, Menta), Sur (Cactus, Menta)
    assert anchos == [1, 0, 2, 0, 0, 1]


def test_especies_leyenda_con_las_tres_regiones_y_sus_colores():
    from matplotlib.colors import to_hex

    figura = g.dibujar_especies_por_region(datos_de_especies())

    (leyenda,) = figura.legends
    assert [t.get_text() for t in leyenda.get_texts()] == [
        "Norte",
        "Centro",
        "Sur",
    ]
    colores = {to_hex(b.get_facecolor()) for b in barras(figura)}
    assert colores == {g.AZUL, g.NARANJA, g.AQUA}


def test_especies_escribe_el_valor_de_cada_barra_incluso_el_cero():
    figura = g.dibujar_especies_por_region(datos_de_especies())

    visibles = textos(figura)
    assert visibles.count("0") == 3
    assert visibles.count("2") == 1


@pytest.mark.parametrize(
    "dibujar",
    [
        g.dibujar_humedad_promedio,
        g.dibujar_alertas_de_riego,
        g.dibujar_especies_por_region,
    ],
)
def test_sin_datos_no_se_dibuja(dibujar):
    with pytest.raises(SinDatosError):
        dibujar(pd.DataFrame())


def test_los_colores_son_los_validados():
    assert (g.AZUL, g.NARANJA, g.AQUA) == ("#257de0", "#f47230", "#00b894")


# --- archivos ---


def juego_completo():
    plantas = [
        planta(1, region=1, especie="Cactus", minimo=10, maximo=30),
        planta(2, region=2, especie="Menta", minimo=55, maximo=75),
        planta(3, region=3, especie="Cactus", minimo=10, maximo=30),
    ]
    datos = lecturas(
        *repetidas(1, [20] * 5),
        *repetidas(2, [30] * 5),
        *repetidas(3, [25] * 5),
    )
    alertas = [
        alerta(2, "humedad_baja"),
        alerta(2, "riego_pendiente"),
        alerta(1),
    ]
    return datos, plantas, alertas


def test_genera_tres_png_y_tres_csv(tmp_path):
    datos, plantas, alertas = juego_completo()

    escritos = g.generar_graficas(
        datos, plantas, alertas, tmp_path / "sal", pie="x"
    )

    nombres = sorted(p.name for p in escritos)
    assert nombres == [
        "01_humedad_promedio_por_planta.csv",
        "01_humedad_promedio_por_planta.png",
        "02_plantas_con_mas_alertas_de_riego.csv",
        "02_plantas_con_mas_alertas_de_riego.png",
        "03_especies_por_region.csv",
        "03_especies_por_region.png",
    ]
    for ruta in escritos:
        assert ruta.stat().st_size > 0


def test_los_png_son_png_y_no_dicen_con_que_se_hicieron(tmp_path):
    datos, plantas, alertas = juego_completo()

    escritos = g.generar_graficas(datos, plantas, alertas, tmp_path, pie="x")

    for ruta in (p for p in escritos if p.suffix == ".png"):
        contenido = ruta.read_bytes()
        assert contenido.startswith(b"\x89PNG\r\n\x1a\n")
        assert b"Software" not in contenido


def test_el_mismo_dato_da_el_mismo_archivo(tmp_path):
    datos, plantas, alertas = juego_completo()

    g.generar_graficas(datos, plantas, alertas, tmp_path / "a", pie="x")
    g.generar_graficas(datos, plantas, alertas, tmp_path / "b", pie="x")

    for ruta in (tmp_path / "a").glob("*"):
        assert ruta.read_bytes() == (tmp_path / "b" / ruta.name).read_bytes()


def test_el_csv_trae_la_misma_informacion_que_la_grafica(tmp_path):
    datos, plantas, alertas = juego_completo()

    g.generar_graficas(datos, plantas, alertas, tmp_path, pie="x")

    with open(
        tmp_path / "03_especies_por_region.csv", encoding="utf-8", newline=""
    ) as f:
        filas = list(csv.DictReader(f))
    assert filas == [
        {
            "especie": "Cactus",
            "Norte": "1",
            "Centro": "0",
            "Sur": "1",
            "total": "2",
        },
        {
            "especie": "Menta",
            "Norte": "0",
            "Centro": "1",
            "Sur": "0",
            "total": "1",
        },
    ]


def test_el_csv_protege_los_textos_que_parecen_formulas(tmp_path):
    datos, plantas, alertas = juego_completo()
    plantas[0] = planta(
        1, region=1, especie='=HYPERLINK("x")', minimo=10, maximo=30
    )

    g.generar_graficas(datos, plantas, alertas, tmp_path, pie="x")

    contenido = (tmp_path / "03_especies_por_region.csv").read_text(
        encoding="utf-8"
    )
    assert "\n=HYPERLINK" not in contenido
    assert "'=HYPERLINK" in contenido


def test_si_a_una_grafica_le_faltan_datos_no_se_escribe_ninguna(tmp_path):
    datos, plantas, _ = juego_completo()

    with pytest.raises(SinDatosError):
        g.generar_graficas(datos, plantas, [], tmp_path / "sal", pie="x")

    assert not (tmp_path / "sal").exists()


def test_no_queda_ningun_archivo_temporal(tmp_path):
    datos, plantas, alertas = juego_completo()

    g.generar_graficas(datos, plantas, alertas, tmp_path, pie="x")

    assert not list(tmp_path.glob("*.tmp"))


# --- datos de ejemplo ---


def test_los_datos_de_ejemplo_son_repetibles_y_alcanzan_para_todo():
    a = g.datos_de_ejemplo()
    b = g.datos_de_ejemplo()

    assert a[0].equals(b[0]) and a[1] == b[1] and a[2] == b[2]
    assert g.datos_de_ejemplo(1)[1] != a[1]
    lect, plantas, alertas = a
    t = g.tabla_de_plantas(plantas)
    assert len(g.humedad_promedio_por_planta(lect, t)) == g.TOPE_DE_PLANTAS
    assert (
        len(g.plantas_con_mas_alertas_de_riego(g.tabla_de_alertas(alertas), t))
        == g.TOPE_DE_ALERTAS
    )
    assert len(g.especies_por_region(t)) == g.TOPE_DE_ESPECIES
    assert {p.region_id for p in plantas} == {1, 2, 3}
    assert {p.estatus for p in plantas} == {"activa", "fallecida"}


def test_en_los_datos_de_ejemplo_las_lecturas_estan_en_rango():
    lect, _, _ = g.datos_de_ejemplo()

    valores = pd.to_numeric(lect["humedad_suelo_pct"])
    assert valores.between(0, 100).all()


# --- línea de comandos ---


class ControladorPorRegion:
    """Hace de ``psycopg``: cada ``connect`` da una conexión nueva con las
    plantas y alertas de la región a la que se conecta."""

    def __init__(self, plantas, alertas, caidas=()):
        self.plantas = plantas
        self.alertas = alertas
        self.caidas = set(caidas)
        self.conexiones = []

    def connect(self, **argumentos):
        host = argumentos["host"]
        if host in self.caidas:
            raise OperationalError("nodo caído", "08006")
        region = {"norte": 1, "centro": 2, "sur": 3}[host]
        conexion = ConexionFalsa(
            resultados=[
                [],  # SET TRANSACTION READ ONLY
                [
                    (
                        p.planta_id,
                        p.especie_id,
                        p.especie,
                        p.humedad_ideal_min,
                        p.humedad_ideal_max,
                        p.estatus,
                        p.humedad_actual,
                    )
                    for p in self.plantas
                    if p.region_id == region
                ],
                [
                    (a.planta_id, a.tipo, a.estado)
                    for a in self.alertas
                    if a.region_id == region
                ],
            ]
        )
        self.conexiones.append(conexion)
        return conexion


ENTORNO = {
    "API_NODO_NORTE_HOST": "norte",
    "API_NODO_CENTRO_HOST": "centro",
    "API_NODO_SUR_HOST": "sur",
    "PG_PASS_API": "clave-api",
    "PG_PASS_REPORTES": "clave-reportes",
}


def archivo_de_lecturas(carpeta, datos):
    ruta = carpeta / "lecturas.csv"
    columnas = list(COLUMNAS_LECTURAS)
    filas = [
        {c: "" for c in columnas}
        | {
            "planta_id": r.planta_id,
            "tipo": r.tipo,
            "humedad_suelo_pct": r.humedad_suelo_pct or "",
        }
        for r in datos.itertuples()
    ]
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerows(filas)
    return ruta


def corrida_completa(carpeta):
    datos, plantas, alertas = juego_completo()
    return archivo_de_lecturas(carpeta, datos), plantas, alertas


def test_el_ejemplo_escribe_las_graficas_y_lo_dice_al_pie(tmp_path, capsys):
    codigo = g.main(["--ejemplo", "--salida", str(tmp_path / "ej")])

    assert codigo == 0
    salida = capsys.readouterr().out.splitlines()
    assert len(salida) == 6
    assert all(Path(linea).exists() for linea in salida)
    assert len(list((tmp_path / "ej").glob("*.png"))) == 3


def test_el_pie_del_ejemplo_avisa_que_son_datos_inventados():
    assert "inventados" in g.PIE_DE_EJEMPLO
    assert "no son resultados" in g.PIE_DE_EJEMPLO


def test_con_lecturas_consulta_las_tres_regiones_con_la_cuenta_de_reportes(
    tmp_path,
):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    controlador = ControladorPorRegion(plantas, alertas)

    codigo = g.main(
        ["--lecturas", str(lecturas_csv), "--salida", str(tmp_path / "sal")],
        ENTORNO,
        controlador=controlador,
    )

    assert codigo == 0
    assert len(controlador.conexiones) == 3
    assert len(list((tmp_path / "sal").glob("*.png"))) == 3
    for conexion in controlador.conexiones:
        assert "commit" in conexion.nombres
        assert conexion.nombres[-1] == "close"


def test_solo_consulta_las_regiones_pedidas(tmp_path):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    controlador = ControladorPorRegion(plantas, alertas)

    g.main(
        [
            "--lecturas",
            str(lecturas_csv),
            "--salida",
            str(tmp_path / "sal"),
            "--regiones",
            "1",
            "3",
        ],
        ENTORNO,
        controlador=controlador,
    )

    assert len(controlador.conexiones) == 2


def test_si_un_nodo_cae_no_se_escribe_nada_y_el_codigo_es_1(tmp_path, capsys):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    controlador = ControladorPorRegion(plantas, alertas, caidas={"centro"})

    codigo = g.main(
        ["--lecturas", str(lecturas_csv), "--salida", str(tmp_path / "sal")],
        ENTORNO,
        controlador=controlador,
    )

    assert codigo == 1
    assert "No se pudieron generar las gráficas" in capsys.readouterr().err
    assert not (tmp_path / "sal").exists()


def test_con_permitir_regiones_caidas_sigue_y_lo_dice_al_pie(
    tmp_path, monkeypatch
):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    controlador = ControladorPorRegion(plantas, alertas, caidas={"centro"})
    pies = []
    original = g.generar_graficas
    monkeypatch.setattr(
        g,
        "generar_graficas",
        lambda *a, pie, **k: pies.append(pie) or original(*a, pie=pie, **k),
    )

    codigo = g.main(
        [
            "--lecturas",
            str(lecturas_csv),
            "--salida",
            str(tmp_path / "sal"),
            "--permitir-regiones-caidas",
        ],
        ENTORNO,
        controlador=controlador,
    )

    assert codigo == 0
    assert "SIN DATOS de: Centro" in pies[0]


def test_el_pie_de_resultados_dice_la_fuente_y_si_son_solo_algunas_regiones(
    tmp_path, monkeypatch
):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    pies = []
    original = g.generar_graficas
    monkeypatch.setattr(
        g,
        "generar_graficas",
        lambda *a, pie, **k: pies.append(pie) or original(*a, pie=pie, **k),
    )

    g.main(
        [
            "--lecturas",
            str(lecturas_csv),
            "--salida",
            str(tmp_path / "sal"),
            "--regiones",
            "1",
        ],
        ENTORNO,
        controlador=ControladorPorRegion(plantas, alertas),
    )

    assert "Fuente: PostgreSQL" in pies[0]
    assert "lecturas.csv" in pies[0]
    assert pies[0].endswith("solo Norte")


def test_sin_contrasena_de_reportes_falla_sin_decir_ninguna_clave(
    tmp_path, capsys
):
    lecturas_csv, plantas, alertas = corrida_completa(tmp_path)
    entorno = {k: v for k, v in ENTORNO.items() if k != "PG_PASS_REPORTES"}

    codigo = g.main(
        ["--lecturas", str(lecturas_csv), "--salida", str(tmp_path / "s")],
        entorno,
        controlador=ControladorPorRegion(plantas, alertas),
    )

    error = capsys.readouterr().err
    assert codigo == 1
    assert "PG_PASS_REPORTES" in error
    assert "clave-api" not in error


def test_un_archivo_de_lecturas_que_no_existe_falla_con_codigo_1(
    tmp_path, capsys
):
    codigo = g.main(
        [
            "--lecturas",
            str(tmp_path / "no_existe.csv"),
            "--salida",
            str(tmp_path),
        ],
        ENTORNO,
        controlador=ControladorPorRegion([], []),
    )

    assert codigo == 1
    assert "No se pudieron generar" in capsys.readouterr().err


def test_sin_datos_suficientes_falla_con_un_mensaje_claro(tmp_path, capsys):
    ruta = archivo_de_lecturas(tmp_path, lecturas())

    codigo = g.main(
        ["--lecturas", str(ruta), "--salida", str(tmp_path / "s")],
        ENTORNO,
        controlador=ControladorPorRegion(juego_completo()[1], []),
    )

    assert codigo == 1
    assert "lecturas de humedad" in capsys.readouterr().err


def test_hay_que_elegir_entre_lecturas_y_ejemplo(capsys):
    with pytest.raises(SystemExit) as salida:
        g.main(["--salida", "x"])
    assert salida.value.code == 2
    with pytest.raises(SystemExit):
        g.main(["--ejemplo", "--lecturas", "a.csv", "--salida", "x"])


def test_una_region_fuera_de_1_a_3_se_rechaza():
    with pytest.raises(SystemExit):
        g.main(["--ejemplo", "--salida", "x", "--regiones", "4"])
