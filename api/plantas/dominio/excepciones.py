"""Jerarquía de excepciones de la aplicación.

Todas heredan de ErrorPlantas, así que una capa de arriba (la API) puede
atrapar ErrorPlantas para cualquier error propio y dejar que los errores
inesperados sigan su camino.

    ErrorPlantas
    ├── ErrorDeValidacion          dato mal formado o fuera de lo permitido
    │   ├── CampoVacio
    │   ├── TipoDeDatoInvalido
    │   ├── ValorFueraDeRango
    │   │   ├── LecturaFueraDeRango
    │   │   └── ArchivoDemasiadoGrande
    │   ├── OpcionNoPermitida
    │   ├── FormatoInvalido
    │   └── FechaInvalida
    ├── ErrorDeNegocio             dato válido que la regla no permite
    │   ├── PlantaNoEncontrada
    │   ├── PlantaInactiva
    │   ├── AlertaNoEncontrada
    │   ├── UsuarioNoEncontrado
    │   ├── AccesoDenegado         la identidad es válida pero no tiene permiso
    │   ├── CorreoYaRegistrado
    │   └── ErrorDeAutenticacion   quién llama no pudo comprobar su identidad
    │       ├── CredencialesInvalidas
    │       ├── DemasiadosIntentos     intentos de sesión agotados (429)
    │       └── TokenInvalido
    │           └── TokenExpirado
    ├── ErrorDeInfraestructura     el dato está bien, pero un servicio falló
    │   ├── NodoNoDisponible
    │   ├── DirectorioNoDisponible
    │   ├── LecturaNoGuardada
    │   ├── ArchivoNoDisponible
    │   └── ConfiguracionInvalida
    └── ErrorDeCriptografia        una comprobación criptográfica no pasó
        ├── DescifradoFallido
        └── FirmaInvalida

El atributo ``sqlstate`` relaciona cada excepción con el error que devuelve
PostgreSQL en el procedimiento sp_registrar_riego (A5), para que la capa de
datos (B9) traduzca el error de la base a la excepción correcta.

ErrorDeInfraestructura cubre lo que decidió D-01 (docs/registro-decisiones.md):
la API responde 503 si el directorio no confirma a tiempo, y reintenta las
lecturas de MongoDB antes de darlas por perdidas.

Los mensajes y los atributos no deben llevar contraseñas, tokens ni datos
personales (tampoco el correo, solo se guarda su HMAC): se escriben en la
bitácora y en las respuestas de la API.
"""

from uuid import UUID


class ErrorPlantas(Exception):  # noqa: N818 (en español: prefijo Error)
    """Base de todas las excepciones propias de la aplicación."""

    sqlstate: str | None = None

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


class ErrorDeValidacion(ErrorPlantas):
    """Un dato no cumple el formato o los límites permitidos."""

    sqlstate = "23514"  # check_violation

    def __init__(
        self,
        mensaje: str,
        campo: str | None = None,
        valor: object = None,
    ) -> None:
        super().__init__(mensaje)
        self.campo = campo
        self.valor = valor


class CampoVacio(ErrorDeValidacion):
    """Un campo obligatorio llegó vacío o solo con espacios."""


class TipoDeDatoInvalido(ErrorDeValidacion):
    """El dato no es del tipo esperado (por ejemplo, texto y no número)."""


class ValorFueraDeRango(ErrorDeValidacion):
    """El valor es del tipo correcto pero queda fuera de los límites."""


class LecturaFueraDeRango(ValorFueraDeRango):
    """Una medida de un sensor cae fuera de lo físicamente posible.

    Hereda de ValorFueraDeRango, así que quien atrape esa excepción también
    atrapa esta, pero se puede distinguir una lectura mala de un dato mal
    capturado por una persona.
    """


class ArchivoDemasiadoGrande(ValorFueraDeRango):
    """Un archivo de entrada pasa del tamaño máximo permitido.

    Se rechaza antes de leerlo: un archivo enorme (o hecho a propósito) no
    debe llenar la memoria del servidor.
    """

    def __init__(self, nombre: str, tamano: int, maximo: int) -> None:
        super().__init__(
            f"El archivo {nombre} pesa {tamano} bytes y el máximo es {maximo}",
            "archivo",
            nombre,
        )
        self.tamano = tamano
        self.maximo = maximo


