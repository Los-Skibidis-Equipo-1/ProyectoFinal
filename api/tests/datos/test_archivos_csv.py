"""Pruebas de la lectura y escritura de CSV (B7)."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest

from plantas.datos.archivos import (
    PREFIJOS_DE_FORMULA,
    escribir_csv,
    leer_csv,
)
from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    FechaInvalida,
    FormatoInvalido,
)

EJEMPLOS = Path(__file__).resolve().parents[2] / "ejemplos"
COLUMNAS = ["nombre", "luz", "riego"]


@pytest.fixture
def archivos_abiertos(monkeypatch):
    abiertos = []
    original = Path.open

    def espia(self, *args, **kwargs):
        archivo = original(self, *args, **kwargs)
        abiertos.append(archivo)
        return archivo

    monkeypatch.setattr(Path, "open", espia)
    return abiertos


def _crudo(ruta):
    """Texto del archivo sin que el lector toque nada."""
    return ruta.read_bytes().decode("utf-8")


def _csv(tmp_path, contenido, nombre="datos.csv", codificacion="utf-8"):
    ruta = tmp_path / nombre
    ruta.write_bytes(contenido.encode(codificacion))
    return ruta


# --- ida y vuelta -----------------------------------------------------------


def test_lo_que_se_escribe_se_lee_igual(tmp_path):
    filas = [
        {"nombre": "Helecho", "luz": "indirecta", "riego": "3"},
        {"nombre": "Cactus", "luz": "directa", "riego": "14"},
    ]
    ruta = tmp_path / "plantas.csv"

    escribir_csv(ruta, filas, COLUMNAS)

    assert leer_csv(ruta) == filas


def test_el_encabezado_es_la_primera_linea(tmp_path):
    ruta = tmp_path / "plantas.csv"

    escribir_csv(ruta, [{"nombre": "Helecho"}], COLUMNAS)

    assert _crudo(ruta).splitlines()[0] == "nombre,luz,riego"


def test_comas_comillas_acentos_y_saltos_de_linea_sobreviven(tmp_path):
    filas = [
        {
            "nombre": 'Ficus "benjamina", grande',
            "luz": "indirecta\ny suave",
            "riego": "cada 3 días, ñandú",
        }
    ]
    ruta = tmp_path / "raros.csv"

    escribir_csv(ruta, filas, COLUMNAS)

    assert leer_csv(ruta) == filas


def test_none_se_guarda_como_celda_vacia(tmp_path):
    ruta = tmp_path / "plantas.csv"

    escribir_csv(ruta, [{"nombre": "Helecho", "luz": None}], COLUMNAS)

    assert leer_csv(ruta) == [{"nombre": "Helecho", "luz": "", "riego": ""}]


def test_una_columna_que_falta_en_la_fila_queda_vacia(tmp_path):
    ruta = tmp_path / "plantas.csv"

    escribir_csv(ruta, [{"nombre": "Helecho"}], COLUMNAS)

    assert leer_csv(ruta) == [{"nombre": "Helecho", "luz": "", "riego": ""}]


def test_fechas_y_uuid_se_guardan_como_en_json(tmp_path):
    ruta = tmp_path / "tipos.csv"
    identificador = UUID("11111111-1111-1111-1111-111111111111")
    momento = datetime(2026, 11, 27, 12, tzinfo=UTC)

    escribir_csv(ruta, [{"a": identificador, "b": momento, "c": 5}], "abc")

    assert leer_csv(ruta) == [
        {"a": str(identificador), "b": "2026-11-27T12:00:00Z", "c": "5"}
    ]


def test_una_fecha_sin_zona_horaria_no_se_guarda(tmp_path):
    ruta = tmp_path / "fecha.csv"

    with pytest.raises(FechaInvalida):
        escribir_csv(ruta, [{"a": datetime(2026, 11, 27)}], ["a"])

    assert not ruta.exists()


def test_se_lee_el_ejemplo_del_repositorio():
    filas = leer_csv(EJEMPLOS / "lecturas.csv")

    assert len(filas) == 6
    assert filas[0]["tipo"] == "humedad"
    assert filas[0]["humedad_suelo_pct"] == "45.5"
    assert filas[0]["temperatura_c"] == ""


# --- inyección de fórmulas ---------------------------------------------------


@pytest.mark.parametrize("prefijo", PREFIJOS_DE_FORMULA)
def test_el_texto_que_parece_formula_se_neutraliza(tmp_path, prefijo):
    ruta = tmp_path / "formula.csv"
    texto = prefijo + "cmd|' /C calc'!A0"

    escribir_csv(ruta, [{"a": texto}], ["a"])

    guardado = leer_csv(ruta)[0]["a"]
    assert guardado == "'" + texto
    assert not guardado.startswith(PREFIJOS_DE_FORMULA)


@pytest.mark.parametrize("texto", ["Helecho", "a=b", "1+1", "x-y", " =no"])
def test_el_texto_normal_no_se_toca(tmp_path, texto):
    ruta = tmp_path / "normal.csv"

    escribir_csv(ruta, [{"a": texto}], ["a"])

    assert leer_csv(ruta)[0]["a"] == texto


@pytest.mark.parametrize("numero", [-5.0, -1, 0, 3.5])
def test_los_numeros_no_se_confunden_con_formulas(tmp_path, numero):
    ruta = tmp_path / "numeros.csv"

    escribir_csv(ruta, [{"a": numero}], ["a"])

    assert leer_csv(ruta)[0]["a"] == str(numero)


def test_la_proteccion_se_puede_apagar(tmp_path):
    ruta = tmp_path / "formula.csv"

    escribir_csv(ruta, [{"a": "=1+1"}], ["a"], proteger_formulas=False)

    assert leer_csv(ruta)[0]["a"] == "=1+1"


# --- formato del archivo al leer ---------------------------------------------


def test_acepta_el_bom_de_excel(tmp_path):
    ruta = _csv(
        tmp_path, "nombre,luz\nHelecho,indirecta\n", "bom.csv", "utf-8-sig"
    )

    assert leer_csv(ruta, columnas_requeridas=["nombre"]) == [
        {"nombre": "Helecho", "luz": "indirecta"}
    ]


@pytest.mark.parametrize("fin", ["\n", "\r\n"])
def test_acepta_fin_de_linea_de_linux_y_de_windows(tmp_path, fin):
    ruta = _csv(tmp_path, f"a,b{fin}1,2{fin}3,4{fin}")

    assert leer_csv(ruta) == [{"a": "1", "b": "2"}, {"a": "3", "b": "4"}]


def test_ignora_lineas_en_blanco(tmp_path):
    ruta = _csv(tmp_path, "a,b\n\n1,2\n\n\n3,4\n\n")

    assert leer_csv(ruta) == [{"a": "1", "b": "2"}, {"a": "3", "b": "4"}]


def test_quita_los_espacios_del_encabezado(tmp_path):
    ruta = _csv(tmp_path, " a , b \n1,2\n")

    assert leer_csv(ruta) == [{"a": "1", "b": "2"}]


def test_solo_encabezado_devuelve_lista_vacia(tmp_path):
    ruta = _csv(tmp_path, "a,b\n")

    assert leer_csv(ruta) == []


def test_archivo_vacio_es_un_error(tmp_path):
    ruta = _csv(tmp_path, "")

    with pytest.raises(FormatoInvalido) as error:
        leer_csv(ruta)

    assert "encabezado" in str(error.value)


def test_columnas_repetidas_en_el_encabezado(tmp_path):
    ruta = _csv(tmp_path, "a,b,a\n1,2,3\n")

    with pytest.raises(FormatoInvalido) as error:
        leer_csv(ruta)

    assert "repite" in str(error.value)


def test_faltan_columnas_requeridas(tmp_path):
    ruta = _csv(tmp_path, "a,b\n1,2\n")

    with pytest.raises(FormatoInvalido) as error:
        leer_csv(ruta, columnas_requeridas=["a", "c", "d"])

    assert "c, d" in str(error.value)


def test_sobran_columnas_y_no_pasa_nada(tmp_path):
    ruta = _csv(tmp_path, "a,b,extra\n1,2,3\n")

    assert leer_csv(ruta, columnas_requeridas=["a"]) == [
        {"a": "1", "b": "2", "extra": "3"}
    ]


@pytest.mark.parametrize(
    ("contenido", "fila"),
    [
        ("a,b\n1,2\n3\n", 2),  # le falta una celda
        ("a,b\n1,2,3\n", 1),  # le sobra una celda
        ("a,b\n1,2\n\n3,4\n5,6,7\n", 3),  # el número ignora las en blanco
    ],
)
def test_una_fila_con_otro_numero_de_celdas(tmp_path, contenido, fila):
    ruta = _csv(tmp_path, contenido)

    with pytest.raises(FormatoInvalido) as error:
        leer_csv(ruta)

    assert f"la fila {fila}" in str(error.value)
    assert "datos.csv" in str(error.value)
    assert str(tmp_path) not in str(error.value)  # sin la ruta del servidor


def test_comillas_sin_cerrar(tmp_path):
    ruta = _csv(tmp_path, 'a,b\n"1,2\n')

    with pytest.raises(FormatoInvalido):
        leer_csv(ruta)


def test_una_celda_gigante_se_rechaza(tmp_path):
    ruta = _csv(tmp_path, "a\n" + "x" * 200_000 + "\n")

    with pytest.raises(FormatoInvalido):
        leer_csv(ruta)


def test_rechaza_un_archivo_que_no_es_utf8(tmp_path):
    ruta = _csv(tmp_path, "nombre\nñandú\n", codificacion="latin-1")

    with pytest.raises(FormatoInvalido) as error:
        leer_csv(ruta)

    assert "UTF-8" in str(error.value)


def test_leer_un_archivo_que_no_existe(tmp_path):
    ruta = tmp_path / "carpeta_secreta" / "falta.csv"

    with pytest.raises(ArchivoNoDisponible) as error:
        leer_csv(ruta)

    assert "falta.csv" in str(error.value)
    assert "carpeta_secreta" not in str(error.value)


def test_leer_una_carpeta_en_vez_de_un_archivo(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        leer_csv(tmp_path)


def test_tamano_maximo_justo_y_un_byte_arriba(tmp_path):
    ruta = _csv(tmp_path, "a\n1\n")  # 4 bytes

    assert leer_csv(ruta, tamano_maximo=4) == [{"a": "1"}]
    with pytest.raises(ArchivoDemasiadoGrande):
        leer_csv(ruta, tamano_maximo=3)


# --- errores al escribir -----------------------------------------------------


def test_una_fila_con_una_columna_que_no_existe(tmp_path):
    ruta = tmp_path / "plantas.csv"

    with pytest.raises(FormatoInvalido) as error:
        escribir_csv(ruta, [{"nombre": "x"}, {"color": "verde"}], COLUMNAS)

    assert "fila 2" in str(error.value)
    assert "color" in str(error.value)


def test_si_falla_a_la_mitad_el_archivo_anterior_queda_intacto(tmp_path):
    ruta = tmp_path / "plantas.csv"
    escribir_csv(ruta, [{"nombre": "Helecho"}], COLUMNAS)
    antes = ruta.read_bytes()

    with pytest.raises(FormatoInvalido):
        escribir_csv(ruta, [{"nombre": "Nuevo"}, {"color": "verde"}], COLUMNAS)

    assert ruta.read_bytes() == antes
    assert [p.name for p in tmp_path.iterdir()] == ["plantas.csv"]


def test_columnas_repetidas_al_escribir(tmp_path):
    with pytest.raises(FormatoInvalido):
        escribir_csv(tmp_path / "x.csv", [], ["a", "b", "a"])


def test_escribir_en_una_carpeta_que_no_existe(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        escribir_csv(tmp_path / "no_existe" / "x.csv", [], ["a"])


def test_sin_filas_queda_solo_el_encabezado(tmp_path):
    ruta = tmp_path / "vacio.csv"

    escribir_csv(ruta, [], COLUMNAS)

    assert leer_csv(ruta) == []
    assert _crudo(ruta).strip() == "nombre,luz,riego"


def test_acepta_cualquier_iterable_de_filas(tmp_path):
    ruta = tmp_path / "generador.csv"

    escribir_csv(ruta, ({"a": n} for n in range(3)), ["a"])

    assert leer_csv(ruta) == [{"a": "0"}, {"a": "1"}, {"a": "2"}]


# --- el administrador de contexto cierra el archivo --------------------------


def test_el_archivo_se_cierra_despues_de_leer(tmp_path, archivos_abiertos):
    ruta = _csv(tmp_path, "a\n1\n")
    archivos_abiertos.clear()  # sin contar el que creó el archivo de prueba

    leer_csv(ruta)

    assert len(archivos_abiertos) == 1
    assert archivos_abiertos[0].closed


def test_el_archivo_se_cierra_aunque_la_lectura_falle(
    tmp_path, archivos_abiertos
):
    ruta = _csv(tmp_path, 'a,b\n"1,2\n')
    archivos_abiertos.clear()

    with pytest.raises(FormatoInvalido):
        leer_csv(ruta)

    assert len(archivos_abiertos) == 1
    assert archivos_abiertos[0].closed


def test_el_csv_leido_se_puede_borrar_enseguida(tmp_path):
    """En Windows un archivo que quedó abierto no se puede borrar."""
    ruta = _csv(tmp_path, "a\n1\n")
    leer_csv(ruta)

    ruta.unlink()

    assert not ruta.exists()
