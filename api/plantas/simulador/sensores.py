"""Simulador de sensores (B15).

Hace de sensor de humedad del suelo o de sensor de ambiente: genera lecturas
con un poco de ruido y las manda a ``POST /lecturas`` con la credencial del
sensor. Sirve para ver el sistema completo sin tener un ESP32, y los datos son
sintéticos (lineamientos, sección VII).

Escenarios de humedad del suelo:

- ``normal``: se mantiene en un rango sano (40 a 70 %).
- ``seca``: baja de a poco hasta secarse; sirve para provocar la alerta de
  humedad baja.
- ``encharcada``: sube hasta encharcarse; provoca la de humedad alta.

Uso (PowerShell, desde ``api/``)::

    $env:SENSOR_CREDENCIAL = "<la que dio plantas.seguridad.dispositivos>"
    python -m plantas.simulador.sensores --url http://localhost:8000 `
        --tipo humedad --escenario seca --cantidad 12

La credencial se lee del entorno y no de un argumento, para que no quede en el
historial de la terminal. Nunca se imprime.
"""

import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from urllib.parse import urlsplit

VARIABLE_DE_LA_CREDENCIAL = "SENSOR_CREDENCIAL"
ESCENARIOS = ("normal", "seca", "encharcada")
TIPOS = ("humedad", "ambiente")
CANTIDAD_MAXIMA = 1000
SEGUNDOS_DE_ESPERA = 10

# Dónde empieza y hacia dónde va la humedad del suelo en cada escenario.
_INICIO = {"normal": 55.0, "seca": 45.0, "encharcada": 70.0}
_PASO = {"normal": 0.0, "seca": -4.0, "encharcada": 3.5}


class GeneradorDeLecturas:
    """Genera las medidas de un sensor, una tras otra."""

    def __init__(
        self,
        tipo: str,
        *,
        escenario: str = "normal",
        semilla: int | None = None,
    ) -> None:
        if tipo not in TIPOS:
            raise ValueError(f"tipo debe ser uno de {', '.join(TIPOS)}")
        if escenario not in ESCENARIOS:
            raise ValueError(
                f"escenario debe ser uno de {', '.join(ESCENARIOS)}"
            )
        self._tipo = tipo
        self._escenario = escenario
        # Es un simulador: el azar no protege nada (no es criptografía).
        self._azar = random.Random(semilla)  # nosec B311
        self._humedad = _INICIO[escenario]

    @staticmethod
    def _recortar(valor: float, minimo: float, maximo: float) -> float:
        return round(min(max(valor, minimo), maximo), 1)

    def siguiente(self, momento: datetime | None = None) -> dict[str, object]:
        """Las medidas de la siguiente lectura (con ``timestamp`` si se da
        un momento; si no, lo pone la API con su reloj)."""
        carga: dict[str, object] = {}
        if momento is not None:
            carga["timestamp"] = momento.astimezone(UTC).isoformat()
        if self._tipo == "humedad":
            ruido = self._azar.uniform(-1.5, 1.5)
            if self._escenario == "normal":
                # Se queda cerca del centro del rango sano.
                self._humedad += (55.0 - self._humedad) * 0.2 + ruido
                self._humedad = min(max(self._humedad, 42.0), 68.0)
            else:
                self._humedad += _PASO[self._escenario] + ruido
            self._humedad = self._recortar(self._humedad, 0.0, 100.0)
            carga["humedad_suelo_pct"] = self._humedad
        else:
            carga["temperatura_c"] = self._recortar(
                self._azar.gauss(22.0, 1.5), -10.0, 50.0
            )
            carga["humedad_relativa_pct"] = self._recortar(
                self._azar.gauss(55.0, 5.0), 0.0, 100.0
            )
        return carga


def _validar_url(url: str) -> str:
    partes = urlsplit(url)
    if partes.scheme not in {"http", "https"} or not partes.netloc:
        raise ValueError("url debe ser http:// o https:// con un servidor")
    return url.rstrip("/")