class OpcionNoPermitida(ErrorDeValidacion):
    """El valor no está entre las opciones válidas de un catálogo."""


class FormatoInvalido(ErrorDeValidacion):
    """El texto no tiene el formato esperado (correo, hash de contraseña)."""


class FechaInvalida(ErrorDeValidacion):
    """La fecha está vacía, no tiene zona horaria o es futura."""


class ErrorDeNegocio(ErrorPlantas):
    """El dato es válido, pero una regla del sistema no permite la acción."""


class PlantaNoEncontrada(ErrorDeNegocio):
    """La planta no existe en esa región."""

    sqlstate = "P0002"  # no_data_found

    def __init__(self, planta_id: UUID, region_id: int) -> None:
        super().__init__(
            f"La planta {planta_id} no existe en la región {region_id}"
        )
        self.planta_id = planta_id
        self.region_id = region_id


class PlantaInactiva(ErrorDeNegocio):
    """La planta existe, pero ya no está activa (fallecida o regalada)."""

    sqlstate = "23514"  # check_violation

    def __init__(self, planta_id: UUID, estatus: str) -> None:
        super().__init__(
            f"La planta {planta_id} no está activa (estatus: {estatus})"
        )
        self.planta_id = planta_id
        self.estatus = estatus


class AlertaNoEncontrada(ErrorDeNegocio):
    """La alerta no existe, no es de esa persona o ya fue atendida.

    Los tres casos se responden igual: así nadie averigua qué alertas ajenas
    existen.
    """

    def __init__(self) -> None:
        super().__init__("La alerta no existe o ya fue atendida")


class UsuarioNoEncontrado(ErrorDeNegocio):
    """El usuario que pide una operación de administración no existe."""

    def __init__(self) -> None:
        super().__init__("El usuario no existe en esa región")


class AccesoDenegado(ErrorDeNegocio):
    """La persona sí inició sesión, pero su rol no permite la operación.

    La API responde 403. No dice qué rol haría falta.
    """

    def __init__(self) -> None:
        super().__init__("No tienes permiso para hacer esto")


class CorreoYaRegistrado(ErrorDeNegocio):
    """El correo ya tiene una reserva en el directorio (alta de usuario).

    El correo no se guarda en la excepción: solo existe su HMAC.
    """

    sqlstate = "23505"  # unique_violation

    def __init__(self) -> None:
        super().__init__("Ese correo ya está registrado")


class ErrorDeAutenticacion(ErrorDeNegocio):
    """No se pudo comprobar la identidad de quien llama (la API responde 401).

    Los mensajes son genéricos a propósito: no dicen si falló el correo o la
    contraseña, ni qué parte del token estaba mal, para no ayudar a un
    atacante. Nunca llevan la contraseña ni el token.
    """


class CredencialesInvalidas(ErrorDeAutenticacion):
    """Correo o contraseña incorrectos, o la cuenta está desactivada."""

    def __init__(self) -> None:
        super().__init__("Correo o contraseña incorrectos")


class DemasiadosIntentos(ErrorDeAutenticacion):
    """Demasiados intentos fallidos de iniciar sesión (la API responde 429).

    Frena la adivinanza de contraseñas (B19). Solo guarda cuántos segundos
    hay que esperar; el mensaje no dice de qué correo se trata.
    """

    def __init__(self, espera_segundos: int) -> None:
        super().__init__(
            "Demasiados intentos; espera unos minutos antes de volver a probar"
        )
        self.espera_segundos = max(1, int(espera_segundos))


class TokenInvalido(ErrorDeAutenticacion):
    """El token no se puede aceptar: firma, formato o datos incorrectos."""

    def __init__(self) -> None:
        super().__init__("El token no es válido")


class TokenExpirado(TokenInvalido):
    """El token era válido, pero ya venció; hay que iniciar sesión de nuevo."""

    def __init__(self) -> None:
        ErrorDeAutenticacion.__init__(self, "El token ya venció")


