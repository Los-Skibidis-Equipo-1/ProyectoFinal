"""Pruebas de la API HTTP (B10) con servicios falsos.

Comprueban lo que la capa web promete: formas de respuesta, códigos HTTP,
que la región y el usuario salen del token, que los errores no repiten lo
que mandó el cliente y que una entrada con tipos raros u operadores tipo
NoSQL se rechaza antes de llegar a los servicios.
"""

import json
import logging
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import jwt
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.dominio.alerta import Alerta  # noqa: E402
from plantas.dominio.excepciones import (  # noqa: E402
    AlertaNoEncontrada,
    ConfiguracionInvalida,
    CorreoYaRegistrado,
    CredencialesInvalidas,
    DemasiadosIntentos,
    DirectorioNoDisponible,
    ErrorDeBaseDeDatos,
    ErrorDeValidacion,
    NodoNoDisponible,
    OpcionNoPermitida,
    PlantaInactiva,
    PlantaNoEncontrada,
)
from plantas.seguridad.cifrado import generar_llave  # noqa: E402
from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web.aplicacion import (  # noqa: E402
    CUERPO_MAXIMO,
    Servicios,
    crear_app,
    servicios_desde_entorno,
)
from tests.fabricas import (  # noqa: E402
    AHORA,
    PLANTA_ID,
    USUARIO_ID,
    hacer_cuidado,
    hacer_especie,
    hacer_planta,
    hacer_usuario,
)
from tests.servicios.falsos import (  # noqa: E402
    LLAVE_HMAC,
    LLAVE_JWT,
    Falso,
)

CLAVE = "una-contraseña-larga"


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


@pytest.fixture
def usuario():
    return hacer_usuario(
        region_id=3, usuario_id=USUARIO_ID, correo="ana@example.com"
    )


@pytest.fixture
def cuentas(usuario):
    return Falso({"obtener_perfil": usuario})


@pytest.fixture
def jardin():
    return Falso()


@pytest.fixture
def administracion():
    return Falso()


@pytest.fixture
def cliente(cuentas, jardin, administracion, tokens):
    app = crear_app(
        Servicios(
            cuentas=cuentas,
            jardin=jardin,
            administracion=administracion,
            tokens=tokens,
        )
    )
    # raise_server_exceptions=False: un error inesperado debe verse como lo
    # verá el cliente (500), no como excepción dentro de la prueba.
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def cabeceras(tokens, usuario):
    return {"Authorization": f"Bearer {tokens.emitir(usuario)}"}


# --- sistema -----------------------------------------------------------------


def test_salud_responde_sin_token_ni_base_de_datos(cliente):
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_toda_respuesta_lleva_las_cabeceras_de_seguridad(cliente):
    for respuesta in (cliente.get("/salud"), cliente.get("/plantas")):
        assert respuesta.headers["cache-control"] == "no-store"
        assert respuesta.headers["x-content-type-options"] == "nosniff"
        assert (
            respuesta.headers["cross-origin-resource-policy"] == "same-origin"
        )


# --- autenticación -----------------------------------------------------------

RUTAS_PRIVADAS = [
    ("GET", "/yo", None),
    ("GET", "/especies", None),
    ("GET", "/plantas", None),
    (
        "POST",
        "/plantas",
        {"especie_id": 1, "apodo": "a", "tipo_espacio": "casa"},
    ),
    ("GET", f"/plantas/{PLANTA_ID}", None),
    ("PATCH", f"/plantas/{PLANTA_ID}/estatus", {"estatus": "activa"}),
    ("POST", f"/plantas/{PLANTA_ID}/cuidados", {"tipo": "poda"}),
    ("GET", f"/plantas/{PLANTA_ID}/cuidados", None),
    ("GET", f"/plantas/{PLANTA_ID}/proximo-riego", None),
    ("GET", f"/plantas/{PLANTA_ID}/lecturas", None),
    ("GET", "/alertas", None),
    ("POST", f"/alertas/{UUID(int=1)}/atender", None),
]


