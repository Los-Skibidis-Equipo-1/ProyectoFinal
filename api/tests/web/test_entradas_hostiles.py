"""Entradas hostiles (B11): inyección SQL y NoSQL.

Criterio del issue #31: «una entrada con $ne se rechaza». Se prueba cada
campo de texto de cada ruta con una batería de operadores de MongoDB
(``{"$ne": ""}``, ``{"$gt": ""}``, ``{"$where": ...}``…) y de textos de
inyección SQL clásicos.

Lo que se espera, por capas:

- **NoSQL:** un objeto o una lista donde va un texto, un número o un
  booleano nunca pasa los esquemas estrictos de pydantic: 422, y el
  servicio ni se entera.
- **SQL:** un texto con comillas o ``; DROP TABLE`` es texto válido (un
  apellido puede llevar un apóstrofo, como en «O'Brien»). Lo que lo hace
  inofensivo es que **nunca se pega a una consulta**: llega como parámetro.
  Eso lo vigila ``tests/datos/test_sql_revision.py`` y lo comprueba la base
  real en ``test_integracion_api.py``. Aquí se verifica que la capa web lo
  entrega al servicio sin tocarlo y que nada termina en 500.
"""

from uuid import UUID

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from plantas.seguridad.tokens import ServicioDeTokens  # noqa: E402
from plantas.web.aplicacion import Servicios, crear_app  # noqa: E402
from tests.fabricas import (  # noqa: E402
    hacer_cuidado,
    hacer_planta,
    hacer_usuario,
)
from tests.servicios.falsos import LLAVE_JWT, Falso  # noqa: E402

PLANTA = UUID(int=1)
OTRO = UUID(int=2)

OPERADORES_NOSQL = [
    {"$ne": ""},
    {"$ne": None},
    {"$gt": ""},
    {"$regex": ".*"},
    {"$where": "sleep(5000)"},
    {"$in": ["a", "b"]},
    {"$or": [{}]},
    ["$ne"],
    [{"$ne": ""}],
]

TEXTOS_SQL = [
    "' OR '1'='1",
    "'; DROP TABLE usuario; --",
    '" OR ""="',
    "admin'--",
    "1; SELECT pg_sleep(10)",
    "%' OR 1=1 --",
    "x' UNION SELECT password_hash FROM usuario --",
    "Robert'); DROP TABLE planta;--",
    "O'Brien",
]

# (método, ruta, cuerpo base, campos de texto del cuerpo, token requerido)
RUTAS = [
    (
        "POST",
        "/registro",
        {
            "nombre": "Ana",
            "apellidos": "López",
            "correo": "ana@example.com",
            "password": "una-contraseña-larga",
            "estado_id": 1,
        },
        ["nombre", "apellidos", "correo", "password", "estado_id"],
        None,
    ),
    (
        "POST",
        "/sesion",
        {"correo": "ana@example.com", "password": "una-contraseña-larga"},
        ["correo", "password"],
        None,
    ),
    (
        "POST",
        "/plantas",
        {
            "especie_id": 1,
            "apodo": "Fiona",
            "tipo_espacio": "casa",
            "ubicacion_descripcion": "Sala",
            "fecha_adquisicion": "2026-01-05",
        },
        [
            "especie_id",
            "apodo",
            "tipo_espacio",
            "ubicacion_descripcion",
            "fecha_adquisicion",
        ],
        "usuario",
    ),
    (
        "PATCH",
        f"/plantas/{PLANTA}/estatus",
        {"estatus": "regalada"},
        ["estatus"],
        "usuario",
    ),
    (
        "POST",
        f"/plantas/{PLANTA}/cuidados",
        {"tipo": "riego", "cantidad_ml": 200, "notas": "Con agua"},
        ["tipo", "cantidad_ml", "notas"],
        "usuario",
    ),
    (
        "PATCH",
        f"/admin/regiones/2/usuarios/{OTRO}",
        {"activo": True},
        ["activo"],
        "admin",
    ),
]

CASOS_DE_CAMPO = [
    pytest.param(m, r, base, campo, rol, id=f"{m} {r.split('/')[1]}.{campo}")
    for m, r, base, campos, rol in RUTAS
    for campo in campos
]


@pytest.fixture
def servicios():
    return Servicios(
        cuentas=Falso({"registrar": hacer_usuario()}),
        jardin=Falso(
            {
                "crear_planta": hacer_planta(),
                "cambiar_estatus": hacer_planta(),
                "registrar_cuidado": (UUID(int=7), hacer_cuidado()),
                "listar_alertas": [],
                "listar_cuidados": [],
            }
        ),
        administracion=Falso(),
        tokens=ServicioDeTokens(LLAVE_JWT),
    )


@pytest.fixture
def cliente(servicios):
    return TestClient(crear_app(servicios), raise_server_exceptions=False)


def con_token(servicios, rol):
    if rol is None:
        return {}
    usuario = hacer_usuario(region_id=2, rol=rol)
    return {"Authorization": f"Bearer {servicios.tokens.emitir(usuario)}"}


def hubo_llamadas(servicios):
    return [
        llamada
        for servicio in (
            servicios.cuentas,
            servicios.jardin,
            servicios.administracion,
        )
        for llamada in servicio.llamadas
        if llamada[0] != "exigir_admin"
    ]


