"""Pruebas de la ingesta de lecturas (plantas.servicios.ingesta).

PostgreSQL y MongoDB son falsos: se comprueba el orden de los pasos, que la
identidad sale de la credencial y de la base (nunca del cuerpo), que solo se
aceptan las medidas del tipo del sensor y que la planta se actualiza después
de guardar en MongoDB y de una forma que repetir una lectura no daña.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from plantas.datos.repositorio import SensorParaIngesta
from plantas.dominio.excepciones import (
    CampoVacio,
    ErrorDeValidacion,
    FechaInvalida,
    LecturaFueraDeRango,
    LecturaNoGuardada,
    NodoNoDisponible,
    OpcionNoPermitida,
    PlantaInactiva,
    TipoDeDatoInvalido,
    TokenInvalido,
)
from plantas.seguridad.dispositivos import CredencialesDeDispositivo
from plantas.servicios import ingesta as modulo
from plantas.servicios.ingesta import (
    TOLERANCIA_DE_RELOJ,
    ResultadoDeIngesta,
    ServicioDeIngesta,
)
from tests.fabricas import AHORA, MINUTO, PLANTA_ID, SENSOR_ID, USUARIO_ID
from tests.servicios.falsos import NodosFalsos

REGION = 2
CREDENCIALES = CredencialesDeDispositivo("d" * 40)
CREDENCIAL = CREDENCIALES.emitir(REGION, SENSOR_ID)


class RepositorioFalso:
    def __init__(self, eventos):
        self.eventos = eventos
        self.lecturas = []
        self.es_nueva = True
        self.falla = None

    def guardar_lectura(self, lectura):
        self.eventos.append("mongo")
        if self.falla:
            raise self.falla
        self.lecturas.append(lectura)
        return self.es_nueva


class Mundo:
    """Lo que cambia entre pruebas: el sensor que hay en la base y lo que
    pasa al guardar."""

    def __init__(self, monkeypatch):
        self.eventos = []
        self.sensor = SensorParaIngesta(
            planta_id=PLANTA_ID,
            tipo="humedad",
            activo=True,
            usuario_id=USUARIO_ID,
            estatus_de_la_planta="activa",
        )
        self.actualizaciones = []
        self.actualiza = True
        self.falla_al_actualizar = None
        self.nodos = NodosFalsos()
        self.repositorio = RepositorioFalso(self.eventos)
        base = self.nodos.transaccion

        def transaccion(region_id, **opciones):
            self.eventos.append(("transaccion", region_id, dict(opciones)))
            return base(region_id, **opciones)

        self.nodos.transaccion = transaccion

        def obtener(cursor, region_id, sensor_id):
            self.eventos.append(("sensor", region_id, sensor_id))
            return self.sensor

        def actualizar(cursor, region_id, planta_id, humedad, momento):
            self.eventos.append("planta")
            if self.falla_al_actualizar:
                raise self.falla_al_actualizar
            self.actualizaciones.append(
                (region_id, planta_id, humedad, momento)
            )
            return self.actualiza

        monkeypatch.setattr(modulo, "obtener_sensor_para_ingesta", obtener)
        monkeypatch.setattr(modulo, "actualizar_humedad_de_planta", actualizar)
        self.servicio = ServicioDeIngesta(
            self.nodos, self.repositorio, CREDENCIALES, ahora=lambda: AHORA
        )

    def registrar(self, datos, credencial=CREDENCIAL):
        return self.servicio.registrar(credencial, datos)


@pytest.fixture
def mundo(monkeypatch):
    return Mundo(monkeypatch)


# --- el camino bueno ---------------------------------------------------------


def test_una_lectura_de_humedad_se_guarda_y_actualiza_la_planta(mundo):
    resultado = mundo.registrar({"humedad_suelo_pct": 22.5})

    assert resultado == ResultadoDeIngesta(True, True)
    (lectura,) = mundo.repositorio.lecturas
    assert lectura.humedad_suelo_pct == 22.5
    assert (lectura.sensor_id, lectura.planta_id, lectura.region_id) == (
        SENSOR_ID,
        PLANTA_ID,
        REGION,
    )
    assert mundo.actualizaciones == [(REGION, PLANTA_ID, 22.5, AHORA)]


def test_el_orden_es_sensor_luego_mongodb_luego_planta(mundo):
    mundo.registrar({"humedad_suelo_pct": 30})

    pasos = [e if isinstance(e, str) else e[0] for e in mundo.eventos]
    assert pasos == ["transaccion", "sensor", "mongo", "transaccion", "planta"]


def test_se_lee_en_solo_lectura_y_se_escribe_como_la_duena(mundo):
    mundo.registrar({"humedad_suelo_pct": 30})

    lectura, escritura = [
        e
        for e in mundo.eventos
        if isinstance(e, tuple) and e[0] == "transaccion"
    ]
    assert lectura == ("transaccion", REGION, {"solo_lectura": True})
    assert escritura == ("transaccion", REGION, {"usuario_id": USUARIO_ID})


def test_la_planta_y_la_region_salen_de_la_base_y_de_la_credencial(mundo):
    otra_planta = UUID(int=999)
    mundo.sensor = SensorParaIngesta(
        otra_planta, "humedad", True, USUARIO_ID, "activa"
    )

    mundo.registrar({"humedad_suelo_pct": 30})

    assert mundo.repositorio.lecturas[0].planta_id == otra_planta
    assert mundo.eventos[1] == ("sensor", REGION, SENSOR_ID)


def test_sin_timestamp_se_usa_la_hora_del_servidor(mundo):
    mundo.registrar({"humedad_suelo_pct": 30})

    assert mundo.repositorio.lecturas[0].timestamp == AHORA


def test_con_timestamp_se_respeta(mundo):
    antes = AHORA - 5 * MINUTO

    mundo.registrar({"humedad_suelo_pct": 30, "timestamp": antes})

    assert mundo.repositorio.lecturas[0].timestamp == antes
    assert mundo.actualizaciones[0][3] == antes


def test_una_lectura_de_ambiente_se_guarda_y_no_toca_la_planta(mundo):
    mundo.sensor = SensorParaIngesta(
        PLANTA_ID, "ambiente", True, USUARIO_ID, "activa"
    )

    resultado = mundo.registrar(
        {"temperatura_c": 24.5, "humedad_relativa_pct": 58}
    )

    assert resultado == ResultadoDeIngesta(True, False)
    assert mundo.repositorio.lecturas[0].temperatura_c == 24.5
    assert mundo.actualizaciones == []
    assert "planta" not in mundo.eventos
    # Ni siquiera abre la transacción de escritura.
    assert len([e for e in mundo.eventos if e[0] == "transaccion"]) == 1


def test_el_reloj_adelantado_unos_segundos_se_tolera(mundo):
    adelantado = AHORA + TOLERANCIA_DE_RELOJ - timedelta(seconds=1)

    mundo.registrar({"humedad_suelo_pct": 30, "timestamp": adelantado})

    assert mundo.repositorio.lecturas[0].timestamp == adelantado


def test_mas_adelantado_que_la_tolerancia_se_rechaza(mundo):
    futuro = AHORA + TOLERANCIA_DE_RELOJ + timedelta(seconds=1)

    with pytest.raises(FechaInvalida):
        mundo.registrar({"humedad_suelo_pct": 30, "timestamp": futuro})

    assert mundo.repositorio.lecturas == []


def test_cinco_minutos_en_el_futuro_se_rechaza_y_treinta_segundos_no(mundo):
    """Con números fijos, para no depender de la constante del módulo."""
    mundo.registrar(
        {"humedad_suelo_pct": 30, "timestamp": AHORA + timedelta(seconds=30)}
    )

    with pytest.raises(FechaInvalida):
        mundo.registrar(
            {
                "humedad_suelo_pct": 30,
                "timestamp": AHORA + timedelta(minutes=5),
            }
        )


# --- lecturas repetidas y planta que no cambia -------------------------------


def test_una_lectura_repetida_se_reporta_pero_vuelve_a_intentar_la_planta(
    mundo,
):
    """Si el UPDATE falló la vez anterior, el reintento debe completarlo."""
    mundo.repositorio.es_nueva = False

    resultado = mundo.registrar({"humedad_suelo_pct": 30})

    assert resultado == ResultadoDeIngesta(False, True)
    assert mundo.actualizaciones != []


def test_si_la_planta_ya_tenia_una_lectura_mas_nueva_no_cambia(mundo):
    mundo.actualiza = False

    resultado = mundo.registrar({"humedad_suelo_pct": 30})

    assert resultado == ResultadoDeIngesta(True, False)


# --- credencial y sensor -----------------------------------------------------


@pytest.mark.parametrize("mala", [None, "", "x", "pl1.2.a.b", 5])
def test_una_credencial_mala_es_401_y_no_toca_ninguna_base(mundo, mala):
    with pytest.raises(TokenInvalido):
        mundo.registrar({"humedad_suelo_pct": 30}, credencial=mala)

    assert mundo.eventos == []


def test_una_credencial_de_otra_llave_es_401(mundo):
    ajena = CredencialesDeDispositivo("z" * 40).emitir(REGION, SENSOR_ID)

    with pytest.raises(TokenInvalido):
        mundo.registrar({"humedad_suelo_pct": 30}, credencial=ajena)

    assert mundo.eventos == []


def test_un_sensor_que_no_existe_es_401_igual_que_una_credencial_mala(mundo):
    mundo.sensor = None

    with pytest.raises(TokenInvalido):
        mundo.registrar({"humedad_suelo_pct": 30})

    assert mundo.repositorio.lecturas == []


def test_un_sensor_desactivado_es_401_y_no_guarda_nada(mundo):
    mundo.sensor = SensorParaIngesta(
        PLANTA_ID, "humedad", False, USUARIO_ID, "activa"
    )

    with pytest.raises(TokenInvalido):
        mundo.registrar({"humedad_suelo_pct": 30})

    assert mundo.repositorio.lecturas == []
    assert mundo.actualizaciones == []


@pytest.mark.parametrize("estatus", ["fallecida", "regalada"])
def test_una_planta_que_ya_no_esta_activa_es_409(mundo, estatus):
    mundo.sensor = SensorParaIngesta(
        PLANTA_ID, "humedad", True, USUARIO_ID, estatus
    )

    with pytest.raises(PlantaInactiva):
        mundo.registrar({"humedad_suelo_pct": 30})

    assert mundo.repositorio.lecturas == []


def test_la_credencial_vale_solo_en_su_region(mundo):
    """La credencial de la región 1 no abre el sensor en la región 2."""
    de_otra_region = CREDENCIALES.emitir(1, SENSOR_ID)

    mundo.registrar({"humedad_suelo_pct": 30}, credencial=de_otra_region)

    assert mundo.eventos[1] == ("sensor", 1, SENSOR_ID)


# --- lo que manda el sensor --------------------------------------------------


@pytest.mark.parametrize(
    "dato",
    [
        {"humedad_suelo_pct": 30, "planta_id": str(UUID(int=1))},
        {"humedad_suelo_pct": 30, "region_id": 1},
        {"humedad_suelo_pct": 30, "sensor_id": str(UUID(int=1))},
        {"humedad_suelo_pct": 30, "tipo": "ambiente"},
        {"humedad_suelo_pct": 30, "temperatura_c": 20},
        {"humedad_suelo_pct": 30, "$ne": ""},
    ],
)
def test_un_sensor_no_puede_mandar_identidad_ni_medidas_de_otro_tipo(
    mundo, dato
):
    with pytest.raises(OpcionNoPermitida):
        mundo.registrar(dato)

    assert mundo.repositorio.lecturas == []


def test_un_sensor_de_ambiente_no_puede_mandar_humedad_del_suelo(mundo):
    mundo.sensor = SensorParaIngesta(
        PLANTA_ID, "ambiente", True, USUARIO_ID, "activa"
    )

    with pytest.raises(OpcionNoPermitida):
        mundo.registrar(
            {
                "temperatura_c": 20,
                "humedad_relativa_pct": 50,
                "humedad_suelo_pct": 10,
            }
        )


@pytest.mark.parametrize(
    ("dato", "error"),
    [
        ({}, ErrorDeValidacion),
        ({"timestamp": AHORA}, ErrorDeValidacion),
        ({"humedad_suelo_pct": -1}, LecturaFueraDeRango),
        ({"humedad_suelo_pct": 100.1}, LecturaFueraDeRango),
        ({"humedad_suelo_pct": "mojado"}, TipoDeDatoInvalido),
        ({"humedad_suelo_pct": float("nan")}, ErrorDeValidacion),
        ({"humedad_suelo_pct": float("inf")}, ErrorDeValidacion),
        ({"humedad_suelo_pct": True}, ErrorDeValidacion),
    ],
)
def test_una_medida_mala_se_rechaza_antes_de_guardar(mundo, dato, error):
    with pytest.raises(error):
        mundo.registrar(dato)

    assert mundo.repositorio.lecturas == []
    assert mundo.actualizaciones == []


def test_los_extremos_de_humedad_se_aceptan(mundo):
    mundo.registrar({"humedad_suelo_pct": 0})
    mundo.registrar({"humedad_suelo_pct": 100})

    assert [m.humedad_suelo_pct for m in mundo.repositorio.lecturas] == [
        0,
        100,
    ]


def test_a_un_sensor_de_ambiente_le_faltan_medidas(mundo):
    mundo.sensor = SensorParaIngesta(
        PLANTA_ID, "ambiente", True, USUARIO_ID, "activa"
    )

    with pytest.raises(ErrorDeValidacion):
        mundo.registrar({"temperatura_c": 20})


def test_una_fecha_sin_zona_horaria_se_rechaza(mundo):
    with pytest.raises(FechaInvalida):
        mundo.registrar(
            {"humedad_suelo_pct": 30, "timestamp": AHORA.replace(tzinfo=None)}
        )

    assert mundo.repositorio.lecturas == []


def test_campo_vacio_es_un_error_de_validacion():
    assert issubclass(CampoVacio, ErrorDeValidacion)


# --- fallas de infraestructura -----------------------------------------------


def test_si_mongodb_no_guarda_la_planta_no_se_actualiza(mundo):
    mundo.repositorio.falla = LecturaNoGuardada(SENSOR_ID, 3)

    with pytest.raises(LecturaNoGuardada):
        mundo.registrar({"humedad_suelo_pct": 5})

    assert mundo.actualizaciones == []
    assert "planta" not in mundo.eventos


def test_si_postgres_no_responde_al_inicio_no_se_guarda_nada(monkeypatch):
    mundo = Mundo(monkeypatch)
    mundo.nodos.fallas[REGION] = NodoNoDisponible(REGION, "PostgreSQL")

    with pytest.raises(NodoNoDisponible):
        mundo.registrar({"humedad_suelo_pct": 5})

    assert mundo.repositorio.lecturas == []


def test_si_falla_la_actualizacion_de_la_planta_el_error_sube(mundo):
    mundo.falla_al_actualizar = NodoNoDisponible(REGION, "PostgreSQL")

    with pytest.raises(NodoNoDisponible):
        mundo.registrar({"humedad_suelo_pct": 5})

    # La lectura quedó en MongoDB: el reintento del sensor la completará.
    assert len(mundo.repositorio.lecturas) == 1


def test_ahora_por_defecto_es_la_hora_real(mundo):
    servicio = ServicioDeIngesta(mundo.nodos, mundo.repositorio, CREDENCIALES)
    antes = datetime.now(UTC)

    servicio.registrar(CREDENCIAL, {"humedad_suelo_pct": 30})

    momento = mundo.repositorio.lecturas[-1].timestamp
    assert antes <= momento <= datetime.now(UTC)