def _llamar(cliente, metodo, ruta, cuerpo, cabeceras=None):
    return cliente.request(metodo, ruta, json=cuerpo, headers=cabeceras)


@pytest.mark.parametrize("metodo, ruta, cuerpo", RUTAS_PRIVADAS)
def test_sin_token_toda_ruta_privada_es_401(
    cliente, jardin, cuentas, metodo, ruta, cuerpo
):
    respuesta = _llamar(cliente, metodo, ruta, cuerpo)

    assert respuesta.status_code == 401
    assert respuesta.headers["www-authenticate"] == "Bearer"
    assert jardin.llamadas == [] and cuentas.llamadas == []


def _token_con(tokens, usuario, **cambios):
    ahora = datetime.now(UTC)
    datos = {
        "iss": "plantas-api",
        "sub": str(usuario.usuario_id),
        "iat": int(ahora.timestamp()),
        "exp": int((ahora + timedelta(hours=1)).timestamp()),
        "jti": str(UUID(int=3)),
        "reg": usuario.region_id,
        "rol": "usuario",
    }
    datos.update(cambios)
    return jwt.encode(datos, LLAVE_JWT, algorithm="HS256")


def test_un_token_malo_siempre_da_el_mismo_401(
    cliente, tokens, usuario, jardin
):
    vencido = tokens.emitir(usuario, ahora=AHORA - timedelta(days=30))
    otra_firma = jwt.encode(
        {"sub": "x"}, "otra-llave-de-32-caracteres-o-mas-xx", "HS256"
    )
    sin_firma = jwt.encode({"sub": "x"}, None, algorithm="none")
    candidatos = [
        "",
        "basura",
        vencido,
        otra_firma,
        sin_firma,
        _token_con(tokens, usuario, rol="superadmin"),
        _token_con(tokens, usuario, iss="otro"),
        "a" * 5000,
    ]
    cuerpos = set()
    for token in candidatos:
        respuesta = cliente.get(
            "/plantas", headers={"Authorization": f"Bearer {token}"}
        )
        assert respuesta.status_code == 401, token[:20]
        cuerpos.add(respuesta.text)
    assert len(cuerpos) == 1
    assert jardin.llamadas == []


@pytest.mark.parametrize(
    "valor", ["Basic abc", "Bearer", "token-sin-esquema", "Bearer  "]
)
def test_una_cabecera_authorization_mal_formada_es_401(cliente, valor):
    respuesta = cliente.get("/plantas", headers={"Authorization": valor})
    assert respuesta.status_code == 401


# --- cuentas -----------------------------------------------------------------

REGISTRO = {
    "nombre": "Ana",
    "apellidos": "López",
    "correo": "Ana@Example.com",
    "password": CLAVE,
    "estado_id": 1,
}


def test_registro_crea_la_cuenta_y_no_devuelve_secretos(
    cliente, cuentas, usuario
):
    cuentas.respuestas["registrar"] = usuario

    respuesta = cliente.post("/registro", json=REGISTRO)

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["usuario_id"] == str(USUARIO_ID)
    assert cuerpo["region_id"] == 3
    assert set(cuerpo) == {
        "usuario_id",
        "region_id",
        "nombre",
        "apellidos",
        "correo",
        "estado_id",
        "rol",
    }
    assert CLAVE not in respuesta.text
    assert usuario.password_hash not in respuesta.text
    assert cuentas.ultima("registrar")[2] == {
        "nombre": "Ana",
        "apellidos": "López",
        "correo": "Ana@Example.com",
        "password": CLAVE,
        "estado_id": 1,
    }


def test_registro_con_correo_repetido_es_409(cliente, cuentas):
    cuentas.respuestas["registrar"] = CorreoYaRegistrado()

    respuesta = cliente.post("/registro", json=REGISTRO)

    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "detalle": "Ese correo ya está registrado",
        "campo": None,
    }


