"""Pruebas de registro e inicio de sesión (plantas.servicios.cuentas).

Los nodos y el repositorio son falsos: aquí se comprueba el **orden** de los
pasos y qué se compensa cuando algo falla. Que la base de datos haga lo que
se espera lo comprueban las pruebas de integración de ``tests/web``.
"""

import logging
from uuid import UUID

import pytest

from plantas.dominio.excepciones import (
    CorreoYaRegistrado,
    CredencialesInvalidas,
    DemasiadosIntentos,
    DirectorioNoDisponible,
    ErrorDeBaseDeDatos,
    ErrorDeValidacion,
    NodoNoDisponible,
)
from plantas.seguridad.contrasenas import (
    hashear_contrasena,
    verificar_contrasena,
)
from plantas.seguridad.correo import CalculadoraDeHmac
from plantas.seguridad.limitador import LimitadorDeIntentos
from plantas.seguridad.tokens import ServicioDeTokens
from plantas.servicios import cuentas as modulo
from plantas.servicios.cuentas import ServicioDeCuentas
from tests.fabricas import hacer_usuario
from tests.servicios.falsos import LLAVE_HMAC, LLAVE_JWT, NodosFalsos

CLAVE = "una-contraseña-larga"


class Repositorio:
    """Reemplaza las funciones del repositorio que usa el servicio."""

    def __init__(self, monkeypatch, *, region=1, ubicacion=None, usuario=None):
        self.llamadas = []
        self.region = region
        self.ubicacion = ubicacion
        self.usuario = usuario
        self.falla = {}
        for nombre in (
            "region_del_estado",
            "reservar_correo",
            "insertar_usuario",
            "liberar_correo",
            "ubicar_usuario",
            "obtener_usuario",
        ):
            monkeypatch.setattr(modulo, nombre, self._hacer(nombre))

    def _hacer(self, nombre):
        def funcion(cursor, *args):
            self.llamadas.append((nombre, args))
            if nombre in self.falla:
                raise self.falla[nombre]
            if nombre == "region_del_estado":
                return self.region
            if nombre == "ubicar_usuario":
                return self.ubicacion
            if nombre == "obtener_usuario":
                return self.usuario
            return None

        return funcion

    def nombres(self):
        return [nombre for nombre, _ in self.llamadas]


@pytest.fixture
def calculadora():
    return CalculadoraDeHmac(LLAVE_HMAC)


@pytest.fixture
def tokens():
    return ServicioDeTokens(LLAVE_JWT)


def hacer_servicio(nodos, calculadora, tokens):
    return ServicioDeCuentas(nodos, calculadora, tokens)


def registrar(servicio, **cambios):
    datos = {
        "nombre": "Ana",
        "apellidos": "López Pérez",
        "correo": "Ana@Example.com",
        "password": CLAVE,
        "estado_id": 1,
    }
    datos.update(cambios)
    return servicio.registrar(**datos)


# --- registro ---------------------------------------------------------


def test_registrar_reserva_el_correo_y_luego_crea_al_usuario(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch, region=3)
    nodos = NodosFalsos(escritor=2)
    servicio = hacer_servicio(nodos, calculadora, tokens)

    usuario = registrar(servicio)

    assert repo.nombres() == [
        "region_del_estado",
        "reservar_correo",
        "insertar_usuario",
    ]
    assert usuario.region_id == 3
    assert usuario.correo == "ana@example.com"
    # La región se averigua en el escritor, la reserva va ahí y el usuario
    # a su propia región.
    regiones = [region for region, _ in nodos.abiertas]
    assert regiones == [2, 2, 3]


