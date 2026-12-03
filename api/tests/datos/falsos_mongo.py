"""Un MongoDB de mentira para probar el repositorio de lecturas (B14).

Imita lo mínimo de pymongo que usa ``plantas.datos.mongo``: el cliente, la
colección (``insert_one`` y ``find`` con ``sort`` y ``limit``) y los errores
(``ConnectionFailure``, ``DuplicateKeyError``…). Como MongoDB real:

- guarda las fechas con **milisegundos** (descarta los microsegundos);
- no deja insertar dos documentos con el mismo ``_id``;
- el ``find`` solo entiende lo que la API le manda (igualdad y rangos
  ``$gte`` y ``$lt``): si la API manda algo distinto, la prueba falla.
"""

from collections import deque
from copy import deepcopy
from datetime import UTC, datetime


class PyMongoError(Exception):
    pass


class ConnectionFailure(PyMongoError):  # noqa: N818
    pass


class AutoReconnect(ConnectionFailure):
    pass


class ServerSelectionTimeoutError(AutoReconnect):
    pass


class OperationFailure(PyMongoError):  # noqa: N818
    pass


class DuplicateKeyError(OperationFailure):
    pass


class _Errores:
    PyMongoError = PyMongoError
    ConnectionFailure = ConnectionFailure
    AutoReconnect = AutoReconnect
    ServerSelectionTimeoutError = ServerSelectionTimeoutError
    OperationFailure = OperationFailure
    DuplicateKeyError = DuplicateKeyError


def _como_en_mongo(valor):
    """BSON guarda fechas en milisegundos y MongoDB las regresa con UTC si el
    cliente es ``tz_aware``."""
    if isinstance(valor, datetime):
        valor = valor.astimezone(UTC)
        return valor.replace(microsecond=valor.microsecond // 1000 * 1000)
    return valor


class CursorFalso:
    def __init__(self, documentos):
        self._documentos = documentos

    def sort(self, orden):
        for campo, sentido in reversed(orden):
            self._documentos.sort(
                key=lambda d: d[campo], reverse=sentido == -1
            )
        return self

    def limit(self, n):
        self._documentos = self._documentos[:n]
        return self

    def __iter__(self):
        return iter(self._documentos)


class ColeccionFalsa:
    def __init__(self):
        self.documentos = []
        # Excepciones que se lanzan, una por llamada, antes de funcionar.
        self.fallas = deque()
        self.inserciones = 0
        self.consultas = []

    def _fallar_si_toca(self):
        if self.fallas:
            raise self.fallas.popleft()

    def insert_one(self, documento):
        self.inserciones += 1
        self._fallar_si_toca()
        if any(d["_id"] == documento["_id"] for d in self.documentos):
            raise DuplicateKeyError("duplicate key")
        self.documentos.append(
            {k: _como_en_mongo(v) for k, v in deepcopy(documento).items()}
        )

    def find(self, filtro):
        self.consultas.append(deepcopy(filtro))
        self._fallar_si_toca()
        return CursorFalso(
            [deepcopy(d) for d in self.documentos if self._cumple(d, filtro)]
        )

    @staticmethod
    def _cumple(documento, filtro):
        for campo, condicion in filtro.items():
            if isinstance(condicion, dict):
                assert set(condicion) <= {"$gte", "$lt"}, condicion
                valor = documento[campo]
                if "$gte" in condicion and not valor >= condicion["$gte"]:
                    return False
                if "$lt" in condicion and not valor < condicion["$lt"]:
                    return False
            else:
                assert isinstance(condicion, str), condicion
                if documento.get(campo) != condicion:
                    return False
        return True


class _BaseFalsa:
    def __init__(self, colecciones):
        self._colecciones = colecciones

    def __getitem__(self, nombre):
        return self._colecciones.setdefault(nombre, ColeccionFalsa())


class ClienteFalso:
    def __init__(self, bases, **opciones):
        self.opciones = opciones
        self.cerrado = False
        self._bases = bases

    def __getitem__(self, nombre):
        return _BaseFalsa(self._bases.setdefault(nombre, {}))

    def close(self):
        self.cerrado = True


class ControladorFalso:
    """Hace de módulo ``pymongo``. Cada servidor (host y puerto) tiene sus
    propias bases: así se comprueba que una región no ve lo de otra."""

    errors = _Errores

    def __init__(self):
        self.clientes = []
        self._servidores = {}

    def MongoClient(self, **opciones):  # noqa: N802 (así se llama en pymongo)
        servidor = (opciones["host"], opciones["port"])
        bases = self._servidores.setdefault(servidor, {})
        cliente = ClienteFalso(bases, **opciones)
        self.clientes.append(cliente)
        return cliente

    def coleccion(self, host, puerto=27017, base="plantas"):
        bases = self._servidores.setdefault((host, puerto), {})
        return bases.setdefault(base, {}).setdefault(
            "lectura_sensor", ColeccionFalsa()
        )
