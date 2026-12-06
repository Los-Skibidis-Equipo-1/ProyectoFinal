"""Límite de intentos fallidos de inicio de sesión (B19).

Sin límite, quien conozca un correo puede probar contraseñas sin parar (el
hash ``scrypt`` es lento, pero un atacante tiene tiempo). Este límite
cuenta los **fallos recientes por correo** (por su HMAC, nunca el correo) y,
al llegar al máximo, rechaza más intentos hasta que pasen ``ventana``
segundos desde el fallo más viejo que cuenta.

Decisiones y límites (docs/seguridad/informe-hackeo-etico.md):

- **Cuenta fallos de correos que no existen igual que los de los que sí**,
  para que el límite no revele qué correos están registrados.
- **Un acierto borra el contador** de ese correo.
- **Está en la memoria del proceso**: se pierde al reiniciar la API y no se
  comparte entre procesos. Sirve mientras corra una sola instancia (el caso
  de este proyecto). Con varias habría que moverlo a una base compartida.
- **Se puede usar para molestar a una persona**: quien escriba su correo
  varias veces le bloquea el inicio de sesión mientras dure la ventana. Se
  acepta porque la ventana es corta y el bloqueo no toca su cuenta ni sus
  datos; es el costo de frenar la adivinanza.
- Los intentos de correos con formato inválido no llegan aquí: se rechazan
  antes de consultar nada.
- La memoria está acotada (``MAXIMO_DE_CLAVES``): un atacante con millones de
  correos distintos no puede llenarla.
"""

import threading
import time
from collections import deque
from collections.abc import Callable, Mapping

from plantas.dominio.excepciones import (
    ConfiguracionInvalida,
    DemasiadosIntentos,
)

VARIABLE_INTENTOS = "API_LOGIN_INTENTOS"
VARIABLE_VENTANA = "API_LOGIN_VENTANA_SEGUNDOS"
INTENTOS_POR_OMISION = 5
VENTANA_POR_OMISION = 300
INTENTOS_RANGO = (3, 50)
VENTANA_RANGO = (30, 86400)
MAXIMO_DE_CLAVES = 10_000


class LimitadorDeIntentos:
    """Cuenta fallos por clave dentro de una ventana de tiempo."""

    def __init__(
        self,
        maximo: int = INTENTOS_POR_OMISION,
        ventana: int = VENTANA_POR_OMISION,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        if maximo < 1 or ventana < 1:
            raise ValueError("maximo y ventana deben ser positivos")
        self._maximo = maximo
        self._ventana = ventana
        self._reloj = reloj
        self._fallos: dict[str, deque[float]] = {}
        self._cerrojo = threading.Lock()

    @classmethod
    def desde_entorno(
        cls, entorno: Mapping[str, str]
    ) -> "LimitadorDeIntentos":
        """Lee ``API_LOGIN_INTENTOS`` (3 a 50, por omisión 5) y
        ``API_LOGIN_VENTANA_SEGUNDOS`` (30 a 86400, por omisión 300)."""
        return cls(
            _leer_entero(
                entorno,
                VARIABLE_INTENTOS,
                INTENTOS_POR_OMISION,
                INTENTOS_RANGO,
            ),
            _leer_entero(
                entorno, VARIABLE_VENTANA, VENTANA_POR_OMISION, VENTANA_RANGO
            ),
        )

    def _vigentes(self, clave: str, ahora: float) -> deque[float] | None:
        fallos = self._fallos.get(clave)
        if fallos is None:
            return None
        while fallos and ahora - fallos[0] >= self._ventana:
            fallos.popleft()
        if not fallos:
            del self._fallos[clave]
            return None
        return fallos

    def comprobar(self, clave: str) -> None:
        """No hace nada si aún quedan intentos; si no, ``DemasiadosIntentos``
        con los segundos que faltan para el siguiente."""
        with self._cerrojo:
            ahora = self._reloj()
            fallos = self._vigentes(clave, ahora)
            if fallos is not None and len(fallos) >= self._maximo:
                falta = self._ventana - (ahora - fallos[0])
                raise DemasiadosIntentos(int(falta) + 1)

    def registrar_fallo(self, clave: str) -> None:
        """Anota un intento fallido de esta clave."""
        with self._cerrojo:
            ahora = self._reloj()
            fallos = self._vigentes(clave, ahora)
            if fallos is None:
                if len(self._fallos) >= MAXIMO_DE_CLAVES:
                    self._hacer_lugar(ahora)
                fallos = self._fallos.setdefault(clave, deque())
            fallos.append(ahora)

    def registrar_acierto(self, clave: str) -> None:
        """Borra los fallos de esta clave."""
        with self._cerrojo:
            self._fallos.pop(clave, None)

    def _hacer_lugar(self, ahora: float) -> None:
        for clave in list(self._fallos):
            self._vigentes(clave, ahora)
        while len(self._fallos) >= MAXIMO_DE_CLAVES:
            del self._fallos[next(iter(self._fallos))]

    def __repr__(self) -> str:
        return f"{type(self).__name__}(maximo={self._maximo})"


def _leer_entero(
    entorno: Mapping[str, str],
    variable: str,
    por_omision: int,
    rango: tuple[int, int],
) -> int:
    crudo = (entorno.get(variable) or "").strip()
    if not crudo:
        return por_omision
    if not crudo.isascii() or not crudo.isdigit():
        raise ConfiguracionInvalida(variable, "debe ser un número entero")
    valor = int(crudo)
    if not rango[0] <= valor <= rango[1]:
        raise ConfiguracionInvalida(
            variable, f"debe estar entre {rango[0]} y {rango[1]}"
        )
    return valor
