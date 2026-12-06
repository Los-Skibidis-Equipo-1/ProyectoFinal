"""Registro e inicio de sesión (B10, D-01 sección 6).

**Registro** (alta de usuario). Los datos de una persona viven en el nodo de su
región, pero el directorio de correos vive en el nodo escritor de las tablas
globales. Son dos nodos distintos y no hay una transacción que cubra los dos,
así que el orden importa:

1. Se valida todo y se hashea la contraseña, antes de tocar nada.
2. Se averigua la región del estado elegido.
3. Se genera el ``usuario_id`` y se **reserva el correo** en el directorio, con
   confirmación de un suscriptor (con plazo: si no llega, 503).
4. Se **crea el usuario** en el nodo de su región.
5. Si el paso 4 falla, se **borra la reserva** del paso 3. Si hasta eso
   falla, queda una reserva sin usuario y la revisión de huérfanas la limpia.

**Inicio de sesión.** El correo se convierte en HMAC, el directorio dice a qué
región pertenece, ahí se lee al usuario y se comprueba la contraseña. Cualquier
fallo (correo desconocido, contraseña incorrecta, cuenta desactivada) responde
lo mismo y tarda parecido: se hace el cálculo del hash aunque el usuario no
exista, para que el tiempo no delate qué correos están registrados.
"""

import logging
from functools import cache
from uuid import UUID

from plantas.datos.postgres import PLAZO_COMMIT_DIRECTORIO
from plantas.datos.repositorio import (
    insertar_usuario,
    liberar_correo,
    obtener_usuario,
    region_del_estado,
    reservar_correo,
    ubicar_usuario,
)
from plantas.dominio.excepciones import (
    CorreoYaRegistrado,
    CredencialesInvalidas,
    ErrorDeValidacion,
    NodoNoDisponible,
)
from plantas.dominio.usuario import Usuario
from plantas.dominio.validaciones import validar_correo, validar_estado_id
from plantas.seguridad.contrasenas import (
    hashear_contrasena,
    validar_contrasena_nueva,
    verificar_contrasena,
)
from plantas.seguridad.correo import CalculadoraDeHmac
from plantas.seguridad.limitador import LimitadorDeIntentos
from plantas.seguridad.tokens import ServicioDeTokens
from plantas.servicios.nodos import Nodos

registro = logging.getLogger("plantas.servicios.cuentas")
# Largo de la huella del correo que se anota en la bitácora de accesos.
LARGO_DE_HUELLA = 12


@cache
def _hash_ficticio() -> str:
    """Hash válido de una contraseña que nadie tiene, con el costo actual."""
    return hashear_contrasena("contraseña-ficticia-que-nadie-usa")