@pytest.mark.parametrize(
    "falla", [DirectorioNoDisponible(), NodoNoDisponible(2, "PostgreSQL")]
)
def test_si_un_nodo_no_responde_es_503_y_se_puede_reintentar(
    cliente, cuentas, falla
):
    cuentas.respuestas["registrar"] = falla

    respuesta = cliente.post("/registro", json=REGISTRO)

    assert respuesta.status_code == 503
    assert respuesta.headers["retry-after"] == "5"
    assert str(falla) not in respuesta.text or str(falla) == ""


def test_inicio_de_sesion_regresa_token_y_usuario(
    cliente, cuentas, usuario, tokens
):
    cuentas.respuestas["iniciar_sesion"] = ("el-token", usuario)

    respuesta = cliente.post(
        "/sesion", json={"correo": " ANA@example.com ", "password": CLAVE}
    )

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["token"] == "el-token"
    assert cuerpo["tipo"] == "bearer"
    assert cuerpo["usuario"]["correo"] == "ana@example.com"
    assert "password_hash" not in respuesta.text
    # El correo viaja tal cual: normalizarlo es trabajo del servicio.
    assert cuentas.ultima("iniciar_sesion")[1] == (" ANA@example.com ", CLAVE)


def test_credenciales_malas_son_401_con_texto_generico(cliente, cuentas):
    cuentas.respuestas["iniciar_sesion"] = CredencialesInvalidas()

    respuesta = cliente.post(
        "/sesion", json={"correo": "ana@example.com", "password": CLAVE}
    )

    assert respuesta.status_code == 401
    assert respuesta.headers["www-authenticate"] == "Bearer"
    assert "ana@example.com" not in respuesta.text
    assert CLAVE not in respuesta.text


def test_demasiados_intentos_son_429_con_retry_after(cliente, cuentas):
    cuentas.respuestas["iniciar_sesion"] = DemasiadosIntentos(120)

    respuesta = cliente.post(
        "/sesion", json={"correo": "ana@example.com", "password": CLAVE}
    )

    assert respuesta.status_code == 429
    assert respuesta.headers["retry-after"] == "120"
    assert "www-authenticate" not in respuesta.headers
    assert "ana@example.com" not in respuesta.text
    assert CLAVE not in respuesta.text


def test_mi_perfil_se_lee_con_la_region_y_el_usuario_del_token(
    cliente, cuentas, cabeceras
):
    respuesta = cliente.get("/yo", headers=cabeceras)

    assert respuesta.status_code == 200
    assert respuesta.json()["usuario_id"] == str(USUARIO_ID)
    assert cuentas.ultima("obtener_perfil")[1] == (3, USUARIO_ID)


def test_si_la_cuenta_ya_no_existe_mi_perfil_es_401(
    cliente, cuentas, cabeceras
):
    cuentas.respuestas["obtener_perfil"] = CredencialesInvalidas()
    assert cliente.get("/yo", headers=cabeceras).status_code == 401


# --- entradas inválidas ------------------------------------------------------


def test_un_422_no_repite_la_contrasena_ni_nada_de_lo_enviado(cliente):
    secreto = "ContraseñaSecreta#2026"
    cuerpo = {**REGISTRO, "password": secreto, "estado_id": "uno"}

    respuesta = cliente.post("/registro", json=cuerpo)

    assert respuesta.status_code == 422
    assert secreto not in respuesta.text
    assert "uno" not in respuesta.text.replace("campo", "")
    assert respuesta.json()["errores"] == [
        {"campo": "estado_id", "tipo": "int_type"}
    ]


