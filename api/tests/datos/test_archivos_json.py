"""Pruebas de la lectura y escritura de JSON (B7)."""

import json
import os
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest

from plantas.datos.archivos import (
    TAMANO_MAXIMO_BYTES,
    escribir_json,
    leer_json,
)
from plantas.dominio.excepciones import (
    ArchivoDemasiadoGrande,
    ArchivoNoDisponible,
    ErrorDeInfraestructura,
    ErrorDeValidacion,
    FechaInvalida,
    FormatoInvalido,
    TipoDeDatoInvalido,
)

EJEMPLOS = Path(__file__).resolve().parents[2] / "ejemplos"


@pytest.fixture
def archivos_abiertos(monkeypatch):
    """Anota cada archivo que abre ``Path.open`` para ver si se cerró."""
    abiertos = []
    original = Path.open

    def espia(self, *args, **kwargs):
        archivo = original(self, *args, **kwargs)
        abiertos.append(archivo)
        return archivo

    monkeypatch.setattr(Path, "open", espia)
    return abiertos


def _escribir_bytes(ruta, contenido):
    ruta.write_bytes(contenido)
    return ruta


# --- ida y vuelta -----------------------------------------------------------


def test_lo_que_se_escribe_se_lee_igual(tmp_path):
    datos = {
        "nombre": "Ficus benjamina",
        "acentos": "riego cada 3 días, ñandú",
        "humedad": [40, 70.5],
        "anidado": {"luz": "indirecta", "activo": True, "nota": None},
    }
    ruta = tmp_path / "datos.json"

    escribir_json(ruta, datos)

    assert leer_json(ruta) == datos


def test_el_archivo_queda_legible_y_en_utf8(tmp_path):
    ruta = tmp_path / "datos.json"

    escribir_json(ruta, {"planta": "Cactus de Oaxaca ñ"})

    texto = ruta.read_text(encoding="utf-8")
    assert "Cactus de Oaxaca ñ" in texto  # sin escapes ñ
    assert texto.endswith("\n")
    assert "\n  " in texto  # con sangría


def test_se_lee_el_ejemplo_del_repositorio():
    datos = leer_json(EJEMPLOS / "lecturas.json")

    assert isinstance(datos, list)
    assert len(datos) == 6


def test_acepta_una_ruta_como_texto(tmp_path):
    ruta = str(tmp_path / "datos.json")

    escribir_json(ruta, [1, 2, 3])

    assert leer_json(ruta) == [1, 2, 3]


# --- tipos que json no conoce ------------------------------------------------


def test_guarda_fechas_en_utc_con_z(tmp_path):
    ruta = tmp_path / "fechas.json"
    local = datetime(2026, 11, 27, 6, 0, tzinfo=timezone(timedelta(hours=-6)))

    escribir_json(
        ruta, {"utc": datetime(2026, 11, 27, 12, tzinfo=UTC), "local": local}
    )

    assert leer_json(ruta) == {
        "utc": "2026-11-27T12:00:00Z",
        "local": "2026-11-27T12:00:00Z",
    }


def test_guarda_date_y_uuid_como_texto(tmp_path):
    ruta = tmp_path / "tipos.json"
    identificador = UUID("11111111-1111-1111-1111-111111111111")

    escribir_json(ruta, {"dia": date(2026, 11, 27), "id": identificador})

    assert leer_json(ruta) == {
        "dia": "2026-11-27",
        "id": str(identificador),
    }


def test_una_fecha_sin_zona_horaria_no_se_guarda(tmp_path):
    ruta = tmp_path / "fecha.json"

    with pytest.raises(FechaInvalida):
        escribir_json(ruta, {"cuando": datetime(2026, 11, 27, 12)})

    assert not ruta.exists()


@pytest.mark.parametrize("valor", [object(), {1, 2}, b"bytes", Path("x")])
def test_un_tipo_desconocido_es_un_error_de_tipo(tmp_path, valor):
    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(tmp_path / "x.json", {"dato": valor})