def test_la_reserva_usa_el_hmac_del_correo_normalizado(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    usuario = registrar(servicio, correo="  ANA@Example.COM ")

    reserva = dict(repo.llamadas)["reservar_correo"]
    assert reserva[0] == calculadora.calcular("ana@example.com")
    assert reserva[1:] == (usuario.region_id, usuario.usuario_id)
    assert "ana@example.com" not in str(reserva[0])


def test_la_reserva_espera_la_confirmacion_con_plazo(
    monkeypatch, calculadora, tokens
):
    Repositorio(monkeypatch)
    nodos = NodosFalsos()
    registrar(hacer_servicio(nodos, calculadora, tokens))

    (_, lectura), (_, reserva), (_, alta) = nodos.abiertas
    assert lectura["solo_lectura"] is True
    assert reserva["plazo_commit"] == modulo.PLAZO_COMMIT_DIRECTORIO
    assert "plazo_commit" not in alta
    assert alta["usuario_id"] == reserva["usuario_id"]


def test_se_guarda_el_hash_de_la_contrasena_no_la_contrasena(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch)
    registrar(hacer_servicio(NodosFalsos(), calculadora, tokens))

    guardado = dict(repo.llamadas)["insertar_usuario"][0]
    assert guardado.password_hash != CLAVE
    assert CLAVE not in repr(guardado)
    assert verificar_contrasena(CLAVE, guardado.password_hash)


@pytest.mark.parametrize(
    "cambios",
    [
        {"password": "corta"},
        {"password": "        "},
        {"correo": "esto-no-es-un-correo"},
        {"correo": ""},
        {"estado_id": 0},
        {"estado_id": 33},
        {"estado_id": True},
        {"nombre": "   "},
        {"apellidos": ""},
    ],
)
def test_un_dato_invalido_no_reserva_nada(
    monkeypatch, calculadora, tokens, cambios
):
    repo = Repositorio(monkeypatch)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(ErrorDeValidacion):
        registrar(servicio, **cambios)

    assert "reservar_correo" not in repo.nombres()
    assert "insertar_usuario" not in repo.nombres()


def test_un_estado_que_no_existe_no_reserva_nada(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch, region=None)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(ErrorDeValidacion) as error:
        registrar(servicio)

    assert error.value.campo == "estado_id"
    assert repo.nombres() == ["region_del_estado"]


def test_si_el_correo_ya_estaba_no_se_borra_nada(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch)
    repo.falla["reservar_correo"] = CorreoYaRegistrado()
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(CorreoYaRegistrado):
        registrar(servicio)

    assert repo.nombres() == ["region_del_estado", "reservar_correo"]


def test_si_falla_el_alta_se_libera_la_reserva(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch)
    repo.falla["insertar_usuario"] = ErrorDeBaseDeDatos("08006")
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(ErrorDeBaseDeDatos):
        registrar(servicio)

    assert repo.nombres()[-1] == "liberar_correo"
    reservada = dict(repo.llamadas)["reservar_correo"]
    liberada = dict(repo.llamadas)["liberar_correo"]
    assert liberada == (reservada[0], reservada[2])


def test_si_el_nodo_del_usuario_no_responde_se_libera_la_reserva(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch, region=3)
    nodos = NodosFalsos(escritor=2, fallas={3: NodoNoDisponible(3, "x")})
    servicio = hacer_servicio(nodos, calculadora, tokens)

    with pytest.raises(NodoNoDisponible):
        registrar(servicio)

    assert repo.nombres() == [
        "region_del_estado",
        "reservar_correo",
        "liberar_correo",
    ]


def test_si_la_reserva_se_confirmo_tarde_tambien_se_libera(
    monkeypatch, calculadora, tokens
):
    """Plazo vencido: la reserva quedó guardada en el nodo aunque el cliente
    reciba 503, así que hay que quitarla."""
    repo = Repositorio(monkeypatch)
    repo.falla["reservar_correo"] = DirectorioNoDisponible()
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(DirectorioNoDisponible):
        registrar(servicio)

    assert repo.nombres()[-1] == "liberar_correo"


def test_si_tampoco_se_puede_liberar_se_avisa_y_sale_el_error_original(
    monkeypatch, calculadora, tokens, caplog
):
    repo = Repositorio(monkeypatch)
    repo.falla["insertar_usuario"] = NodoNoDisponible(1, "x")
    repo.falla["liberar_correo"] = DirectorioNoDisponible()
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with caplog.at_level(logging.WARNING), pytest.raises(NodoNoDisponible):
        registrar(servicio)

    assert "No se pudo liberar la reserva" in caplog.text
    assert "DirectorioNoDisponible" in caplog.text
    # El registro no lleva el correo ni su HMAC.
    assert "ana@example.com" not in caplog.text
    assert calculadora.calcular("ana@example.com") not in caplog.text


# --- inicio de sesión --------------------------------------------------


@pytest.fixture
def cuenta():
    return hacer_usuario(
        region_id=3,
        correo="ana@example.com",
        password_hash=hashear_contrasena(CLAVE),
    )


def test_inicia_sesion_con_el_correo_en_mayusculas_y_con_espacios(
    monkeypatch, calculadora, tokens, cuenta
):
    repo = Repositorio(
        monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta
    )
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    token, usuario = servicio.iniciar_sesion("  ANA@Example.COM  ", CLAVE)

    consultado = dict(repo.llamadas)["ubicar_usuario"][0]
    assert consultado == calculadora.calcular("ana@example.com")
    assert usuario is cuenta
    datos = tokens.verificar(token)
    assert datos.usuario_id == cuenta.usuario_id
    assert datos.region_id == 3


def test_el_directorio_dice_en_que_nodo_leer_al_usuario(
    monkeypatch, calculadora, tokens, cuenta
):
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    nodos = NodosFalsos(escritor=2)

    hacer_servicio(nodos, calculadora, tokens).iniciar_sesion(
        "ana@example.com", CLAVE
    )

    assert [region for region, _ in nodos.abiertas] == [2, 3]
    assert all(op["solo_lectura"] for _, op in nodos.abiertas)


def test_contrasena_incorrecta(monkeypatch, calculadora, tokens, cuenta):
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(CredencialesInvalidas):
        servicio.iniciar_sesion("ana@example.com", "otra-contraseña-larga")


@pytest.mark.parametrize(
    "correo, ubicacion, hay_usuario",
    [
        ("ana@example.com", None, False),  # el correo no está en el directorio
        ("ana@example.com", (3, UUID(int=7)), False),  # sin usuario en el nodo
        ("esto no es un correo", None, False),  # ni forma de correo tiene
        ("", None, False),
    ],
)
def test_si_no_hay_cuenta_el_error_es_el_mismo_y_tarda_parecido(
    monkeypatch, calculadora, tokens, cuenta, correo, ubicacion, hay_usuario
):
    Repositorio(
        monkeypatch,
        ubicacion=ubicacion,
        usuario=cuenta if hay_usuario else None,
    )
    calculos = []
    original = modulo.verificar_contrasena
    monkeypatch.setattr(
        modulo,
        "verificar_contrasena",
        lambda *args: calculos.append(1) or original(*args),
    )
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(CredencialesInvalidas) as error:
        servicio.iniciar_sesion(correo, CLAVE)

    assert str(error.value) == str(CredencialesInvalidas())
    # Aunque no haya cuenta se hace el cálculo costoso del hash.
    assert calculos == [1]


def test_una_cuenta_desactivada_no_recibe_token(
    monkeypatch, calculadora, tokens
):
    inactiva = hacer_usuario(
        correo="ana@example.com",
        password_hash=hashear_contrasena(CLAVE),
        activo=False,
    )
    Repositorio(
        monkeypatch, ubicacion=(2, inactiva.usuario_id), usuario=inactiva
    )
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(CredencialesInvalidas):
        servicio.iniciar_sesion("ana@example.com", CLAVE)


def test_si_el_escritor_no_responde_se_busca_en_otro_nodo(
    monkeypatch, calculadora, tokens, cuenta
):
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    nodos = NodosFalsos(escritor=2, fallas={2: NodoNoDisponible(2, "x")})
    servicio = hacer_servicio(nodos, calculadora, tokens)

    _, usuario = servicio.iniciar_sesion("ana@example.com", CLAVE)

    assert usuario is cuenta
    # escritor (falla) → norte → región del usuario
    assert [region for region, _ in nodos.abiertas] == [2, 1, 3]


def test_si_ningun_nodo_responde_es_un_error_de_infraestructura(
    monkeypatch, calculadora, tokens
):
    Repositorio(monkeypatch)
    caido = NodoNoDisponible(1, "x")
    nodos = NodosFalsos(fallas={1: caido, 2: caido, 3: caido})
    servicio = hacer_servicio(nodos, calculadora, tokens)

    with pytest.raises(NodoNoDisponible):
        servicio.iniciar_sesion("ana@example.com", CLAVE)


def test_los_demas_errores_del_directorio_no_se_esconden(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch)
    repo.falla["ubicar_usuario"] = ErrorDeBaseDeDatos("XX000")
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    with pytest.raises(ErrorDeBaseDeDatos):
        servicio.iniciar_sesion("ana@example.com", CLAVE)


# --- perfil -----------------------------------------------------------------


def test_el_perfil_se_lee_en_la_region_del_token(
    monkeypatch, calculadora, tokens, cuenta
):
    repo = Repositorio(monkeypatch, usuario=cuenta)
    nodos = NodosFalsos()

    perfil = hacer_servicio(nodos, calculadora, tokens).obtener_perfil(
        3, cuenta.usuario_id
    )

    assert perfil is cuenta
    assert repo.nombres() == ["obtener_usuario"]
    assert nodos.abiertas[0][0] == 3


def test_el_perfil_de_una_cuenta_borrada_o_desactivada_es_401(
    monkeypatch, calculadora, tokens
):
    repo = Repositorio(monkeypatch, usuario=None)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)
    with pytest.raises(CredencialesInvalidas):
        servicio.obtener_perfil(2, UUID(int=1))

    repo.usuario = hacer_usuario(activo=False)
    with pytest.raises(CredencialesInvalidas):
        servicio.obtener_perfil(2, UUID(int=1))


