"""Pruebas de la bitácora de accesos (B13).

Lo que prometen: una línea JSON por petición; un intento fallido de sesión
queda registrado; y nunca aparece en la bitácora una contraseña, un token, un
correo ni nada que el cliente haya mandado en el cuerpo, la consulta o las
cabeceras. También que nadie puede falsificar una línea con un salto de línea.
"""

import json
import logging
import os
import stat
from uuid import UUID

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.excepciones import (  # noqa: E402
    ConfiguracionInvalida,
    CorreoYaRegistrado,
    CredencialesInvalidas,
)
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web import accesos  # noqa: E402
from plantas.web.aplicacion import (  # noqa: E402
    CUERPO_MAXIMO,
    Servicios,
    crear_app,
)
from tests.fabricas import PLANTA_ID, USUARIO_ID, hacer_usuario  # noqa: E402
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

CLAVE = "una-contraseña-larga"
CORREO = "ana@example.com"
HUELLA = "0123456789ab"


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


@pytest.fixture
def usuario():
    return hacer_usuario(region_id=3, usuario_id=USUARIO_ID, correo=CORREO)


@pytest.fixture
def cuentas(usuario):
    return Falso({"obtener_perfil": usuario, "huella_de_correo": HUELLA})


@pytest.fixture
def jardin():
    return Falso()


@pytest.fixture
def cliente(cuentas, jardin, tokens):
    app = crear_app(
        Servicios(
            cuentas=cuentas,
            jardin=jardin,
            administracion=Falso(),
            tokens=tokens,
        )
    )
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def lineas(caplog):
    """Las líneas de la bitácora ya leídas como JSON, más la lista de
    registros (para revisar el nivel)."""
    caplog.set_level(logging.INFO, logger=accesos.NOMBRE_DEL_REGISTRO)

    class Bitacora:
        @property
        def registros(self):
            return [
                r
                for r in caplog.records
                if r.name == accesos.NOMBRE_DEL_REGISTRO
            ]

        @property
        def datos(self):
            return [json.loads(r.getMessage()) for r in self.registros]

        @property
        def texto(self):
            return "\n".join(r.getMessage() for r in self.registros)

    return Bitacora()


@pytest.fixture
def cabeceras(tokens, usuario):
    return {"Authorization": f"Bearer {tokens.emitir(usuario)}"}


# --- lo básico ---------------------------------------------------------------


def test_cada_peticion_deja_una_linea_json_con_lo_esencial(cliente, lineas):
    cliente.get("/salud")

    (linea,) = lineas.datos
    assert linea["metodo"] == "GET"
    assert linea["ruta"] == "/salud"
    assert linea["estado"] == 200
    assert linea["resultado"] == "ok"
    assert linea["duracion_ms"] >= 0
    assert linea["momento"].endswith("+00:00")
    assert "evento" not in linea
    assert lineas.registros[0].levelno == logging.INFO


def test_el_id_de_la_peticion_va_en_la_bitacora_y_en_la_respuesta(
    cliente, lineas
):
    uno = cliente.get("/salud")
    dos = cliente.get("/salud")

    ids = [linea["id_peticion"] for linea in lineas.datos]
    assert ids == [
        uno.headers[accesos.CABECERA_DE_LA_PETICION],
        dos.headers[accesos.CABECERA_DE_LA_PETICION],
    ]
    assert ids[0] != ids[1]
    assert len(ids[0]) == 32


# --- el criterio del issue: un intento fallido queda registrado --------------


def test_un_inicio_de_sesion_fallido_queda_registrado(
    cliente, cuentas, lineas
):
    cuentas.respuestas["iniciar_sesion"] = CredencialesInvalidas()

    respuesta = cliente.post(
        "/sesion", json={"correo": CORREO, "password": CLAVE}
    )

    assert respuesta.status_code == 401
    (linea,) = lineas.datos
    assert linea["evento"] == "sesion_fallida"
    assert linea["estado"] == 401
    assert linea["resultado"] == "rechazado"
    assert linea["ruta"] == "/sesion"
    assert linea["huella_correo"] == HUELLA
    assert lineas.registros[0].levelno == logging.WARNING