def test_un_error_de_validacion_del_dominio_no_repite_lo_recibido(
    cliente, jardin, cabeceras
):
    jardin.respuestas["crear_planta"] = OpcionNoPermitida(
        "tipo de espacio debe ser una de casa (recibido: 'secreto-xyz')",
        "tipo de espacio",
    )

    respuesta = cliente.post(
        "/plantas",
        json={"especie_id": 1, "apodo": "a", "tipo_espacio": "secreto-xyz"},
        headers=cabeceras,
    )

    assert respuesta.status_code == 422
    assert "secreto-xyz" not in respuesta.text
    assert respuesta.json() == {
        "detalle": "tipo de espacio debe ser una de casa",
        "campo": "tipo de espacio",
    }


@pytest.mark.parametrize(
    "cambio",
    [
        {"correo": {"$ne": ""}},
        {"password": {"$gt": ""}},
        {"nombre": ["a"]},
        {"estado_id": {"$in": [1, 2]}},
        {"estado_id": "1"},
        {"estado_id": 1.5},
        {"estado_id": True},
        {"estado_id": None},
        {"nombre": 123},
        {"correo": None},
        {"rol": "admin"},
        {"usuario_id": str(UUID(int=9))},
        {"region_id": 1},
    ],
)
def test_registro_rechaza_tipos_raros_operadores_y_campos_de_mas(
    cliente, cuentas, cambio
):
    respuesta = cliente.post("/registro", json={**REGISTRO, **cambio})

    assert respuesta.status_code == 422
    assert cuentas.llamadas == []


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"correo": {"$ne": None}, "password": {"$ne": None}},
        {"correo": "a@b.co"},
        {"password": CLAVE},
        {},
        {"correo": "a@b.co", "password": CLAVE, "extra": 1},
        [],
        "texto",
        None,
    ],
)
def test_sesion_rechaza_operadores_y_formas_raras(cliente, cuentas, cuerpo):
    respuesta = cliente.post("/sesion", json=cuerpo)

    assert respuesta.status_code == 422
    assert cuentas.llamadas == []


def test_un_json_roto_es_422_sin_repetir_el_cuerpo(cliente):
    respuesta = cliente.post(
        "/sesion",
        content='{"correo": "a@b.co", "password": "SecretoRoto',
        headers={"Content-Type": "application/json"},
    )

    assert respuesta.status_code == 422
    assert "SecretoRoto" not in respuesta.text


def test_los_textos_muy_largos_se_rechazan_sin_llegar_al_servicio(
    cliente, cuentas
):
    respuesta = cliente.post(
        "/registro", json={**REGISTRO, "password": "x" * 129}
    )
    assert respuesta.status_code == 422
    assert cuentas.llamadas == []


@pytest.mark.parametrize(
    "ruta",
    [
        "/plantas/no-es-uuid",
        "/plantas/123",
        "/plantas/{'$ne':1}",
        f"/plantas/{PLANTA_ID}/cuidados?limite=0",
        f"/plantas/{PLANTA_ID}/cuidados?limite=201",
        f"/plantas/{PLANTA_ID}/cuidados?limite=abc",
        "/alertas?estado=" + "x" * 31,
    ],
)
def test_ids_y_parametros_de_ruta_mal_formados_son_422(
    cliente, jardin, cabeceras, ruta
):
    respuesta = cliente.get(ruta, headers=cabeceras)

    assert respuesta.status_code == 422
    assert jardin.llamadas == []


# --- catálogo y plantas ------------------------------------------------------


def test_especies(cliente, jardin, cabeceras):
    jardin.respuestas["listar_especies"] = [hacer_especie()]

    respuesta = cliente.get("/especies", headers=cabeceras)

    assert respuesta.status_code == 200
    assert respuesta.json()[0]["nombre_comun"] == "Helecho"
    assert jardin.ultima("listar_especies")[1] == (3, USUARIO_ID)


