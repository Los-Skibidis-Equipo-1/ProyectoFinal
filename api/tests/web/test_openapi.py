"""Documentación OpenAPI (B12): ``docs/openapi.json`` y su generador.

El archivo se genera con ``python -m plantas.web.openapi``. Estas pruebas
comprueban que existe, que **está al día con las rutas del código** (si
alguien agrega o cambia una ruta y olvida regenerarlo, falla) y que lo que
dice coincide con lo que la API responde de verdad.

La comparación con el archivo es por contenido (rutas, códigos, esquemas y
campos), no letra por letra: así no falla porque otra versión de pydantic
ordene o redacte algo distinto. Para la comparación exacta está
``--revisar``.
"""

import json
import runpy
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web import openapi  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

ARCHIVO = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"
PUBLICAS = {("get", "/salud"), ("post", "/registro"), ("post", "/sesion")}
DE_DISPOSITIVO = {("post", "/lecturas")}
METODOS = {"get", "post", "patch", "put", "delete"}


@pytest.fixture(scope="module")
def generado():
    return openapi.construir_documento()


@pytest.fixture(scope="module")
def guardado():
    assert ARCHIVO.exists(), "Falta docs/openapi.json: genéralo (ver README)"
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))


def operaciones(documento):
    return {
        (metodo, ruta): operacion
        for ruta, definicion in documento["paths"].items()
        for metodo, operacion in definicion.items()
        if metodo in METODOS
    }


def resumen(documento):
    """Lo que importa del documento, sin el orden ni la redacción."""
    esquemas = documento["components"]["schemas"]
    return {
        "operaciones": {
            clave: sorted(operacion["responses"])
            for clave, operacion in operaciones(documento).items()
        },
        "esquemas": {
            nombre: sorted(esquema.get("properties", {}))
            for nombre, esquema in esquemas.items()
        },
        "version": documento["info"]["version"],
        "seguridad": documento["components"].get("securitySchemes"),
    }


# --- el archivo del repositorio --------------------------------------------


def test_el_archivo_del_repositorio_esta_al_dia_con_el_codigo(
    generado, guardado
):
    assert resumen(guardado) == resumen(generado), (
        "docs/openapi.json no coincide con las rutas del código; "
        "regénéralo con: python -m plantas.web.openapi ../docs/openapi.json"
    )


def test_el_archivo_es_json_valido_y_sin_secretos():
    texto = ARCHIVO.read_text(encoding="utf-8")  # acepta LF o CRLF

    assert json.loads(texto)["openapi"]
    assert texto.endswith("\n")
    for secreto in (LLAVE_JWT, "password_hash", "correo_hmac", "JWT_SECRET"):
        assert secreto not in texto


# --- lo que dice el documento -----------------------------------------------


def test_documenta_todas_las_rutas_de_la_api(generado):
    esperadas = {
        ("get", "/salud"),
        ("post", "/registro"),
        ("post", "/sesion"),
        ("get", "/yo"),
        ("get", "/especies"),
        ("get", "/plantas"),
        ("post", "/plantas"),
        ("get", "/plantas/{planta_id}"),
        ("patch", "/plantas/{planta_id}/estatus"),
        ("get", "/plantas/{planta_id}/cuidados"),
        ("post", "/plantas/{planta_id}/cuidados"),
        ("get", "/plantas/{planta_id}/proximo-riego"),
        ("get", "/plantas/{planta_id}/lecturas"),
        ("post", "/lecturas"),
        ("get", "/alertas"),
        ("post", "/alertas/{alerta_id}/atender"),
        ("get", "/admin/regiones/{region_id}/usuarios"),
        ("patch", "/admin/regiones/{region_id}/usuarios/{usuario_id}"),
    }

    assert set(operaciones(generado)) == esperadas


def test_cada_ruta_tiene_resumen_y_etiqueta_conocida(generado):
    etiquetas = {e["name"] for e in generado["tags"]}

    for clave, operacion in operaciones(generado).items():
        assert operacion.get("summary"), clave
        assert operacion["tags"] and set(operacion["tags"]) <= etiquetas, clave


def test_solo_las_rutas_publicas_no_piden_token(generado):
    for clave, operacion in operaciones(generado).items():
        if clave in PUBLICAS:
            assert "security" not in operacion, clave
        else:
            # Las personas usan su token de sesión; los sensores, su
            # credencial de dispositivo (solo para mandar lecturas).
            esquema = (
                "Dispositivo" if clave in DE_DISPOSITIVO else "HTTPBearer"
            )
            assert operacion["security"] == [{esquema: []}], clave
            assert "401" in operacion["responses"], clave