def test_la_huella_se_anota_aunque_el_servicio_falle(cliente, cuentas, lineas):
    # La huella se calcula antes de intentar entrar, no después.
    cuentas.respuestas["iniciar_sesion"] = RuntimeError("se cayó")

    respuesta = cliente.post(
        "/sesion", json={"correo": CORREO, "password": CLAVE}
    )

    assert respuesta.status_code == 500
    (linea,) = lineas.datos
    assert linea["huella_correo"] == HUELLA
    assert linea["estado"] == 500
    assert lineas.registros[0].levelno == logging.ERROR


def test_un_inicio_de_sesion_correcto_se_anota_como_informacion(
    cliente, cuentas, usuario, lineas
):
    cuentas.respuestas["iniciar_sesion"] = ("token-falso", usuario)

    respuesta = cliente.post(
        "/sesion", json={"correo": CORREO, "password": CLAVE}
    )

    assert respuesta.status_code == 200
    (linea,) = lineas.datos
    assert linea["evento"] == "sesion_iniciada"
    assert lineas.registros[0].levelno == logging.INFO


def test_un_registro_repetido_se_anota_como_rechazado(
    cliente, cuentas, lineas
):
    cuentas.respuestas["registrar"] = CorreoYaRegistrado()

    cliente.post(
        "/registro",
        json={
            "nombre": "Ana",
            "apellidos": "Pérez",
            "correo": CORREO,
            "password": CLAVE,
            "estado_id": 1,
        },
    )

    (linea,) = lineas.datos
    assert linea["evento"] == "registro_rechazado"
    assert linea["estado"] == 409
    assert linea["huella_correo"] == HUELLA


def test_un_correo_invalido_no_deja_huella_pero_si_el_intento(
    cliente, cuentas, lineas
):
    cuentas.respuestas["huella_de_correo"] = None
    cuentas.respuestas["iniciar_sesion"] = CredencialesInvalidas()

    cliente.post("/sesion", json={"correo": "no-es-correo", "password": CLAVE})

    (linea,) = lineas.datos
    assert linea["evento"] == "sesion_fallida"
    assert "huella_correo" not in linea


def test_un_token_malo_se_anota_como_token_rechazado(cliente, lineas):
    cliente.get("/yo", headers={"Authorization": "Bearer no-es-un-token"})
    cliente.get("/yo")  # sin token

    eventos = [linea["evento"] for linea in lineas.datos]
    assert eventos == ["token_rechazado", "token_rechazado"]
    assert all(r.levelno == logging.WARNING for r in lineas.registros)
    assert all("usuario_id" not in linea for linea in lineas.datos)


def test_un_permiso_negado_se_anota_como_acceso_denegado(
    cliente, cabeceras, lineas
):
    # El token de prueba es de un usuario común: /admin le da 403.
    respuesta = cliente.get("/admin/regiones/3/usuarios", headers=cabeceras)

    assert respuesta.status_code == 403
    (linea,) = lineas.datos
    assert linea["evento"] == "acceso_denegado"
    assert linea["usuario_id"] == str(USUARIO_ID)
    assert lineas.registros[0].levelno == logging.WARNING


# --- quién hizo la petición --------------------------------------------------


def test_una_peticion_con_token_valido_anota_usuario_y_region(
    cliente, cabeceras, lineas
):
    cliente.get("/yo", headers=cabeceras)

    (linea,) = lineas.datos
    assert linea["usuario_id"] == str(USUARIO_ID)
    assert linea["region_id"] == 3
    assert "evento" not in linea


# --- lo que nunca debe aparecer ----------------------------------------------


def test_nunca_se_escribe_contrasena_token_correo_ni_consulta(
    cliente, cuentas, cabeceras, tokens, usuario, lineas
):
    token = cabeceras["Authorization"].split()[1]
    cuentas.respuestas["iniciar_sesion"] = CredencialesInvalidas()

    cliente.post(
        "/sesion",
        json={"correo": CORREO, "password": "SECRETO-123-abcdef"},
    )
    cliente.get("/yo", headers=cabeceras)
    cliente.get(
        "/plantas?token=VALOR-EN-LA-CONSULTA&otro=1", headers=cabeceras
    )
    cliente.get(
        "/yo",
        headers={"Authorization": "Bearer TOKEN-AJENO-INVENTADO"},
    )

    assert len(lineas.registros) == 4
    texto = lineas.texto
    for prohibido in (
        "SECRETO-123-abcdef",
        token,
        "TOKEN-AJENO-INVENTADO",
        "VALOR-EN-LA-CONSULTA",
        CORREO,
        "ana@",
        "Bearer",
        "authorization",
        "password",
    ):
        assert prohibido.lower() not in texto.lower(), prohibido