def test_mis_plantas_pide_solo_las_de_la_persona_del_token(
    cliente, jardin, cabeceras
):
    jardin.respuestas["listar_plantas"] = [hacer_planta()]

    respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 200
    assert respuesta.json()[0]["apodo"] == "Fiona"
    assert jardin.ultima("listar_plantas")[1] == (3, USUARIO_ID)


def test_la_region_y_el_usuario_no_se_pueden_pedir_por_la_ruta_o_el_cuerpo(
    cliente, jardin, cabeceras
):
    jardin.respuestas["crear_planta"] = hacer_planta()

    respuesta = cliente.post(
        "/plantas",
        json={
            "especie_id": 1,
            "apodo": "Fiona",
            "tipo_espacio": "casa",
            "usuario_id": str(UUID(int=77)),
        },
        headers=cabeceras,
    )

    assert respuesta.status_code == 422
    assert jardin.llamadas == []


def test_crear_una_planta(cliente, jardin, cabeceras):
    jardin.respuestas["crear_planta"] = hacer_planta()

    respuesta = cliente.post(
        "/plantas",
        json={
            "especie_id": 1,
            "apodo": "Fiona",
            "tipo_espacio": "casa",
            "ubicacion_descripcion": "Sala",
            "fecha_adquisicion": "2026-01-05",
        },
        headers=cabeceras,
    )

    assert respuesta.status_code == 201
    assert respuesta.json()["planta_id"] == str(PLANTA_ID)
    argumentos = jardin.ultima("crear_planta")
    assert argumentos[1] == (3, USUARIO_ID)
    assert argumentos[2]["fecha_adquisicion"] == date(2026, 1, 5)
    assert argumentos[2]["ubicacion_descripcion"] == "Sala"


@pytest.mark.parametrize(
    "fecha", ["ayer", "2026-13-45", 20260105, "05/01/2026"]
)
def test_una_fecha_que_no_es_fecha_es_422(cliente, jardin, cabeceras, fecha):
    respuesta = cliente.post(
        "/plantas",
        json={
            "especie_id": 1,
            "apodo": "Fiona",
            "tipo_espacio": "casa",
            "fecha_adquisicion": fecha,
        },
        headers=cabeceras,
    )
    assert respuesta.status_code == 422
    assert jardin.llamadas == []


def test_una_planta(cliente, jardin, cabeceras):
    jardin.respuestas["obtener_planta"] = hacer_planta()

    respuesta = cliente.get(f"/plantas/{PLANTA_ID}", headers=cabeceras)

    assert respuesta.status_code == 200
    assert jardin.ultima("obtener_planta")[1] == (3, USUARIO_ID, PLANTA_ID)


def test_una_planta_ajena_es_404_y_no_repite_su_id(cliente, jardin, cabeceras):
    jardin.respuestas["obtener_planta"] = PlantaNoEncontrada(PLANTA_ID, 3)

    respuesta = cliente.get(f"/plantas/{PLANTA_ID}", headers=cabeceras)

    assert respuesta.status_code == 404
    assert str(PLANTA_ID) not in respuesta.text


def test_cambiar_el_estatus(cliente, jardin, cabeceras):
    jardin.respuestas["cambiar_estatus"] = hacer_planta(estatus="regalada")

    respuesta = cliente.patch(
        f"/plantas/{PLANTA_ID}/estatus",
        json={"estatus": "regalada"},
        headers=cabeceras,
    )

    assert respuesta.status_code == 200
    assert jardin.ultima("cambiar_estatus")[1] == (
        3,
        USUARIO_ID,
        PLANTA_ID,
        "regalada",
    )


# --- cuidados ----------------------------------------------------------------