@pytest.mark.parametrize("valor", [float("nan"), float("inf"), float("-inf")])
def test_no_guarda_nan_ni_infinito(tmp_path, valor):
    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(tmp_path / "x.json", {"humedad": valor})


def test_no_guarda_referencias_circulares(tmp_path):
    ciclo = []
    ciclo.append(ciclo)

    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(tmp_path / "x.json", ciclo)


def test_no_guarda_datos_demasiado_anidados(tmp_path):
    datos = []
    for _ in range(5000):
        datos = [datos]

    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(tmp_path / "x.json", datos)


# --- escritura atómica -------------------------------------------------------


def test_si_la_escritura_falla_el_archivo_anterior_queda_intacto(tmp_path):
    ruta = tmp_path / "datos.json"
    escribir_json(ruta, {"version": 1})
    antes = ruta.read_bytes()

    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(ruta, {"version": 2, "mal": object()})

    assert ruta.read_bytes() == antes
    # y no queda ningún temporal en la carpeta
    assert [p.name for p in tmp_path.iterdir()] == ["datos.json"]


def test_si_falla_la_primera_escritura_no_queda_ni_el_temporal(tmp_path):
    with pytest.raises(TipoDeDatoInvalido):
        escribir_json(tmp_path / "datos.json", object())

    assert list(tmp_path.iterdir()) == []


def test_escribir_reemplaza_el_archivo_existente(tmp_path):
    ruta = tmp_path / "datos.json"
    escribir_json(ruta, {"version": 1})

    escribir_json(ruta, {"version": 2})

    assert leer_json(ruta) == {"version": 2}
    assert [p.name for p in tmp_path.iterdir()] == ["datos.json"]


def test_si_no_se_puede_reemplazar_se_limpia_el_temporal(
    tmp_path, monkeypatch
):
    ruta = tmp_path / "datos.json"

    def falla(origen, destino):
        raise PermissionError("bloqueado")

    monkeypatch.setattr(os, "replace", falla)

    with pytest.raises(ArchivoNoDisponible):
        escribir_json(ruta, {"a": 1})

    assert list(tmp_path.iterdir()) == []


def test_escribir_en_una_carpeta_que_no_existe_es_un_error_de_archivo(
    tmp_path,
):
    ruta = tmp_path / "no_existe" / "datos.json"

    with pytest.raises(ArchivoNoDisponible) as error:
        escribir_json(ruta, {"a": 1})

    assert isinstance(error.value, ErrorDeInfraestructura)


# --- errores al leer ---------------------------------------------------------


def test_leer_un_archivo_que_no_existe(tmp_path):
    ruta = tmp_path / "carpeta_secreta" / "falta.json"

    with pytest.raises(ArchivoNoDisponible) as error:
        leer_json(ruta)

    # El mensaje lleva el nombre del archivo, no la ruta del servidor.
    assert "falta.json" in str(error.value)
    assert "carpeta_secreta" not in str(error.value)
    assert str(tmp_path) not in str(error.value)


def test_leer_una_carpeta_en_vez_de_un_archivo(tmp_path):
    with pytest.raises(ArchivoNoDisponible):
        leer_json(tmp_path)


@pytest.mark.parametrize(
    "contenido",
    [
        b"",
        b"   \n",
        b"{",
        b'{"a": }',
        b"[1, 2,]",
        b"{'a': 1}",
        b'{"a": 1} basura',
        b"no es json",
    ],
)
def test_json_mal_formado(tmp_path, contenido):
    ruta = _escribir_bytes(tmp_path / "malo.json", contenido)

    with pytest.raises(FormatoInvalido) as error:
        leer_json(ruta)

    assert isinstance(error.value, ErrorDeValidacion)
    assert "malo.json" in str(error.value)
    assert str(tmp_path) not in str(error.value)  # sin la ruta del servidor


