"""Pruebas que respaldan la nota de SOLID (``docs/arquitectura/solid.md``).

No prueban funciones nuevas: comprueban que la estructura del código sigue
cumpliendo lo que la nota afirma, para que un cambio que la rompa falle en el
CI en vez de pasar sin que nadie lo note.
"""

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import plantas
from plantas.dominio.lecturas import (
    LecturaAmbiente,
    LecturaHumedad,
    LecturaSensor,
)

RAIZ = Path(plantas.__file__).resolve().parent
AHORA = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
COMUNES = {
    "sensor_id": "22222222-2222-2222-2222-222222222222",
    "planta_id": "33333333-3333-3333-3333-333333333333",
    "region_id": 2,
    "timestamp": AHORA - timedelta(minutes=5),
    "ahora": AHORA,
}

# --- D (inversión de dependencias): las capas solo miran hacia abajo ------

# Para cada capa, de qué otras capas del paquete puede importar.
CAPAS_PERMITIDAS = {
    "dominio": set(),
    "seguridad": {"dominio"},
    "datos": {"dominio"},
    "analisis": {"dominio", "datos"},
    "servicios": {"dominio", "datos", "seguridad"},
    "web": {"dominio", "datos", "seguridad", "servicios"},
}


def _capas_que_importa(carpeta: Path) -> set[str]:
    """Nombres de las otras capas de ``plantas`` que importa la carpeta."""
    capas: set[str] = set()
    for archivo in carpeta.rglob("*.py"):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module:
                modulos = [nodo.module]
            elif isinstance(nodo, ast.Import):
                modulos = [alias.name for alias in nodo.names]
            else:
                continue
            for modulo in modulos:
                partes = modulo.split(".")
                if partes[0] == "plantas" and len(partes) > 1:
                    capas.add(partes[1])
    capas.discard(carpeta.name)
    return capas


@pytest.mark.parametrize("capa", sorted(CAPAS_PERMITIDAS))
def test_cada_capa_solo_importa_de_las_capas_de_abajo(capa):
    importadas = _capas_que_importa(RAIZ / capa)
    prohibidas = importadas - CAPAS_PERMITIDAS[capa]
    assert not prohibidas, (
        f"plantas.{capa} no debe importar de: {sorted(prohibidas)}"
    )


def test_todas_las_capas_del_paquete_estan_en_la_tabla():
    carpetas = {
        carpeta.name
        for carpeta in RAIZ.iterdir()
        if carpeta.is_dir() and (carpeta / "__init__.py").exists()
    }
    # El simulador es una herramienta aparte: no la usa ninguna otra capa.
    assert carpetas - {"simulador"} == set(CAPAS_PERMITIDAS)


# --- O y L (abierto/cerrado y sustitución de Liskov) ----------------------


def _ejemplo_de_humedad() -> LecturaSensor:
    return LecturaHumedad(humedad_suelo_pct=40, **COMUNES)


def _ejemplo_de_ambiente() -> LecturaSensor:
    return LecturaAmbiente(
        temperatura_c=22, humedad_relativa_pct=55, **COMUNES
    )


EJEMPLOS = {"humedad": _ejemplo_de_humedad, "ambiente": _ejemplo_de_ambiente}


def test_cada_tipo_registrado_tiene_su_ejemplo_en_esta_prueba():
    # Si alguien agrega un tipo de sensor, esta prueba obliga a agregarle un
    # ejemplo y así a pasar por las pruebas de sustitución de abajo.
    assert set(EJEMPLOS) == set(LecturaSensor._registro)


@pytest.mark.parametrize("tipo", sorted(EJEMPLOS))
def test_cualquier_lectura_se_usa_igual_por_la_clase_base(tipo):
    lectura: LecturaSensor = EJEMPLOS[tipo]()
    assert isinstance(lectura, LecturaSensor)
    assert lectura.tipo == tipo
    assert isinstance(lectura.resumen(), str) and lectura.resumen()
    humedad = lectura.humedad_para_planta()
    assert humedad is None or 0 <= humedad <= 100
    documento = lectura.a_documento()
    assert documento["tipo"] == tipo
    assert LecturaSensor.desde_documento(documento) == lectura


def test_un_tipo_de_sensor_nuevo_se_agrega_sin_tocar_las_demas_clases(
    monkeypatch,
):
    # La copia evita que el tipo de prueba se quede registrado para siempre.
    monkeypatch.setattr(
        LecturaSensor, "_registro", dict(LecturaSensor._registro)
    )

    class LecturaLuz(LecturaSensor):
        tipo = "luz"

        def __init__(self, *, lux: float, **comunes: object) -> None:
            super().__init__(**comunes)  # type: ignore[arg-type]
            self.lux = lux

        def _medidas(self) -> dict[str, float]:
            return {"lux": self.lux}

        def resumen(self) -> str:
            return f"Luz: {self.lux:g} lx"

        @classmethod
        def _desde_medidas(cls, comunes, documento):
            return cls(lux=documento["lux"], **comunes)

    lectura = LecturaLuz(lux=300, **COMUNES)
    recuperada = LecturaSensor.desde_documento(lectura.a_documento())
    assert isinstance(recuperada, LecturaLuz)
    assert recuperada.lux == 300
    assert lectura.humedad_para_planta() is None
    # Los tipos de antes siguen igual.
    assert (
        LecturaSensor.desde_documento(_ejemplo_de_humedad().a_documento())
        == _ejemplo_de_humedad()
    )