def test_se_anota_la_plantilla_de_la_ruta_y_no_los_valores(
    cliente, cabeceras, lineas
):
    cliente.get(f"/plantas/{PLANTA_ID}", headers=cabeceras)

    (linea,) = lineas.datos
    assert linea["ruta"] == "/plantas/{planta_id}"
    assert str(PLANTA_ID) not in lineas.texto


def test_los_campos_son_solo_los_esperados(cliente, cabeceras, lineas):
    cliente.get("/yo", headers=cabeceras)

    (linea,) = lineas.datos
    assert set(linea) <= {
        "momento", "id_peticion", "metodo", "ruta", "estado", "resultado",
        "duracion_ms", "cliente", "ruta_pedida", "evento", "usuario_id",
        "region_id", "huella_correo",
    }  # fmt: skip


# --- que nadie falsifique una línea ------------------------------------------


def test_un_salto_de_linea_en_la_ruta_no_crea_otra_linea(cliente, lineas):
    falsa = '{"evento":"sesion_iniciada","usuario_id":"x"}'

    respuesta = cliente.get(f"/salud%0a{falsa}%0d%0a")

    assert respuesta.status_code == 404
    (registro,) = lineas.registros
    mensaje = registro.getMessage()
    assert "\n" not in mensaje and "\r" not in mensaje
    linea = json.loads(mensaje)
    assert linea["ruta"] == "(sin ruta)"
    assert linea["estado"] == 404
    assert "evento" not in linea  # el texto inyectado es solo un texto


def test_una_ruta_inexistente_se_anota_recortada(cliente, lineas):
    cliente.get("/" + "a" * 5000)

    (linea,) = lineas.datos
    assert linea["ruta"] == "(sin ruta)"
    assert len(linea["ruta_pedida"]) == accesos.LARGO_DE_RUTA_PEDIDA


def test_caracteres_raros_quedan_escapados(cliente, lineas):
    cliente.get("/%E2%80%AE%00%1b%5b31m-no-existe")

    (registro,) = lineas.registros
    mensaje = registro.getMessage()
    assert mensaje.isascii()
    assert all(ord(c) >= 32 for c in mensaje)
    json.loads(mensaje)


# --- otros resultados --------------------------------------------------------


def test_un_error_inesperado_se_anota_como_500(
    cliente, jardin, cabeceras, lineas
):
    jardin.respuestas["listar_plantas"] = RuntimeError("falla")

    respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 500
    (linea,) = lineas.datos
    assert linea["estado"] == 500
    assert linea["resultado"] == "error"
    assert lineas.registros[0].levelno == logging.ERROR
    assert "falla" not in lineas.texto


def test_un_cuerpo_demasiado_grande_se_anota_como_advertencia(cliente, lineas):
    respuesta = cliente.post(
        "/sesion",
        content=b"x" * (CUERPO_MAXIMO + 1),
        headers={"Content-Type": "application/json"},
    )

    assert respuesta.status_code == 413
    (registro,) = lineas.registros
    assert registro.levelno == logging.WARNING
    assert json.loads(registro.getMessage())["estado"] == 413


def test_un_422_se_anota_como_informacion(cliente, lineas):
    respuesta = cliente.post("/sesion", json={"correo": 5})

    assert respuesta.status_code == 422
    (registro,) = lineas.registros
    assert registro.levelno == logging.INFO


def test_se_anota_la_direccion_del_par_que_se_conecto(cliente, lineas):
    cliente.get("/salud", headers={"X-Forwarded-For": "6.6.6.6"})

    (linea,) = lineas.datos
    # El cliente de pruebas se presenta como «testclient». Lo que dice
    # X-Forwarded-For lo puede inventar cualquiera y no se anota.
    assert linea["cliente"] == "testclient"
    assert "6.6.6.6" not in lineas.texto


# --- dónde se escribe --------------------------------------------------------


def nuestros_manejadores():
    """Los manejadores que puso ``configurar_bitacora`` (otras pruebas, o
    pytest, pueden haber puesto los suyos en el mismo registro)."""
    return [
        m
        for m in accesos.registro.handlers
        if getattr(m, "_de_la_bitacora", False)
    ]


@pytest.fixture
def limpiar_manejadores():
    yield
    accesos._quitar_nuestros_manejadores()
    accesos.registro.propagate = True