@pytest.mark.parametrize("metodo, ruta, base, campo, rol", CASOS_DE_CAMPO)
def test_un_operador_nosql_en_cualquier_campo_es_422_y_no_llega_al_servicio(
    cliente, servicios, metodo, ruta, base, campo, rol
):
    encabezados = con_token(servicios, rol)
    for operador in OPERADORES_NOSQL:
        respuesta = cliente.request(
            metodo, ruta, json={**base, campo: operador}, headers=encabezados
        )

        assert respuesta.status_code == 422, (operador, respuesta.text)
        assert "$" not in respuesta.text
    assert hubo_llamadas(servicios) == []


@pytest.mark.parametrize("metodo, ruta, base, campo, rol", CASOS_DE_CAMPO)
def test_un_cuerpo_con_campos_de_mas_o_la_raiz_cambiada_es_422(
    cliente, servicios, metodo, ruta, base, campo, rol
):
    encabezados = con_token(servicios, rol)
    raros = [
        {**base, "$where": "1"},
        {**base, "$ne": ""},
        {**base, "__proto__": {"rol": "admin"}},
        {"$or": [base]},
        [base],
        "texto",
        7,
    ]
    for cuerpo in raros:
        respuesta = cliente.request(
            metodo, ruta, json=cuerpo, headers=encabezados
        )
        assert respuesta.status_code == 422, (cuerpo, respuesta.text)
    assert hubo_llamadas(servicios) == []


@pytest.mark.parametrize(
    "metodo, ruta, base, campo, rol",
    [c for c in CASOS_DE_CAMPO if c.values[3] in ("apodo", "nombre", "notas")],
)
def test_un_texto_de_inyeccion_sql_llega_tal_cual_como_dato(
    cliente, servicios, metodo, ruta, base, campo, rol
):
    encabezados = con_token(servicios, rol)
    for texto in TEXTOS_SQL:
        servicios.cuentas.llamadas.clear()
        servicios.jardin.llamadas.clear()
        respuesta = cliente.request(
            metodo, ruta, json={**base, campo: texto}, headers=encabezados
        )

        # Nunca un error del servidor; el texto se entrega sin cambios.
        assert respuesta.status_code < 500, (texto, respuesta.text)
        entregas = [
            valor
            for servicio in (servicios.cuentas, servicios.jardin)
            for _, args, kwargs in servicio.llamadas
            for valor in (*args, *kwargs.values())
        ]
        assert texto in entregas, texto


@pytest.mark.parametrize(
    "ruta",
    [
        "/plantas/' OR 1=1 --",
        "/plantas/1;DROP TABLE planta",
        "/plantas/%27%20OR%20%271%27=%271",
        f"/plantas/{PLANTA}%27",
        "/plantas/$ne",
        "/plantas/..%2f..%2fetc%2fpasswd",
        "/alertas/%27%20OR%201=1/atender",
        "/admin/regiones/1%20OR%201=1/usuarios",
        "/admin/regiones/2/usuarios/'--",
    ],
)
def test_ids_de_ruta_con_inyeccion_nunca_llegan_a_un_servicio(
    cliente, servicios, ruta
):
    for metodo in ("GET", "POST", "PATCH"):
        respuesta = cliente.request(
            metodo,
            ruta,
            json={"activo": True} if metodo == "PATCH" else None,
            headers=con_token(servicios, "admin"),
        )
        assert respuesta.status_code in (404, 405, 422), respuesta.text
    assert hubo_llamadas(servicios) == []


@pytest.mark.parametrize(
    "consulta",
    [
        "estado[$ne]=pendiente",
        "estado[$gt]=",
        "limite[$ne]=1",
        "limite=1;DROP TABLE alerta",
        "limite=1%20OR%201=1",
        "limite=-1",
        "estado=pendiente&estado=atendida",
    ],
)
def test_parametros_de_consulta_hostiles_no_producen_500(
    cliente, servicios, consulta
):
    encabezados = con_token(servicios, "usuario")

    alertas = cliente.get(f"/alertas?{consulta}", headers=encabezados)
    cuidados = cliente.get(
        f"/plantas/{PLANTA}/cuidados?{consulta}", headers=encabezados
    )

    assert alertas.status_code < 500 and cuidados.status_code < 500
    for respuesta in (alertas, cuidados):
        assert "$" not in respuesta.text


@pytest.mark.parametrize("texto", TEXTOS_SQL + ["$ne", "{'$ne': ''}"])
def test_un_token_con_inyeccion_es_un_401_comun(cliente, servicios, texto):
    respuesta = cliente.get(
        "/plantas", headers={"Authorization": f"Bearer {texto}"}
    )

    assert respuesta.status_code == 401
    assert hubo_llamadas(servicios) == []


def test_los_operadores_en_la_sesion_no_dejan_entrar_sin_contrasena(
    cliente, servicios
):
    """El ataque clásico contra MongoDB: la contraseña como ``{"$ne": ""}``."""
    respuesta = cliente.post(
        "/sesion",
        json={"correo": "ana@example.com", "password": {"$ne": ""}},
    )

    assert respuesta.status_code == 422
    assert servicios.cuentas.llamadas == []
