"""Piezas falsas para probar los servicios sin base de datos."""

from contextlib import contextmanager

LLAVE_HMAC = "llave-hmac-de-prueba-de-32-caracteres!!"
LLAVE_JWT = "llave-jwt-de-prueba-de-32-caracteres-xx"


class NodosFalsos:
    """Imita a ``Nodos``: anota cada transacción y deja fallar a pedido.

    ``fallas`` es un diccionario ``{región: excepción}``: abrir una
    transacción en esa región lanza la excepción.
    """

    def __init__(self, escritor=2, regiones=(1, 2, 3), fallas=None):
        self.escritor = escritor
        self.regiones = regiones
        self.fallas = dict(fallas or {})
        self.abiertas = []
        self.cursor = object()

    @contextmanager
    def transaccion(self, region_id, **opciones):
        self.abiertas.append((region_id, opciones))
        if region_id in self.fallas:
            raise self.fallas[region_id]
        yield self.cursor


class Falso:
    """Servicio falso: anota las llamadas y responde lo que se le configure.

    ``respuestas[nombre]`` puede ser un valor o una excepción (se lanza).
    """

    def __init__(self, respuestas=None):
        self.llamadas = []
        self.respuestas = dict(respuestas or {})

    def __getattr__(self, nombre):
        if nombre.startswith("_"):
            raise AttributeError(nombre)

        def metodo(*args, **kwargs):
            self.llamadas.append((nombre, args, kwargs))
            respuesta = self.respuestas.get(nombre)
            if isinstance(respuesta, BaseException):
                raise respuesta
            return respuesta

        return metodo

    def ultima(self, nombre):
        return [c for c in self.llamadas if c[0] == nombre][-1]