def test_las_rutas_de_administracion_documentan_el_403(generado):
    for (metodo, ruta), operacion in operaciones(generado).items():
        if ruta.startswith("/admin/"):
            assert "403" in operacion["responses"], (metodo, ruta)
        else:
            assert "403" not in operacion["responses"], (metodo, ruta)


def test_los_cuerpos_de_entrada_no_aceptan_campos_de_mas(generado):
    esquemas = generado["components"]["schemas"]
    entradas = [n for n in esquemas if n.endswith("Entrada")]

    assert len(entradas) == 7
    for nombre in entradas:
        assert esquemas[nombre].get("additionalProperties") is False, nombre


def test_ninguna_salida_lleva_secretos(generado):
    esquemas = generado["components"]["schemas"]
    prohibidos = {"password", "password_hash", "correo_hmac", "token_hash"}

    for nombre, esquema in esquemas.items():
        if nombre.endswith("Salida"):
            assert not prohibidos & set(esquema["properties"]), nombre


def test_el_documento_dice_la_misma_forma_de_422_que_la_api_responde(
    generado,
):
    esquemas = generado["components"]["schemas"]
    assert "HTTPValidationError" not in esquemas
    assert "ValidationError" not in esquemas
    documentado = esquemas["ErrorDeDatos"]

    servicios = Servicios(
        cuentas=Falso(),
        jardin=Falso(),
        administracion=Falso(),
        tokens=ServicioDeTokens(LLAVE_JWT),
    )
    real = TestClient(crear_app(servicios)).post("/sesion", json={}).json()

    assert set(real) <= set(documentado["properties"])
    assert set(documentado["required"]) <= set(real)
    for operacion in operaciones(generado).values():
        if "422" in operacion["responses"]:
            referencia = operacion["responses"]["422"]["content"][
                "application/json"
            ]["schema"]["$ref"]
            assert referencia.endswith("/ErrorDeDatos")


def test_los_codigos_de_exito_son_los_que_la_api_devuelve(generado):
    exitos = {
        clave: sorted(c for c in op["responses"] if c.startswith("2"))
        for clave, op in operaciones(generado).items()
    }

    assert exitos[("post", "/registro")] == ["201"]
    assert exitos[("post", "/sesion")] == ["200"]
    assert exitos[("post", "/plantas")] == ["201"]
    assert exitos[("post", "/alertas/{alerta_id}/atender")] == ["204"]
    assert exitos[("get", "/salud")] == ["200"]


# --- el generador ------------------------------------------------------------


def test_el_texto_generado_es_estable_y_legible(generado):
    uno = openapi.a_texto(generado)
    dos = openapi.a_texto(openapi.construir_documento())

    assert uno == dos
    assert uno.endswith("}\n")
    assert '\n  "info"' in uno  # con sangría
    assert "Datos no válidos" in uno  # acentos sin escapar


def test_escribir_crea_el_archivo_y_las_carpetas(tmp_path, capsys):
    destino = tmp_path / "nueva" / "carpeta" / "openapi.json"

    assert openapi.main([str(destino)]) == 0

    assert json.loads(destino.read_text(encoding="utf-8"))["openapi"]
    assert "Escrito" in capsys.readouterr().out
    assert b"\r" not in destino.read_bytes()


def test_revisar_acepta_un_archivo_al_dia_y_no_lo_toca(tmp_path, capsys):
    destino = tmp_path / "openapi.json"
    openapi.main([str(destino)])
    antes = destino.read_bytes()

    assert openapi.main([str(destino), "--revisar"]) == 0

    assert destino.read_bytes() == antes
    assert "al día" in capsys.readouterr().out


@pytest.mark.parametrize("contenido", [None, "{}\n", "texto viejo"])
def test_revisar_falla_si_falta_o_esta_desactualizado(
    tmp_path, capsys, contenido
):
    destino = tmp_path / "openapi.json"
    if contenido is not None:
        destino.write_text(contenido, encoding="utf-8")

    assert openapi.main([str(destino), "--revisar"]) == 1

    assert "no está al día" in capsys.readouterr().err
    if contenido is None:
        assert not destino.exists()
    else:
        assert destino.read_text(encoding="utf-8") == contenido


@pytest.mark.filterwarnings("ignore:.*found in sys.modules:RuntimeWarning")
def test_se_puede_correr_como_modulo(tmp_path, monkeypatch):
    destino = tmp_path / "openapi.json"
    monkeypatch.setattr("sys.argv", ["openapi", str(destino)])

    with pytest.raises(SystemExit) as salida:
        runpy.run_module("plantas.web.openapi", run_name="__main__")

    assert salida.value.code == 0
    assert destino.exists()