def enviar(
    url: str,
    credencial: str,
    carga: Mapping[str, object],
    *,
    abrir: Callable[..., object] = urllib.request.urlopen,
) -> tuple[int, dict[str, object]]:
    """Manda una lectura a ``POST <url>/lecturas``. Regresa el estado HTTP y
    el cuerpo de la respuesta (aunque sea un error 4xx o 5xx)."""
    peticion = urllib.request.Request(
        f"{_validar_url(url)}/lecturas",
        data=json.dumps(carga).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {credencial}",
        },
    )
    try:
        # El esquema ya es http o https (_validar_url): no hay file:// ni ftp://.
        with abrir(peticion, timeout=SEGUNDOS_DE_ESPERA) as respuesta:  # type: ignore[attr-defined]  # nosec B310
            return respuesta.status, json.loads(respuesta.read() or b"{}")
    except urllib.error.HTTPError as error:
        try:
            cuerpo = json.loads(error.read() or b"{}")
        except ValueError:
            cuerpo = {}
        return error.code, cuerpo


def _argumentos(argumentos: list[str] | None) -> argparse.Namespace:
    analizador = argparse.ArgumentParser(
        prog="python -m plantas.simulador.sensores",
        description="Simula un sensor y manda sus lecturas a la API.",
    )
    analizador.add_argument(
        "--url", required=True, help="p. ej. http://localhost:8000"
    )
    analizador.add_argument("--tipo", choices=TIPOS, default="humedad")
    analizador.add_argument(
        "--escenario", choices=ESCENARIOS, default="normal"
    )
    analizador.add_argument(
        "--cantidad", type=int, default=10, help=f"1 a {CANTIDAD_MAXIMA}"
    )
    analizador.add_argument(
        "--intervalo", type=float, default=1.0, help="segundos entre lecturas"
    )
    analizador.add_argument("--semilla", type=int, default=None)
    analizador.add_argument(
        "--sin-enviar",
        action="store_true",
        help="solo muestra las lecturas, no las manda",
    )
    return analizador.parse_args(argumentos)


def main(
    argumentos: list[str] | None = None,
    entorno: Mapping[str, str] | None = None,
    *,
    abrir: Callable[..., object] = urllib.request.urlopen,
    dormir: Callable[[float], None] = time.sleep,
) -> int:
    """Manda ``--cantidad`` lecturas. Termina con 1 si alguna falla."""
    datos = _argumentos(argumentos)
    entorno = os.environ if entorno is None else entorno
    if not 1 <= datos.cantidad <= CANTIDAD_MAXIMA:
        print(
            f"--cantidad debe estar entre 1 y {CANTIDAD_MAXIMA}",
            file=sys.stderr,
        )
        return 2
    if not 0 <= datos.intervalo <= 3600:
        print(
            "--intervalo debe estar entre 0 y 3600 segundos", file=sys.stderr
        )
        return 2
    credencial = entorno.get(VARIABLE_DE_LA_CREDENCIAL, "")
    if not credencial and not datos.sin_enviar:
        print(
            f"Falta la variable {VARIABLE_DE_LA_CREDENCIAL}", file=sys.stderr
        )
        return 2
    try:
        if not datos.sin_enviar:
            _validar_url(datos.url)
        generador = GeneradorDeLecturas(
            datos.tipo, escenario=datos.escenario, semilla=datos.semilla
        )
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2

    fallas = 0
    for numero in range(1, datos.cantidad + 1):
        carga = generador.siguiente()
        if datos.sin_enviar:
            print(f"#{numero} {json.dumps(carga)}")
        else:
            try:
                estado, cuerpo = enviar(
                    datos.url, credencial, carga, abrir=abrir
                )
            except OSError as error:
                # Solo el tipo: el mensaje puede traer la dirección o más.
                print(f"#{numero} sin respuesta ({type(error).__name__})")
                fallas += 1
            else:
                detalle = cuerpo.get("detalle", "")
                linea = f"#{numero} {json.dumps(carga)} -> {estado} {detalle}"
                print(linea.rstrip())
                fallas += estado >= 400
        if numero < datos.cantidad:
            dormir(datos.intervalo)
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