def test_anotar_un_riego(cliente, jardin, cabeceras):
    cuidado = hacer_cuidado(tipo="riego", cantidad_ml=300)
    jardin.respuestas["registrar_cuidado"] = (UUID(int=42), cuidado)

    respuesta = cliente.post(
        f"/plantas/{PLANTA_ID}/cuidados",
        json={"tipo": "riego", "cantidad_ml": 300, "notas": "Agua reposada"},
        headers=cabeceras,
    )

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert cuerpo["cuidado_id"] == str(UUID(int=42))
    assert cuerpo["planta_id"] == str(PLANTA_ID)
    assert cuerpo["tipo"] == "riego"
    argumentos = jardin.ultima("registrar_cuidado")
    assert argumentos[1] == (3, USUARIO_ID, PLANTA_ID)
    assert argumentos[2]["cantidad_ml"] == 300


def test_anotar_un_cuidado_en_una_planta_inactiva_es_409(
    cliente, jardin, cabeceras
):
    jardin.respuestas["registrar_cuidado"] = PlantaInactiva(
        PLANTA_ID, "fallecida"
    )

    respuesta = cliente.post(
        f"/plantas/{PLANTA_ID}/cuidados",
        json={"tipo": "poda"},
        headers=cabeceras,
    )

    assert respuesta.status_code == 409


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"tipo": "riego", "cantidad_ml": "300"},
        {"tipo": {"$ne": ""}},
        {"tipo": "riego", "fecha_hora": "mañana"},
        {"tipo": "riego", "extra": 1},
    ],
)
def test_un_cuidado_mal_formado_es_422(cliente, jardin, cabeceras, cuerpo):
    respuesta = cliente.post(
        f"/plantas/{PLANTA_ID}/cuidados", json=cuerpo, headers=cabeceras
    )
    assert respuesta.status_code == 422
    assert jardin.llamadas == []


def test_historial_de_cuidados(cliente, jardin, cabeceras):
    jardin.respuestas["listar_cuidados"] = [hacer_cuidado()]

    respuesta = cliente.get(
        f"/plantas/{PLANTA_ID}/cuidados?limite=5", headers=cabeceras
    )

    assert respuesta.status_code == 200
    assert respuesta.json()[0]["tipo"] == "poda"
    assert jardin.ultima("listar_cuidados")[1] == (
        3,
        USUARIO_ID,
        PLANTA_ID,
        5,
    )


def test_proximo_riego(cliente, jardin, cabeceras):
    cuando = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
    jardin.respuestas["proximo_riego"] = cuando

    respuesta = cliente.get(
        f"/plantas/{PLANTA_ID}/proximo-riego", headers=cabeceras
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "planta_id": str(PLANTA_ID),
        "proximo_riego": "2026-12-03T09:00:00Z",
    }


def test_proximo_riego_puede_no_existir(cliente, jardin, cabeceras):
    jardin.respuestas["proximo_riego"] = None

    respuesta = cliente.get(
        f"/plantas/{PLANTA_ID}/proximo-riego", headers=cabeceras
    )

    assert respuesta.json()["proximo_riego"] is None


# --- alertas -----------------------------------------------------------------


def test_alertas_con_filtro(cliente, jardin, cabeceras):
    jardin.respuestas["listar_alertas"] = [
        Alerta(
            region_id=3,
            alerta_id=UUID(int=8),
            planta_id=PLANTA_ID,
            tipo="humedad_baja",
            mensaje="Tiene sed",
            fecha_generada=AHORA,
            estado="pendiente",
        )
    ]

    respuesta = cliente.get("/alertas?estado=pendiente", headers=cabeceras)

    assert respuesta.status_code == 200
    assert respuesta.json()[0]["mensaje"] == "Tiene sed"
    argumentos = jardin.ultima("listar_alertas")
    assert argumentos[1] == (3, USUARIO_ID)
    assert argumentos[2] == {"estado": "pendiente"}


def test_atender_una_alerta_regresa_204_sin_cuerpo(cliente, jardin, cabeceras):
    respuesta = cliente.post(
        f"/alertas/{UUID(int=8)}/atender", headers=cabeceras
    )

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert jardin.ultima("atender_alerta")[1] == (3, USUARIO_ID, UUID(int=8))