def test_sin_archivo_la_bitacora_sale_por_la_salida_de_errores(
    limpiar_manejadores,
):
    accesos.configurar_bitacora({})

    (manejador,) = nuestros_manejadores()
    assert type(manejador) is logging.StreamHandler
    assert accesos.registro.propagate is False


def test_configurar_dos_veces_no_duplica_las_lineas(
    limpiar_manejadores, tmp_path
):
    entorno = {accesos.VARIABLE_DEL_ARCHIVO: str(tmp_path / "a.log")}

    accesos.configurar_bitacora(entorno)
    accesos.configurar_bitacora(entorno)

    assert len(nuestros_manejadores()) == 1


def test_con_archivo_escribe_una_linea_por_peticion(
    limpiar_manejadores, tmp_path, cliente
):
    destino = tmp_path / "logs" / "accesos.log"  # la carpeta no existe aún
    accesos.configurar_bitacora({accesos.VARIABLE_DEL_ARCHIVO: str(destino)})

    cliente.get("/salud")
    cliente.get("/yo")
    for manejador in nuestros_manejadores():
        manejador.flush()

    escritas = destino.read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["estado"] for x in escritas] == [200, 401]


@pytest.mark.skipif(os.name == "nt", reason="Windows no usa permisos 600")
def test_el_archivo_se_crea_solo_para_el_dueno(limpiar_manejadores, tmp_path):
    destino = tmp_path / "accesos.log"

    accesos.configurar_bitacora({accesos.VARIABLE_DEL_ARCHIVO: str(destino)})
    accesos.registro.info("{}")
    for manejador in nuestros_manejadores():
        manejador.flush()

    assert stat.S_IMODE(destino.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="Windows no usa permisos 600")
def test_el_archivo_nuevo_tras_rotar_tambien_es_privado(
    limpiar_manejadores, tmp_path, monkeypatch
):
    monkeypatch.setattr(accesos, "BYTES_POR_ARCHIVO", 200)
    destino = tmp_path / "accesos.log"
    accesos.configurar_bitacora({accesos.VARIABLE_DEL_ARCHIVO: str(destino)})

    for i in range(10):
        accesos.registro.info("x" * 100 + str(i))
    for manejador in nuestros_manejadores():
        manejador.flush()

    archivos = sorted(tmp_path.glob("accesos.log*"))
    assert len(archivos) > 1
    assert {stat.S_IMODE(a.stat().st_mode) for a in archivos} == {0o600}


def test_la_rotacion_conserva_como_maximo_los_archivos_previstos(
    limpiar_manejadores, tmp_path, monkeypatch
):
    monkeypatch.setattr(accesos, "BYTES_POR_ARCHIVO", 200)
    monkeypatch.setattr(accesos, "ARCHIVOS_ANTERIORES", 2)
    destino = tmp_path / "accesos.log"
    accesos.configurar_bitacora({accesos.VARIABLE_DEL_ARCHIVO: str(destino)})

    for i in range(40):
        accesos.registro.info("x" * 100 + str(i))

    assert len(list(tmp_path.glob("accesos.log*"))) == 3  # actual + 2


def test_un_archivo_que_no_se_puede_abrir_impide_arrancar(
    limpiar_manejadores, tmp_path
):
    ocupado = tmp_path / "es-un-archivo"
    ocupado.write_text("x")

    with pytest.raises(ConfiguracionInvalida) as error:
        # Una carpeta no se puede crear dentro de un archivo.
        accesos.configurar_bitacora(
            {accesos.VARIABLE_DEL_ARCHIVO: str(ocupado / "dentro" / "a.log")}
        )

    assert accesos.VARIABLE_DEL_ARCHIVO in str(error.value)
    assert str(tmp_path) not in str(error.value)
    assert nuestros_manejadores() == []


def test_el_arranque_desde_el_entorno_configura_la_bitacora(monkeypatch):
    from plantas.web import principal

    llamadas = []
    monkeypatch.setattr(
        principal,
        "configurar_bitacora",
        lambda entorno: llamadas.append(entorno),
    )
    monkeypatch.setattr(
        principal,
        "servicios_desde_entorno",
        lambda: Servicios(
            cuentas=Falso(),
            jardin=Falso(),
            administracion=Falso(),
            tokens=ServicioDeTokens(LLAVE_JWT),
        ),
    )

    principal.crear_app_desde_entorno()

    assert llamadas == [os.environ]
    assert UUID(int=0)  # (solo para que el import de UUID no sobre)