def test_el_mensaje_dice_donde_esta_el_error(tmp_path):
    ruta = _escribir_bytes(tmp_path / "malo.json", b'{\n  "a": 1,\n  "b": }')

    with pytest.raises(FormatoInvalido) as error:
        leer_json(ruta)

    assert "línea 3" in str(error.value)


@pytest.mark.parametrize("constante", [b"NaN", b"Infinity", b"-Infinity"])
def test_rechaza_nan_e_infinito(tmp_path, constante):
    ruta = _escribir_bytes(
        tmp_path / "malo.json", b'{"humedad": ' + constante + b"}"
    )

    with pytest.raises(FormatoInvalido):
        leer_json(ruta)


def test_rechaza_un_documento_demasiado_anidado(tmp_path):
    ruta = _escribir_bytes(tmp_path / "hondo.json", b"[" * 200_000)

    with pytest.raises(FormatoInvalido):
        leer_json(ruta)


def test_rechaza_un_archivo_que_no_es_utf8(tmp_path):
    ruta = _escribir_bytes(
        tmp_path / "latin1.json", '{"a": "ñ"}'.encode("latin-1")
    )

    with pytest.raises(FormatoInvalido) as error:
        leer_json(ruta)

    assert "UTF-8" in str(error.value)


# --- tamaño máximo -----------------------------------------------------------


def test_el_tamano_maximo_por_defecto_es_de_50_mb():
    assert TAMANO_MAXIMO_BYTES == 50 * 1024 * 1024


def test_un_archivo_justo_en_el_limite_se_lee(tmp_path):
    ruta = _escribir_bytes(tmp_path / "justo.json", b"[1]")  # 3 bytes

    assert leer_json(ruta, tamano_maximo=3) == [1]


def test_un_archivo_un_byte_arriba_del_limite_se_rechaza(tmp_path):
    ruta = _escribir_bytes(tmp_path / "grande.json", b"[1]")

    with pytest.raises(ArchivoDemasiadoGrande) as error:
        leer_json(ruta, tamano_maximo=2)

    assert error.value.tamano == 3
    assert error.value.maximo == 2
    assert "grande.json" in str(error.value)


def test_el_archivo_demasiado_grande_se_rechaza_sin_abrirlo(
    tmp_path, archivos_abiertos
):
    ruta = _escribir_bytes(tmp_path / "grande.json", b"[1]")
    archivos_abiertos.clear()

    with pytest.raises(ArchivoDemasiadoGrande):
        leer_json(ruta, tamano_maximo=2)

    assert archivos_abiertos == []


# --- el administrador de contexto cierra el archivo --------------------------


def test_el_archivo_se_cierra_despues_de_leer(tmp_path, archivos_abiertos):
    ruta = tmp_path / "datos.json"
    escribir_json(ruta, [1])
    archivos_abiertos.clear()

    leer_json(ruta)

    assert len(archivos_abiertos) == 1
    assert archivos_abiertos[0].closed


def test_el_archivo_se_cierra_aunque_la_lectura_falle(
    tmp_path, archivos_abiertos
):
    ruta = _escribir_bytes(tmp_path / "malo.json", b"{")
    archivos_abiertos.clear()  # sin contar el que creó el archivo de prueba

    with pytest.raises(FormatoInvalido):
        leer_json(ruta)

    assert len(archivos_abiertos) == 1
    assert archivos_abiertos[0].closed


def test_el_json_leido_se_puede_borrar_enseguida(tmp_path):
    """En Windows un archivo que quedó abierto no se puede borrar."""
    ruta = tmp_path / "datos.json"
    escribir_json(ruta, [1])
    leer_json(ruta)

    ruta.unlink()

    assert not ruta.exists()


def test_el_contenido_es_json_estandar(tmp_path):
    ruta = tmp_path / "datos.json"

    escribir_json(ruta, {"a": [1, 2.5, "x", None, True]})

    # Lo lee cualquier otro programa, no solo nuestro lector.
    assert json.loads(ruta.read_text(encoding="utf-8")) == {
        "a": [1, 2.5, "x", None, True]
    }