def test_una_alerta_ajena_o_ya_atendida_es_404(cliente, jardin, cabeceras):
    jardin.respuestas["atender_alerta"] = AlertaNoEncontrada()

    respuesta = cliente.post(
        f"/alertas/{UUID(int=8)}/atender", headers=cabeceras
    )

    assert respuesta.status_code == 404


# --- errores inesperados -----------------------------------------------------


def test_un_error_de_base_de_datos_es_500_sin_detalles(
    cliente, jardin, cabeceras, caplog
):
    jardin.respuestas["listar_plantas"] = ErrorDeBaseDeDatos("42P01")

    with caplog.at_level(logging.ERROR):
        respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 500
    assert respuesta.json() == {"detalle": "Error interno", "campo": None}
    assert "42P01" not in respuesta.text
    assert "ErrorDeBaseDeDatos" in caplog.text


def test_un_error_de_configuracion_es_500_sin_detalles(
    cliente, jardin, cabeceras
):
    jardin.respuestas["listar_plantas"] = ConfiguracionInvalida(
        "JWT_SECRET", "falta la llave"
    )

    respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 500
    assert "JWT_SECRET" not in respuesta.text


def test_una_excepcion_cualquiera_es_500_y_no_filtra_el_mensaje(
    cliente, jardin, cabeceras, caplog
):
    jardin.respuestas["listar_plantas"] = RuntimeError("clave=abc123")

    with caplog.at_level(logging.ERROR):
        respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 500
    assert "abc123" not in respuesta.text
    assert "abc123" not in caplog.text


def test_un_error_de_validacion_sin_campo_responde_con_campo_nulo(
    cliente, jardin, cabeceras
):
    jardin.respuestas["listar_plantas"] = ErrorDeValidacion("Algo falló")

    respuesta = cliente.get("/plantas", headers=cabeceras)

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detalle": "Algo falló", "campo": None}


# --- arranque y documentación ------------------------------------------------


ENTORNO = {
    "JWT_SECRET": LLAVE_JWT,
    "CORREO_HMAC_KEY": LLAVE_HMAC,
    "API_NODO_CENTRO_HOST": "localhost",
    "ESCRITOR_GLOBALES": "centro",
}


def test_los_servicios_reales_salen_del_entorno():
    servicios = servicios_desde_entorno(ENTORNO)

    assert LLAVE_JWT not in repr(servicios)
    assert LLAVE_HMAC not in repr(servicios)
    assert servicios.tokens.duracion == timedelta(days=7)


@pytest.mark.parametrize("variable", ["JWT_SECRET", "CORREO_HMAC_KEY"])
def test_si_falta_una_llave_la_api_ni_arranca(variable):
    entorno = {k: v for k, v in ENTORNO.items() if k != variable}

    with pytest.raises(ConfiguracionInvalida) as error:
        servicios_desde_entorno(entorno)

    assert variable in str(error.value)


@pytest.mark.parametrize("variable", ["JWT_SECRET", "CORREO_HMAC_KEY"])
def test_una_llave_de_ejemplo_o_corta_no_se_acepta(variable):
    for valor in ("cambiar-esto-por-algo-largo-y-aleatorio-123", "corta"):
        with pytest.raises(ConfiguracionInvalida):
            servicios_desde_entorno({**ENTORNO, variable: valor})


def test_sin_llave_de_cifrado_la_api_arranca_pero_no_guarda_notas(caplog):
    with caplog.at_level("WARNING"):
        servicios = servicios_desde_entorno(ENTORNO)

    assert servicios.jardin._cifrador is None
    assert "CIFRADO_LLAVE no está definida" in caplog.text


def test_con_llave_de_cifrado_la_api_cifra_las_notas():
    llave = generar_llave()

    servicios = servicios_desde_entorno({**ENTORNO, "CIFRADO_LLAVE": llave})

    assert servicios.jardin._cifrador is not None
    assert llave not in repr(servicios)


