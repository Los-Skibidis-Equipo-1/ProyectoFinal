"""Pruebas de los datos de las gráficas (plantas.datos.reportes).

Con conexión de mentira: se comprueba qué se consulta, con qué cuenta y que
siempre se filtre por región. El SQL real se prueba en
``test_integracion_reportes.py``.
"""

from uuid import UUID

import pytest

from plantas.datos import reportes
from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    NodoNoDisponible,
)
from tests.datos.falsos import (
    ConexionFalsa,
    ControladorFalso,
    OperationalError,
)

ENTORNO = {
    "API_NODO_NORTE_HOST": "norte.local",
    "API_NODO_CENTRO_HOST": "centro.local",
    "PG_PASS_API": "clave-de-la-api",
    "PG_PASS_REPORTES": "clave-de-reportes",
}
P1 = UUID(int=1)
P2 = UUID(int=2)


def fila_de_planta(planta_id=P1, estatus="activa", actual=None):
    return (planta_id, 7, "Pothos", "40.0", 60, estatus, actual)


def test_se_conecta_con_la_cuenta_de_reportes_y_no_con_la_de_la_api():
    controlador = ControladorFalso()

    reportes.leer_region(1, ENTORNO, controlador=controlador)

    (llamada,) = controlador.llamadas
    assert llamada["user"] == "plantas_reportes"
    assert llamada["password"] == "clave-de-reportes"
    assert "clave-de-la-api" not in llamada.values()


def test_sin_contrasena_de_reportes_se_dice_cual_variable_falta():
    entorno = {k: v for k, v in ENTORNO.items() if k != "PG_PASS_REPORTES"}
    controlador = ControladorFalso()

    with pytest.raises(ConfiguracionInvalida) as error:
        reportes.leer_region(1, entorno, controlador=controlador)

    assert "PG_PASS_REPORTES" in str(error.value)
    assert controlador.llamadas == []


def test_una_contrasena_de_solo_espacios_cuenta_como_vacia():
    with pytest.raises(ConfiguracionInvalida):
        reportes.entorno_de_reportes({**ENTORNO, "PG_PASS_REPORTES": "  "})


def test_el_entorno_original_no_se_modifica():
    original = dict(ENTORNO)

    reportes.entorno_de_reportes(original)

    assert original == ENTORNO


def test_lee_en_una_transaccion_de_solo_lectura_y_cierra():
    conexion = ConexionFalsa(resultados=[[], [], []])

    reportes.leer_region(1, ENTORNO, controlador=ControladorFalso(conexion))

    assert conexion.sqls[0] == "SET TRANSACTION READ ONLY"
    assert conexion.nombres[-2:] == ["cursor.close", "close"]
    assert "commit" in conexion.nombres


def test_consulta_plantas_y_alertas_de_la_region_pedida():
    conexion = ConexionFalsa(resultados=[[], [], []])

    reportes.leer_region(
        2,
        ENTORNO | {"API_NODO_CENTRO_HOST": "c"},
        controlador=ControladorFalso(conexion),
    )

    consultas = [e for e in conexion.eventos if e[0] == "execute"][1:]
    assert [e[1] for e in consultas] == [
        reportes.SQL_PLANTAS_PARA_REPORTE,
        reportes.SQL_ALERTAS_DE_RIEGO_PARA_REPORTE,
    ]
    assert [e[2] for e in consultas] == [(2,), (2,)]


def test_las_filas_se_vuelven_objetos_con_numeros_de_verdad():
    conexion = ConexionFalsa(
        resultados=[
            [],  # SET TRANSACTION READ ONLY
            [fila_de_planta(P1), fila_de_planta(P2, "fallecida", "33.5")],
            [(P1, "humedad_baja", "pendiente")],
        ]
    )

    plantas, alertas = reportes.leer_region(
        1, ENTORNO, controlador=ControladorFalso(conexion)
    )

    assert plantas[0] == reportes.PlantaDeReporte(
        region_id=1,
        planta_id=P1,
        especie_id=7,
        especie="Pothos",
        humedad_ideal_min=40.0,
        humedad_ideal_max=60.0,
        estatus="activa",
        humedad_actual=None,
    )
    assert plantas[1].humedad_actual == 33.5
    assert plantas[1].estatus == "fallecida"
    assert alertas == [
        reportes.AlertaDeReporte(1, P1, "humedad_baja", "pendiente")
    ]


def test_una_region_invalida_se_rechaza_sin_conectarse():
    controlador = ControladorFalso()

    with pytest.raises(Exception, match="región"):
        reportes.leer_region(4, ENTORNO, controlador=controlador)

    assert controlador.llamadas == []


def test_un_nodo_caido_es_nodo_no_disponible():
    controlador = ControladorFalso(falla=OperationalError("x", "08006"))

    with pytest.raises(NodoNoDisponible):
        reportes.leer_region(1, ENTORNO, controlador=controlador)


def test_el_sql_solo_pide_alertas_de_riego_y_nunca_el_apodo():
    assert "humedad_baja" in reportes.SQL_ALERTAS_DE_RIEGO_PARA_REPORTE
    assert "riego_pendiente" in reportes.SQL_ALERTAS_DE_RIEGO_PARA_REPORTE
    assert "apodo" not in reportes.SQL_PLANTAS_PARA_REPORTE.lower()
    assert "vw_planta_reporte" in reportes.SQL_PLANTAS_PARA_REPORTE
    assert set(reportes.TIPOS_DE_ALERTA_DE_RIEGO) == {
        "humedad_baja",
        "riego_pendiente",
    }


def test_las_dos_consultas_filtran_por_la_region_con_un_parametro():
    assert "region_id = %s" in reportes.SQL_PLANTAS_PARA_REPORTE
    assert "region_id = %s" in reportes.SQL_ALERTAS_DE_RIEGO_PARA_REPORTE
    assert "<>" not in reportes.SQL_PLANTAS_PARA_REPORTE
