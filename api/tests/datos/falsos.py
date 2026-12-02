"""Conexión, cursor y errores de mentira para probar la capa de datos.

Imitan lo mínimo de DB-API 2.0 y dejan un registro de lo que pasó
(``eventos``), así una prueba puede decir "primero se fijó el usuario,
después la consulta y al final commit" sin necesitar una base de datos.
"""

import threading
from collections import deque


class Error(Exception):
    """Como ``psycopg.Error``: lleva SQLSTATE y datos del diagnóstico."""

    def __init__(
        self,
        mensaje="error de la base",
        sqlstate=None,
        restriccion=None,
        tabla=None,
        columna=None,
    ):
        super().__init__(mensaje)
        self.sqlstate = sqlstate
        self.diag = type(
            "Diag",
            (),
            {
                "constraint_name": restriccion,
                "table_name": tabla,
                "column_name": columna,
            },
        )()


class DatabaseError(Error):
    pass


class OperationalError(DatabaseError):
    pass


class InterfaceError(Error):
    pass


class IntegrityError(DatabaseError):
    pass


class DataError(DatabaseError):
    pass


class ProgrammingError(DatabaseError):
    pass


class CursorFalso:
    def __init__(self, conexion):
        self.conexion = conexion
        self.rowcount = 0

    def execute(self, sql, parametros=None):
        self.conexion.eventos.append(("execute", sql, parametros))
        for fragmento, error in self.conexion.fallas_sql:
            if fragmento in sql:
                raise error
        self.rowcount = (
            self.conexion.conteos.popleft() if self.conexion.conteos else 0
        )
        self._filas = (
            self.conexion.resultados.popleft()
            if self.conexion.resultados
            else []
        )

    def fetchone(self):
        return self._filas.pop(0) if self._filas else None

    def fetchall(self):
        filas, self._filas = self._filas, []
        return filas

    def close(self):
        self.conexion.eventos.append(("cursor.close",))
        if self.conexion.falla_al_cerrar_cursor:
            raise self.conexion.falla_al_cerrar_cursor


class ConexionFalsa:
    """``resultados``: una lista de filas por cada ``execute`` (en orden).

    ``conteos``: el ``rowcount`` de cada ``execute``. ``fallas_sql``: pares
    (fragmento del SQL, error) que se lanzan al ejecutar ese SQL.
    """

    def __init__(self, resultados=(), conteos=(), fallas_sql=()):
        self.eventos = []
        self.resultados = deque(list(f) for f in resultados)
        self.conteos = deque(conteos)
        self.fallas_sql = list(fallas_sql)
        self.falla_en_commit = None
        self.falla_en_rollback = None
        self.falla_al_cerrar = None
        self.falla_al_cerrar_cursor = None
        self.autocommit = False
        # Para probar el plazo del commit: un commit que espera hasta que
        # alguien llame a cancel() (como la espera de un suscriptor).
        self.commit_se_queda_esperando = False
        self.falla_al_cancelar = None
        self._cancelada = threading.Event()

    def cursor(self):
        self.eventos.append(("cursor",))
        return CursorFalso(self)

    def commit(self):
        self.eventos.append(("commit",))
        if self.commit_se_queda_esperando:
            # Si nadie cancela, la prueba no se cuelga: se rinde a los 5 s.
            self._cancelada.wait(timeout=5)
        if self.falla_en_commit:
            raise self.falla_en_commit

    def cancel(self):
        self.eventos.append(("cancel",))
        self._cancelada.set()
        if self.falla_al_cancelar:
            raise self.falla_al_cancelar

    def rollback(self):
        self.eventos.append(("rollback",))
        if self.falla_en_rollback:
            raise self.falla_en_rollback

    def close(self):
        self.eventos.append(("close",))
        if self.falla_al_cerrar:
            raise self.falla_al_cerrar

    @property
    def sqls(self):
        return [e[1] for e in self.eventos if e[0] == "execute"]

    @property
    def nombres(self):
        return [e[0] for e in self.eventos]


class ControladorFalso:
    """Hace de módulo ``psycopg``: ``connect`` guarda los argumentos."""

    def __init__(self, conexion=None, falla=None):
        self.conexion = conexion or ConexionFalsa()
        self.falla = falla
        self.llamadas = []

    def connect(self, **argumentos):
        self.llamadas.append(argumentos)
        if self.falla:
            raise self.falla
        return self.conexion