# --- huella del correo para la bitácora de accesos (B13) --------------


def test_la_huella_son_los_primeros_12_caracteres_del_hmac(
    calculadora, tokens
):
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    huella = servicio.huella_de_correo("Ana@Example.com ")

    assert huella == calculadora.calcular("ana@example.com")[:12]
    assert len(huella) == 12
    assert "ana" not in huella


def test_la_huella_es_igual_sin_importar_mayusculas_y_espacios(
    calculadora, tokens
):
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    assert servicio.huella_de_correo(" ANA@example.COM") == (
        servicio.huella_de_correo("ana@example.com")
    )
    assert servicio.huella_de_correo("otra@example.com") != (
        servicio.huella_de_correo("ana@example.com")
    )


@pytest.mark.parametrize(
    "malo", ["", "no-es-correo", "a@b", None, 5, "x" * 400]
)
def test_un_correo_invalido_no_tiene_huella_ni_lanza_error(
    calculadora, tokens, malo
):
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)

    assert servicio.huella_de_correo(malo) is None


def test_la_huella_no_toca_la_base_de_datos(calculadora, tokens):
    nodos = NodosFalsos()
    servicio = hacer_servicio(nodos, calculadora, tokens)

    servicio.huella_de_correo("ana@example.com")

    assert nodos.abiertas == []


