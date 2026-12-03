"""Pruebas de guardar y cargar lecturas de sensores en JSON y CSV (B7)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from plantas.datos.archivos import escribir_csv, escribir_json
from plantas.datos.lecturas_archivo import (
    COLUMNAS_LECTURAS,
    COLUMNAS_OBLIGATORIAS,
    ResultadoCarga,
    cargar_lecturas_csv,
    cargar_lecturas_json,
    guardar_lecturas_csv,
    guardar_lecturas_json,
)
from plantas.dominio.excepciones import (
    ArchivoNoDisponible,
    FormatoInvalido,
)
from plantas.dominio.lecturas import LecturaAmbiente, LecturaHumedad
from tests.fabricas import (
    AHORA,
    MINUTO,
    PLANTA_ID,
    SENSOR_ID,
    hacer_lectura_ambiente,
    hacer_lectura_humedad,
)

EJEMPLOS = Path(__file__).resolve().parents[2] / "ejemplos"

FORMATOS = [
    pytest.param(guardar_lecturas_json, cargar_lecturas_json, id="json"),
    pytest.param(guardar_lecturas_csv, cargar_lecturas_csv, id="csv"),
]


def _documento(**cambios):
    """Documento de una lectura de humedad válida, listo para el archivo."""
    documento = {
        "sensor_id": str(SENSOR_ID),
        "planta_id": str(PLANTA_ID),
        "region_id": 2,
        "tipo": "humedad",
        "timestamp": "2026-11-27T10:00:00Z",
        "humedad_suelo_pct": 45.5,
    }
    documento.update(cambios)
    return documento


def _motivos(resultado):
    return {posicion: motivo for posicion, motivo in resultado.errores}


# --- ida y vuelta -----------------------------------------------------------


@pytest.mark.parametrize(("guardar", "cargar"), FORMATOS)
def test_las_lecturas_guardadas_se_cargan_iguales(tmp_path, guardar, cargar):
    lecturas = [
        hacer_lectura_humedad(timestamp=AHORA - 3 * MINUTO),
        hacer_lectura_ambiente(timestamp=AHORA - 2 * MINUTO),
        hacer_lectura_humedad(humedad_suelo_pct=0, timestamp=AHORA - MINUTO),
        hacer_lectura_ambiente(
            temperatura_c=-20, humedad_relativa_pct=100, timestamp=AHORA
        ),
    ]
    ruta = tmp_path / "lecturas"

    guardar(ruta, lecturas)
    resultado = cargar(ruta)

    assert resultado.errores == []
    assert resultado.procesadas == 4
    assert resultado.lecturas == lecturas


@pytest.mark.parametrize(("guardar", "cargar"), FORMATOS)
def test_cada_lectura_vuelve_con_su_tipo(tmp_path, guardar, cargar):
    ruta = tmp_path / "lecturas"

    guardar(ruta, [hacer_lectura_humedad(), hacer_lectura_ambiente()])
    tipos = [type(lectura) for lectura in cargar(ruta).lecturas]

    assert tipos == [LecturaHumedad, LecturaAmbiente]


@pytest.mark.parametrize(("guardar", "cargar"), FORMATOS)
def test_un_archivo_sin_lecturas(tmp_path, guardar, cargar):
    ruta = tmp_path / "lecturas"

    guardar(ruta, [])
    resultado = cargar(ruta)

    assert resultado.lecturas == []
    assert resultado.errores == []
    assert resultado.procesadas == 0


@pytest.mark.parametrize(("guardar", "cargar"), FORMATOS)
def test_guardar_acepta_cualquier_iterable(tmp_path, guardar, cargar):
    ruta = tmp_path / "lecturas"

    guardar(ruta, (hacer_lectura_humedad() for _ in range(3)))

    assert len(cargar(ruta).lecturas) == 3


@pytest.mark.parametrize(("guardar", "cargar"), FORMATOS)
def test_guardar_en_una_carpeta_que_no_existe(tmp_path, guardar, cargar):
    with pytest.raises(ArchivoNoDisponible):
        guardar(tmp_path / "no_existe" / "lecturas", [])


def test_el_csv_guardado_tiene_las_columnas_en_orden(tmp_path):
    ruta = tmp_path / "lecturas.csv"

    guardar_lecturas_csv(ruta, [hacer_lectura_humedad()])

    encabezado = ruta.read_text(encoding="utf-8").splitlines()[0]
    assert encabezado == ",".join(COLUMNAS_LECTURAS)


def test_las_obligatorias_son_las_cinco_primeras_columnas():
    assert COLUMNAS_OBLIGATORIAS == COLUMNAS_LECTURAS[:5]
    assert "humedad_suelo_pct" not in COLUMNAS_OBLIGATORIAS


# --- los archivos de ejemplo -------------------------------------------------


def test_el_ejemplo_json_se_carga_sin_errores():
    resultado = cargar_lecturas_json(EJEMPLOS / "lecturas.json")

    assert resultado.errores == []
    assert resultado.procesadas == 6
    assert [type(x) for x in resultado.lecturas].count(LecturaHumedad) == 3
    assert [type(x) for x in resultado.lecturas].count(LecturaAmbiente) == 3


def test_el_ejemplo_csv_se_carga_sin_errores():
    resultado = cargar_lecturas_csv(EJEMPLOS / "lecturas.csv")

    assert resultado.errores == []
    assert resultado.procesadas == 6


def test_los_dos_ejemplos_dicen_lo_mismo():
    en_json = cargar_lecturas_json(EJEMPLOS / "lecturas.json").lecturas
    en_csv = cargar_lecturas_csv(EJEMPLOS / "lecturas.csv").lecturas

    assert en_json == en_csv


def test_el_ejemplo_con_errores_separa_lo_bueno_de_lo_malo():
    resultado = cargar_lecturas_csv(EJEMPLOS / "lecturas_con_errores.csv")

    assert resultado.procesadas == 9
    assert len(resultado.lecturas) == 2
    assert [posicion for posicion, _ in resultado.errores] == [
        2,
        3,
        4,
        5,
        6,
        8,
        9,
    ]
    # buenas + malas = procesadas: no se pierde ninguna fila
    assert len(resultado.lecturas) + len(resultado.errores) == 9


def test_el_ejemplo_con_errores_explica_cada_motivo():
    motivos = _motivos(
        cargar_lecturas_csv(EJEMPLOS / "lecturas_con_errores.csv")
    )

    assert "entre 0 y 100" in motivos[2]  # humedad de 150
    assert "tipo de lectura" in motivos[3]  # tipo «viento»
    assert "UUID" in motivos[4]  # sensor_id mal escrito
    assert "zona horaria" in motivos[5]  # fecha sin zona
    assert "debe ser un número" in motivos[6]  # «mucha»
    assert "futuro" in motivos[8]  # año 2999
    assert "región" in motivos[9]  # región 7


def test_el_decimal_con_coma_del_ejemplo_se_acepta():
    resultado = cargar_lecturas_csv(EJEMPLOS / "lecturas_con_errores.csv")

    ambiente = resultado.lecturas[1]
    assert isinstance(ambiente, LecturaAmbiente)
    assert ambiente.temperatura_c == 22.5
    assert ambiente.humedad_relativa_pct == 55.5


# --- una fila mala no tira el lote ------------------------------------------


def test_json_una_lectura_mala_en_medio_no_tira_las_demas(tmp_path):
    ruta = tmp_path / "lecturas.json"
    escribir_json(
        ruta,
        [
            _documento(),
            _documento(humedad_suelo_pct=101),
            _documento(humedad_suelo_pct=10),
        ],
    )

    resultado = cargar_lecturas_json(ruta)

    assert [x.humedad_suelo_pct for x in resultado.lecturas] == [45.5, 10]
    assert [posicion for posicion, _ in resultado.errores] == [2]
    assert resultado.procesadas == 3


def test_json_cada_elemento_debe_ser_un_objeto(tmp_path):
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [_documento(), 5, "texto", None, [1], _documento()])

    resultado = cargar_lecturas_json(ruta)

    assert len(resultado.lecturas) == 2
    assert [posicion for posicion, _ in resultado.errores] == [2, 3, 4, 5]
    assert "objeto" in resultado.errores[0][1]


@pytest.mark.parametrize("contenido", [{"lecturas": []}, "texto", 5, None])
def test_json_que_no_es_una_lista_se_rechaza_completo(tmp_path, contenido):
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, contenido)

    with pytest.raises(FormatoInvalido) as error:
        cargar_lecturas_json(ruta)

    assert "lista" in str(error.value)


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-11-27T10:00:00Z",
        "2026-11-27T10:00:00+00:00",
        "2026-11-27T04:00:00-06:00",
        "2026-11-27 10:00:00Z",
        "  2026-11-27T10:00:00Z  ",
    ],
)
def test_json_formas_de_escribir_una_fecha_con_zona(tmp_path, timestamp):
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [_documento(timestamp=timestamp)])

    resultado = cargar_lecturas_json(ruta)

    assert resultado.errores == []
    # todas las formas son el mismo instante: las 10:00 en UTC
    instante = resultado.lecturas[0].timestamp.astimezone(UTC)
    assert instante == datetime(2026, 11, 27, 10, tzinfo=UTC)


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-11-27T10:00:00",  # sin zona
        "2026-11-27",  # solo el día
        "27/11/2026",
        "ayer",
        "",
        "2026-13-45T10:00:00Z",
        20261127,
        True,
        None,
        [],
        {},
    ],
)
def test_json_fechas_que_se_rechazan(tmp_path, timestamp):
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [_documento(timestamp=timestamp)])

    resultado = cargar_lecturas_json(ruta)

    assert resultado.lecturas == []
    assert len(resultado.errores) == 1


@pytest.mark.parametrize(
    "campo",
    [
        "sensor_id",
        "planta_id",
        "region_id",
        "tipo",
        "timestamp",
        "humedad_suelo_pct",
    ],
)
@pytest.mark.parametrize(
    "valor", [None, True, False, [], {}, "", "   ", "x", -1, 1e308, [1, 2]]
)
def test_json_valores_raros_solo_dejan_errores_nunca_excepciones(
    tmp_path, campo, valor
):
    """Ningún valor extraño debe hacer reventar la carga: se anota y sigue."""
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [_documento(**{campo: valor}), _documento()])

    resultado = cargar_lecturas_json(ruta)

    assert resultado.procesadas == 2
    # la segunda lectura, que está bien, siempre se carga
    assert resultado.lecturas[-1].humedad_suelo_pct == 45.5
    assert len(resultado.lecturas) + len(resultado.errores) == 2


def test_json_falta_un_campo_obligatorio(tmp_path):
    documento = _documento()
    del documento["planta_id"]
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [documento])

    resultado = cargar_lecturas_json(ruta)

    assert "planta_id" in resultado.errores[0][1]


def test_json_una_lectura_de_ambiente_sin_su_medida(tmp_path):
    documento = _documento(tipo="ambiente", temperatura_c=20)
    del documento["humedad_suelo_pct"]
    ruta = tmp_path / "lecturas.json"
    escribir_json(ruta, [documento])

    resultado = cargar_lecturas_json(ruta)

    assert "humedad_relativa_pct" in resultado.errores[0][1]


# --- CSV ---------------------------------------------------------------------


ENCABEZADO = ",".join(COLUMNAS_LECTURAS)


def _csv_con(tmp_path, *filas, encabezado=ENCABEZADO):
    ruta = tmp_path / "lecturas.csv"
    ruta.write_text("\n".join([encabezado, *filas]) + "\n", encoding="utf-8")
    return ruta


def _fila(**cambios):
    valores = {
        "sensor_id": str(SENSOR_ID),
        "planta_id": str(PLANTA_ID),
        "region_id": "2",
        "tipo": "humedad",
        "timestamp": "2026-11-27T10:00:00Z",
        "humedad_suelo_pct": "45.5",
        "temperatura_c": "",
        "humedad_relativa_pct": "",
    }
    valores.update(cambios)
    return ",".join(valores[c] for c in COLUMNAS_LECTURAS)


def test_csv_le_faltan_columnas_obligatorias(tmp_path):
    ruta = _csv_con(
        tmp_path,
        "a,b,c",
        encabezado="sensor_id,planta_id,tipo",
    )

    with pytest.raises(FormatoInvalido) as error:
        cargar_lecturas_csv(ruta)

    assert "region_id" in str(error.value)
    assert "timestamp" in str(error.value)


def test_csv_pueden_faltar_las_columnas_de_medidas_que_no_se_usan(tmp_path):
    ruta = _csv_con(
        tmp_path,
        f"{SENSOR_ID},{PLANTA_ID},2,humedad,2026-11-27T10:00:00Z,45.5",
        encabezado="sensor_id,planta_id,region_id,tipo,timestamp,humedad_suelo_pct",
    )

    resultado = cargar_lecturas_csv(ruta)

    assert resultado.errores == []
    assert resultado.lecturas[0].humedad_suelo_pct == 45.5


def test_csv_se_quitan_los_espacios_de_las_celdas(tmp_path):
    ruta = _csv_con(
        tmp_path,
        _fila(tipo="  humedad ", humedad_suelo_pct=" 45.5 ", region_id=" 2"),
    )

    resultado = cargar_lecturas_csv(ruta)

    assert resultado.errores == []
    assert resultado.lecturas[0].region_id == 2


def test_csv_una_celda_obligatoria_vacia_es_un_error_de_esa_fila(tmp_path):
    ruta = _csv_con(
        tmp_path,
        _fila(),
        _fila(region_id=""),
        _fila(humedad_suelo_pct=""),
    )

    resultado = cargar_lecturas_csv(ruta)

    assert len(resultado.lecturas) == 1
    motivos = _motivos(resultado)
    assert "region_id" in motivos[2]
    assert "humedad_suelo_pct" in motivos[3]


def test_csv_las_medidas_que_sobran_se_ignoran(tmp_path):
    ruta = _csv_con(
        tmp_path,
        _fila(temperatura_c="30", humedad_relativa_pct="50"),
    )

    resultado = cargar_lecturas_csv(ruta)

    assert resultado.errores == []
    assert isinstance(resultado.lecturas[0], LecturaHumedad)


@pytest.mark.parametrize(
    ("valor", "bien"),
    [
        ("0", True),
        ("100", True),
        ("100.0", True),
        ("45,5", True),
        ("-0.1", False),
        ("100.1", False),
        ("nan", False),
        ("inf", False),
        ("1e3", False),
        ("45.5.5", False),
        ("=1+1", False),
    ],
)
def test_csv_limites_de_la_humedad(tmp_path, valor, bien):
    ruta = _csv_con(tmp_path, _fila(humedad_suelo_pct=f'"{valor}"'))

    resultado = cargar_lecturas_csv(ruta)

    assert (len(resultado.lecturas) == 1) is bien


def test_csv_con_el_encabezado_en_otro_orden(tmp_path):
    ruta = _csv_con(
        tmp_path,
        f"2026-11-27T10:00:00Z,humedad,45.5,{PLANTA_ID},2,{SENSOR_ID}",
        encabezado="timestamp,tipo,humedad_suelo_pct,planta_id,region_id,sensor_id",
    )

    resultado = cargar_lecturas_csv(ruta)

    assert resultado.errores == []
    assert resultado.lecturas[0].sensor_id == SENSOR_ID


def test_csv_se_puede_cargar_lo_que_se_guarda_con_escribir_csv(tmp_path):
    ruta = tmp_path / "lecturas.csv"
    escribir_csv(
        ruta,
        [_documento()],
        COLUMNAS_LECTURAS,
    )

    resultado = cargar_lecturas_csv(ruta)

    assert resultado.errores == []
    assert len(resultado.lecturas) == 1


def test_resultado_carga_empieza_vacio():
    resultado = ResultadoCarga()

    assert resultado.lecturas == []
    assert resultado.errores == []
    assert resultado.procesadas == 0


def test_dos_resultados_no_comparten_sus_listas():
    uno = ResultadoCarga()
    otro = ResultadoCarga()

    uno.errores.append((1, "x"))

    assert otro.errores == []


def test_cargar_un_archivo_que_no_existe(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        cargar_lecturas_json(tmp_path / "falta.json")
    with pytest.raises(ArchivoNoDisponible):
        cargar_lecturas_csv(tmp_path / "falta.csv")
