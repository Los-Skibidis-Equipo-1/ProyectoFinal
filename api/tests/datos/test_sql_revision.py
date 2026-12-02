"""Revisión automática del SQL de toda la API (issue #29).

Lo que el issue pide "revisar en el código" se revisa aquí en cada corrida:

* Todo ``execute`` recibe una constante ``SQL_*`` del módulo, nunca un texto
  armado al momento (f-string, ``+``, ``%`` o ``.format``), así que los
  valores solo pueden viajar como parámetros.
* Toda consulta a una tabla fragmentada filtra por ``region_id``.

Las pruebas leen el código fuente de TODO el paquete ``plantas``; cuando B10
o B11 agreguen consultas, esta revisión las cubre sin tocar nada.
"""

import ast
import re
from pathlib import Path

import pytest

import plantas

PAQUETE = Path(plantas.__file__).parent
ARCHIVOS = sorted(PAQUETE.rglob("*.py"))
# Tablas que están partidas por región (A9). Las demás son globales.
FRAGMENTADAS = {"usuario", "planta", "sensor", "cuidado", "alerta"}
REFERENCIA_A_TABLA = re.compile(
    r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:app\.)?([a-z_]+)", re.IGNORECASE
)


def _arbol(archivo):
    return ast.parse(archivo.read_text(encoding="utf-8"), str(archivo))


def constantes_sql():
    """(archivo, nombre, texto) de cada ``SQL_*`` literal del paquete."""
    encontradas = []
    for archivo in ARCHIVOS:
        for nodo in _arbol(archivo).body:
            if not isinstance(nodo, ast.Assign):
                continue
            for destino in nodo.targets:
                if isinstance(destino, ast.Name) and destino.id.startswith(
                    "SQL_"
                ):
                    # literal_eval solo acepta literales: un f-string o una
                    # suma de textos falla aquí y deja la prueba en rojo.
                    texto = ast.literal_eval(nodo.value)
                    encontradas.append((archivo.name, destino.id, texto))
    return encontradas


CONSTANTES = constantes_sql()


def test_se_encontraron_constantes_sql_en_el_paquete():
    nombres = {nombre for _, nombre, _ in CONSTANTES}
    assert {"SQL_INSERTAR_PLANTA", "SQL_FIJAR_USUARIO"} <= nombres
    assert len(CONSTANTES) >= 15


@pytest.mark.parametrize("archivo", ARCHIVOS, ids=lambda a: a.name)
def test_todo_execute_recibe_una_constante_sql(archivo):
    for nodo in ast.walk(_arbol(archivo)):
        if (
            isinstance(nodo, ast.Call)
            and isinstance(nodo.func, ast.Attribute)
            and nodo.func.attr in {"execute", "executemany"}
        ):
            primero = nodo.args[0] if nodo.args else None
            assert isinstance(primero, ast.Name), (
                f"{archivo.name}:{nodo.lineno}: execute debe recibir una "
                "constante SQL_*, no un texto armado"
            )
            assert primero.id.startswith("SQL_"), (
                f"{archivo.name}:{nodo.lineno}: {primero.id} no es SQL_*"
            )


@pytest.mark.parametrize("archivo", ARCHIVOS, ids=lambda a: a.name)
def test_nadie_construye_sql_con_formato_de_texto(archivo):
    """Ningún SQL_* se arma con f-string, concatenación o .format()."""
    for nodo in _arbol(archivo).body:
        if isinstance(nodo, ast.Assign) and any(
            isinstance(d, ast.Name) and d.id.startswith("SQL_")
            for d in nodo.targets
        ):
            for hijo in ast.walk(nodo.value):
                assert not isinstance(
                    hijo, (ast.JoinedStr, ast.FormattedValue, ast.Call)
                ), f"{archivo.name}:{nodo.lineno}: SQL armado con código"
                assert not (
                    isinstance(hijo, ast.BinOp)
                    and isinstance(hijo.op, (ast.Add, ast.Mod))
                ), f"{archivo.name}:{nodo.lineno}: SQL pegado con + o %"


def tablas_fragmentadas(sql):
    return [
        t.lower()
        for t in REFERENCIA_A_TABLA.findall(sql)
        if t.lower() in FRAGMENTADAS
    ]


@pytest.mark.parametrize(
    ("archivo", "nombre", "sql"), CONSTANTES, ids=lambda v: str(v)[:40]
)
def test_toda_consulta_a_una_tabla_fragmentada_filtra_por_region(
    archivo, nombre, sql
):
    tablas = tablas_fragmentadas(sql)
    if not tablas:
        pytest.skip("no toca tablas fragmentadas")
    if sql.lstrip().upper().startswith("INSERT"):
        columnas = sql[: sql.upper().index("VALUES")]
        assert "region_id" in columnas, f"{nombre}: INSERT sin region_id"
        return
    filtros = re.findall(
        r"\b(?:\w+\.)?region_id\s*=\s*(?:%s|\w+\.region_id)", sql
    )
    assert len(filtros) >= len(tablas), (
        f"{nombre}: toca {tablas} pero solo filtra {len(filtros)} "
        "vez/veces por region_id"
    )
    assert re.search(r"\bregion_id\s*=\s*%s", sql), (
        f"{nombre}: la región debe llegar como parámetro (region_id = %s)"
    )


def test_los_procedimientos_reciben_la_region_como_primer_parametro():
    for _, nombre, sql in CONSTANTES:
        if sql.lstrip().upper().startswith("CALL"):
            assert re.search(r"\(\s*%s::smallint", sql), nombre


def test_el_directorio_no_se_trata_como_tabla_fragmentada():
    assert "directorio_correo" not in FRAGMENTADAS
    assert tablas_fragmentadas("SELECT 1 FROM directorio_correo") == []


def test_la_revision_detecta_una_consulta_sin_region():
    assert tablas_fragmentadas("SELECT * FROM planta WHERE x = %s") == [
        "planta"
    ]
    sin_filtro = "SELECT * FROM planta p WHERE p.usuario_id = %s"
    assert not re.search(r"\bregion_id\s*=\s*%s", sin_filtro)


def test_la_revision_cuenta_cada_tabla_fragmentada_de_un_join():
    sql = (
        "SELECT 1 FROM planta p JOIN sensor s ON s.planta_id = p.planta_id "
        "WHERE p.region_id = %s"
    )
    assert tablas_fragmentadas(sql) == ["planta", "sensor"]
    filtros = re.findall(
        r"\b(?:\w+\.)?region_id\s*=\s*(?:%s|\w+\.region_id)", sql
    )
    assert len(filtros) < 2  # falta el filtro de sensor: la prueba fallaría