@pytest.mark.parametrize(
    "llave", ["corta", "!!!no-es-base64!!!", LLAVE_JWT, LLAVE_HMAC]
)
def test_una_llave_de_cifrado_mala_hace_que_la_api_ni_arranque(llave):
    with pytest.raises(ConfiguracionInvalida) as error:
        servicios_desde_entorno({**ENTORNO, "CIFRADO_LLAVE": llave})

    assert "CIFRADO_LLAVE" in str(error.value)
    assert llave not in str(error.value)


def test_la_llave_de_cifrado_no_puede_ser_la_del_jwt():
    # Una llave de 32 bytes válida pero repetida en JWT_SECRET.
    llave = generar_llave()

    with pytest.raises(ConfiguracionInvalida) as error:
        servicios_desde_entorno(
            {**ENTORNO, "CIFRADO_LLAVE": llave, "JWT_SECRET": llave}
        )

    assert "distinta" in str(error.value)


def test_openapi_describe_todas_las_rutas_y_el_esquema_bearer(cliente):
    documento = cliente.get("/openapi.json").json()

    rutas = {
        (metodo.upper(), ruta)
        for ruta, definicion in documento["paths"].items()
        for metodo in definicion
    }
    for metodo, ruta, _ in RUTAS_PRIVADAS:
        generica = ruta.replace(str(PLANTA_ID), "{planta_id}").replace(
            str(UUID(int=1)), "{alerta_id}"
        )
        assert (metodo, generica) in rutas
    assert ("POST", "/registro") in rutas
    assert ("POST", "/sesion") in rutas
    assert "HTTPBearer" in json.dumps(documento["components"])


def test_el_documento_openapi_no_trae_secretos(cliente):
    texto = cliente.get("/openapi.json").text
    for secreto in (LLAVE_JWT, LLAVE_HMAC, "password_hash", "correo_hmac"):
        assert secreto not in texto


def test_el_arranque_con_uvicorn_arma_la_app_con_el_entorno(monkeypatch):
    from plantas.web.principal import crear_app_desde_entorno

    for nombre, valor in ENTORNO.items():
        monkeypatch.setenv(nombre, valor)

    cliente = TestClient(crear_app_desde_entorno())

    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_el_arranque_sin_llaves_falla_de_inmediato(monkeypatch):
    from plantas.web.principal import crear_app_desde_entorno

    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ConfiguracionInvalida):
        crear_app_desde_entorno()


# --- tamaño del cuerpo -------------------------------------------------------


def test_un_cuerpo_mayor_al_tope_es_413_y_no_llega_al_servicio(
    cliente, cuentas
):
    respuesta = cliente.post(
        "/sesion",
        content=b"x" * (CUERPO_MAXIMO + 1),
        headers={"Content-Type": "application/json"},
    )

    assert respuesta.status_code == 413
    assert respuesta.json() == {
        "detalle": "El cuerpo de la petición es demasiado grande",
        "campo": None,
    }
    assert respuesta.headers["cache-control"] == "no-store"
    assert cuentas.llamadas == []


def test_un_cuerpo_justo_en_el_tope_si_se_lee(cliente, cuentas):
    respuesta = cliente.post(
        "/sesion",
        content=b"x" * CUERPO_MAXIMO,
        headers={"Content-Type": "application/json"},
    )

    # Pasó el límite de tamaño; lo para el JSON inválido, no el tamaño.
    assert respuesta.status_code == 422
    assert cuentas.llamadas == []


@pytest.mark.parametrize("valor", ["abc", "-5", "1e9", "12 34", "0x10"])
def test_un_content_length_raro_es_413(cliente, valor):
    respuesta = cliente.post(
        "/sesion",
        content=b"{}",
        headers={"Content-Type": "application/json", "Content-Length": valor},
    )

    assert respuesta.status_code == 413