class ErrorDeInfraestructura(ErrorPlantas):
    """La petición es correcta, pero un nodo o servicio no pudo atenderla.

    La API responde 503 y el cliente puede intentarlo más tarde.
    """


class NodoNoDisponible(ErrorDeInfraestructura):
    """El nodo de la región no responde (PostgreSQL o MongoDB)."""

    def __init__(self, region_id: int, servicio: str) -> None:
        super().__init__(
            f"El servicio {servicio} de la región {region_id} no responde"
        )
        self.region_id = region_id
        self.servicio = servicio


class DirectorioNoDisponible(ErrorDeInfraestructura):
    """El directorio de correos no confirmó a tiempo (D-01, sección 5).

    Afecta solo el registro y la baja de cuenta; el login sigue funcionando
    porque solo lee.
    """

    def __init__(self) -> None:
        super().__init__(
            "No se pudo confirmar el directorio de correos; intenta de nuevo"
        )


class LecturaNoGuardada(ErrorDeInfraestructura):
    """MongoDB no respondió tras los reintentos y la lectura se perdió.

    D-01 (sección 7) acepta esta pérdida: la siguiente lectura la compensa.
    """

    def __init__(self, sensor_id: UUID, intentos: int) -> None:
        super().__init__(
            f"No se guardó la lectura del sensor {sensor_id} "
            f"tras {intentos} intentos"
        )
        self.sensor_id = sensor_id
        self.intentos = intentos


class ArchivoNoDisponible(ErrorDeInfraestructura):
    """No se pudo leer o escribir un archivo (no existe, sin permiso, disco).

    Solo lleva el nombre del archivo, no la ruta completa: el mensaje puede
    llegar al cliente y no debe revelar cómo está organizado el servidor.
    """

    def __init__(self, nombre: str, motivo: str) -> None:
        super().__init__(f"No se pudo usar el archivo {nombre}: {motivo}")
        self.nombre = nombre
        self.motivo = motivo


class ConfiguracionInvalida(ErrorDeInfraestructura):
    """Falta una variable de entorno o su valor no es seguro.

    La API no debe arrancar así: es mejor fallar al inicio que firmar tokens
    con una llave débil. El mensaje dice qué variable, nunca su valor.
    """

    def __init__(self, variable: str, motivo: str) -> None:
        super().__init__(f"Configuración inválida en {variable}: {motivo}")
        self.variable = variable


class ErrorDeBaseDeDatos(ErrorDeInfraestructura):
    """PostgreSQL falló de una forma que la API no esperaba.

    Es el último recurso de la traducción de errores (B9): lo que no es un
    dato inválido, una regla de negocio ni un nodo caído. El mensaje es
    genérico a propósito; el texto de PostgreSQL puede traer nombres de
    tablas o fragmentos de datos y no debe llegar al cliente. Solo se guarda
    el código SQLSTATE (por ejemplo ``42P01``) para la bitácora.
    """

    def __init__(self, codigo_sql: str | None = None) -> None:
        super().__init__("La base de datos no pudo completar la operación")
        self.codigo_sql = codigo_sql


class ErrorDeCriptografia(ErrorPlantas):
    """Una comprobación criptográfica (B18) no pasó.

    La usan las herramientas de cifrado y de firma. Los mensajes son
    genéricos a propósito, como en ``ErrorDeAutenticacion``: no dicen cuál
    parte falló ni muestran llaves, textos o firmas.
    """


class DescifradoFallido(ErrorDeCriptografia):
    """No se pudo descifrar: llave, contexto o datos no son los correctos.

    Con AES-GCM un solo byte alterado en el texto cifrado, la llave
    equivocada o un contexto distinto producen este mismo error.
    """

    def __init__(self) -> None:
        super().__init__(
            "No se pudo descifrar: la llave, el contexto o los datos "
            "no son los correctos"
        )


class FirmaInvalida(ErrorDeCriptografia):
    """La firma no corresponde al archivo con esa llave pública.

    Aparece si el archivo cambió después de firmarse, si la firma está
    alterada o mal formada, o si la llave pública no es la del firmante.
    """

    def __init__(self) -> None:
        super().__init__("La firma no corresponde al archivo")