class ServicioDeCuentas:
    """Registrar personas y abrir sesiones."""

    def __init__(
        self,
        nodos: Nodos,
        calculadora_hmac: CalculadoraDeHmac,
        tokens: ServicioDeTokens,
        limitador: LimitadorDeIntentos | None = None,
    ) -> None:
        self._nodos = nodos
        self._hmac = calculadora_hmac
        self._tokens = tokens
        # Siempre hay un límite: sin él se podrían adivinar contraseñas (B19).
        self._limitador = limitador or LimitadorDeIntentos()

    # --- registro -----------------------------------------------------------

    def registrar(
        self,
        *,
        nombre: str,
        apellidos: str,
        correo: str,
        password: str,
        estado_id: int,
    ) -> Usuario:
        """Da de alta a una persona y regresa su ``Usuario``.

        Lanza ``ErrorDeValidacion`` si algún dato es inválido,
        ``CorreoYaRegistrado`` si el correo ya tiene cuenta y
        ``DirectorioNoDisponible`` o ``NodoNoDisponible`` si un nodo no
        responde (en ese caso no queda cuenta a medias).
        """
        correo_normalizado = validar_correo(correo)
        validar_contrasena_nueva(password)
        estado = validar_estado_id(estado_id)
        correo_hmac = self._hmac.calcular(correo_normalizado)
        escritor = self._nodos.escritor

        with self._nodos.transaccion(escritor, solo_lectura=True) as cursor:
            region = region_del_estado(cursor, estado)
        if region is None:
            raise ErrorDeValidacion("El estado no existe", "estado_id")

        # Usuario valida nombre, apellidos y el resto antes de reservar nada.
        usuario = Usuario(
            region_id=region,
            nombre=nombre,
            apellidos=apellidos,
            correo=correo_normalizado,
            password_hash=hashear_contrasena(password),
            estado_id=estado,
        )

        try:
            with self._nodos.transaccion(
                escritor,
                usuario_id=usuario.usuario_id,
                plazo_commit=PLAZO_COMMIT_DIRECTORIO,
            ) as cursor:
                reservar_correo(
                    cursor, correo_hmac, region, usuario.usuario_id
                )
            with self._nodos.transaccion(
                region, usuario_id=usuario.usuario_id
            ) as cursor:
                insertar_usuario(cursor, usuario)
        except CorreoYaRegistrado:
            # La reserva es de otra persona: no hay nada que liberar.
            raise
        except Exception:
            self._liberar_reserva(correo_hmac, usuario, escritor)
            raise
        return usuario

    def _liberar_reserva(
        self, correo_hmac: str, usuario: Usuario, escritor: int
    ) -> None:
        """Paso 5: quita la reserva. Si no se puede, lo deja para la revisión.

        ``liberar_correo`` exige el ``usuario_id``: solo borra la reserva
        de esta misma alta, nunca la de otra persona.
        """
        try:
            with self._nodos.transaccion(
                escritor,
                usuario_id=usuario.usuario_id,
                plazo_commit=PLAZO_COMMIT_DIRECTORIO,
            ) as cursor:
                liberar_correo(cursor, correo_hmac, usuario.usuario_id)
        except Exception as error:
            registro.warning(
                "No se pudo liberar la reserva de un registro fallido; "
                "la revisión de huérfanas la limpiará (%s)",
                type(error).__name__,
            )

    def huella_de_correo(self, correo: str) -> str | None:
        """Los primeros 12 caracteres del HMAC del correo, o ``None`` si no
        es un correo válido. Es lo que se anota en la bitácora de accesos
        (B13) en lugar del correo: sirve para ver que alguien insiste con la
        misma cuenta, sin guardar el correo ni poder recuperarlo."""
        try:
            return self._hmac.calcular(correo)[:LARGO_DE_HUELLA]
        except ErrorDeValidacion:
            return None

    # --- inicio de sesión -------------------------------------------------

    def iniciar_sesion(
        self, correo: str, password: str
    ) -> tuple[str, Usuario]:
        """Regresa el token y el usuario si el correo y la contraseña son
        correctos; si no, ``CredencialesInvalidas`` (siempre el mismo error).
        Tras demasiados fallos de un mismo correo, ``DemasiadosIntentos``
        (antes de calcular ningún hash).
        """
        try:
            correo_hmac = self._hmac.calcular(correo)
        except ErrorDeValidacion:
            self._gastar_el_mismo_tiempo(password)
            raise CredencialesInvalidas from None

        self._limitador.comprobar(correo_hmac)
        try:
            resultado = self._abrir_sesion(correo_hmac, password)
        except CredencialesInvalidas:
            self._limitador.registrar_fallo(correo_hmac)
            raise
        self._limitador.registrar_acierto(correo_hmac)
        return resultado

    def _abrir_sesion(
        self, correo_hmac: str, password: str
    ) -> tuple[str, Usuario]:
        ubicacion = self._ubicar(correo_hmac)
        usuario = None
        if ubicacion is not None:
            region, usuario_id = ubicacion
            with self._nodos.transaccion(
                region, usuario_id=usuario_id, solo_lectura=True
            ) as cursor:
                usuario = obtener_usuario(cursor, region, usuario_id)
        if usuario is None:
            self._gastar_el_mismo_tiempo(password)
            raise CredencialesInvalidas

        if not verificar_contrasena(password, usuario.password_hash):
            raise CredencialesInvalidas
        return self._tokens.emitir(usuario), usuario

    def _ubicar(self, correo_hmac: str) -> tuple[int, UUID] | None:
        """Busca el correo en el directorio: primero en el nodo escritor (el
        más al día) y, si no responde, en los otros (D-01: el directorio se
        replica de forma asíncrona y un registro muy reciente puede faltar)."""
        escritor = self._nodos.escritor
        orden = [escritor] + [r for r in self._nodos.regiones if r != escritor]
        ultimo_error = NodoNoDisponible(escritor, "PostgreSQL")
        for region in orden:
            try:
                with self._nodos.transaccion(
                    region, solo_lectura=True
                ) as cursor:
                    return ubicar_usuario(cursor, correo_hmac)
            except NodoNoDisponible as error:
                ultimo_error = error
        raise ultimo_error

    @staticmethod
    def _gastar_el_mismo_tiempo(password: object) -> None:
        verificar_contrasena(password, _hash_ficticio())

    # --- perfil -----------------------------------------------------------

    def obtener_perfil(self, region_id: int, usuario_id: UUID) -> Usuario:
        """El usuario de un token; si ya no existe o está desactivado,
        ``CredencialesInvalidas``."""
        with self._nodos.transaccion(
            region_id, usuario_id=usuario_id, solo_lectura=True
        ) as cursor:
            usuario = obtener_usuario(cursor, region_id, usuario_id)
        if usuario is None or not usuario.activo:
            raise CredencialesInvalidas
        return usuario