# --- límite de intentos (B19) ------------------------------------------


def _servicio_con_limite(calculadora, tokens, maximo=3):
    return ServicioDeCuentas(
        NodosFalsos(),
        calculadora,
        tokens,
        LimitadorDeIntentos(maximo=maximo, ventana=60),
    )


def test_tras_varios_fallos_se_bloquea_aunque_la_clave_sea_la_buena(
    monkeypatch, calculadora, tokens, cuenta
):
    repo = Repositorio(
        monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta
    )
    servicio = _servicio_con_limite(calculadora, tokens)
    for _ in range(3):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("ana@example.com", "otra-clave-larga")
    llamadas = len(repo.llamadas)

    with pytest.raises(DemasiadosIntentos):
        servicio.iniciar_sesion("ana@example.com", CLAVE)

    # Bloquear no toca la base de datos ni calcula ningún hash.
    assert len(repo.llamadas) == llamadas


def test_un_correo_que_no_existe_tambien_cuenta_y_se_bloquea(
    monkeypatch, calculadora, tokens
):
    Repositorio(monkeypatch, ubicacion=None)
    servicio = _servicio_con_limite(calculadora, tokens)
    for _ in range(3):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("nadie@example.com", CLAVE)

    with pytest.raises(DemasiadosIntentos):
        servicio.iniciar_sesion("nadie@example.com", CLAVE)


def test_un_acierto_reinicia_la_cuenta(
    monkeypatch, calculadora, tokens, cuenta
):
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    servicio = _servicio_con_limite(calculadora, tokens)
    for _ in range(2):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("ana@example.com", "otra-clave-larga")
    servicio.iniciar_sesion("ana@example.com", CLAVE)

    for _ in range(3):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("ana@example.com", "otra-clave-larga")


def test_el_bloqueo_de_un_correo_no_afecta_a_otro(
    monkeypatch, calculadora, tokens, cuenta
):
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    servicio = _servicio_con_limite(calculadora, tokens)
    for _ in range(3):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("otra@example.com", "x" * 12)

    servicio.iniciar_sesion("ana@example.com", CLAVE)


def test_el_correo_con_otra_forma_comparte_el_mismo_contador(
    monkeypatch, calculadora, tokens, cuenta
):
    """Mayúsculas y espacios no sirven para saltarse el límite."""
    Repositorio(monkeypatch, ubicacion=(3, cuenta.usuario_id), usuario=cuenta)
    servicio = _servicio_con_limite(calculadora, tokens)
    for correo in ("ana@example.com", "ANA@example.com", " Ana@Example.com "):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion(correo, "otra-clave-larga")

    with pytest.raises(DemasiadosIntentos):
        servicio.iniciar_sesion("ANA@EXAMPLE.COM", CLAVE)


def test_los_correos_con_formato_invalido_no_llenan_el_limitador(
    calculadora, tokens
):
    limitador = LimitadorDeIntentos(maximo=3, ventana=60)
    servicio = ServicioDeCuentas(NodosFalsos(), calculadora, tokens, limitador)

    for numero in range(20):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion(f"no-es-correo-{numero}", CLAVE)

    assert limitador._fallos == {}


def test_sin_limitador_explicito_siempre_hay_uno(
    monkeypatch, calculadora, tokens
):
    Repositorio(monkeypatch, ubicacion=None)
    servicio = hacer_servicio(NodosFalsos(), calculadora, tokens)
    for _ in range(5):
        with pytest.raises(CredencialesInvalidas):
            servicio.iniciar_sesion("nadie@example.com", CLAVE)

    with pytest.raises(DemasiadosIntentos):
        servicio.iniciar_sesion("nadie@example.com", CLAVE)
