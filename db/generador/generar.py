"""A13 · Generador reproducible de datos sintéticos para el laboratorio.

Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude),
ver docs/bitacora-ia.md. Explicación completa en db/generador/README.md.

Genera, con una SEMILLA (mismo resultado siempre):

* 100 000 usuarios repartidos en los 32 estados en proporción a su
  población (db/02_datos_base.sql, opción B de D-01), con sus plantas,
  sensores, cuidados, alertas y su fila del directorio de correos.
  Un CSV por tabla y por región, listo para cargar con cargar_datos.sql.
* lecturas_sensores.csv: 100 000 lecturas con las columnas de B7
  (api/plantas/datos/lecturas_archivo.py) y con errores puestos a propósito
  para la limpieza de B8.
* lecturas_limpias_r<N>.jsonl: las mismas lecturas sin errores, por región,
  para cargar en el MongoDB de cada región (A15).
* conteos.json: lo que se generó, para comprobar la carga.

Ningún dato es de una persona real: nombres combinados al azar, correos
de ejemplo.com y un password_hash que no corresponde a ninguna contraseña
(nadie puede iniciar sesión con estos usuarios).

Uso (desde la raíz del repo; solo necesita Python 3.10 o más nuevo):
    python db/generador/generar.py --semilla 2026
La llave del HMAC del correo sale de CORREO_HMAC_KEY (la misma que usa la
API) o de --clave-hmac.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import json
import os
import random
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
COLUMNAS_LECTURAS = (  # B7: api/plantas/datos/lecturas_archivo.py
    "sensor_id", "planta_id", "region_id", "tipo", "timestamp",
    "humedad_suelo_pct", "temperatura_c", "humedad_relativa_pct",
)
NOMBRES = ("Ana", "Luis", "María", "José", "Sofía", "Diego", "Valeria", "Carlos", "Fernanda",
           "Jorge", "Daniela", "Miguel", "Camila", "Andrés", "Lucía", "Ricardo", "Paola", "Emilio",
           "Regina", "Héctor", "Ximena", "Raúl", "Natalia", "Iván", "Renata", "Óscar", "Mariana",
           "Arturo", "Itzel", "Tomás")
APELLIDOS = ("García", "Hernández", "López", "Martínez", "González", "Pérez", "Rodríguez",
             "Sánchez", "Ramírez", "Cruz", "Flores", "Gómez", "Morales", "Vázquez", "Reyes",
             "Jiménez", "Torres", "Díaz", "Gutiérrez", "Ruiz", "Mendoza", "Aguilar", "Ortiz",
             "Castillo", "Romero", "Medina", "Chávez", "Ramos", "Herrera", "Domínguez")
APODOS = ("de la sala", "del balcón", "de la cocina", "del patio", "de la entrada", "del baño",
          "de la oficina", "del escritorio", "de la ventana", "de la recámara")
ESPACIOS = (("casa", 50), ("departamento", 30), ("oficina", 10), ("patio", 10))
TIPOS_CUIDADO = (("riego", 60), ("fertilizado", 15), ("poda", 12), ("trasplante", 5), ("otro", 8))


def uuid_de(rng: random.Random) -> str:
    """UUID v4 reproducible (sale del generador con semilla, no del sistema)."""
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def iso(momento: datetime) -> str:
    return momento.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def elegir(rng: random.Random, opciones: tuple[tuple[str, int], ...]) -> str:
    return rng.choices([o for o, _ in opciones], weights=[p for _, p in opciones])[0]


def leer_estados() -> list[tuple[int, str, int, int]]:
    """(estado_id, nombre, region_id, población) desde db/02_datos_base.sql."""
    texto = (RAIZ / "db" / "02_datos_base.sql").read_text(encoding="utf-8")
    filas = re.findall(r"\(\s*(\d+),\s*'([^']+)',\s*([123]),\s*(\d+)\)", texto)
    estados = [(int(e), n, int(r), int(p)) for e, n, r, p in filas]
    if len(estados) != 32:
        raise SystemExit(f"Se esperaban 32 estados en 02_datos_base.sql y hay {len(estados)}")
    return estados


def leer_especies() -> list[dict[str, str]]:
    """Catálogo de A20 (db/datos/especies_g837.csv) con su rango de humedad."""
    rangos = {"D": (10, 30), "I": (30, 50), "M": (50, 70)}  # regla de A20
    especies = []
    with open(RAIZ / "db" / "datos" / "especies_g837.csv", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            fila["humedad"] = rangos[fila["agua"].split("-")[0]]
            especies.append(fila)
    return especies


class Escritores:
    """Un CSV por tabla y región: usuario_r1.csv, planta_r2.csv, ..."""

    def __init__(self, carpeta: Path) -> None:
        self.carpeta = carpeta
        self._abiertos: dict[str, tuple[object, csv.writer]] = {}
        self.conteos: Counter[str] = Counter()

    def fila(self, nombre: str, valores: list[object]) -> None:
        if nombre not in self._abiertos:
            archivo = open(self.carpeta / f"{nombre}.csv", "w", encoding="utf-8", newline="")
            self._abiertos[nombre] = (archivo, csv.writer(archivo))
        self._abiertos[nombre][1].writerow(["" if v is None else v for v in valores])
        self.conteos[nombre] += 1

    def cerrar(self) -> None:
        for archivo, _ in self._abiertos.values():
            archivo.close()


def generar(semilla: int, usuarios: int, lecturas: int, fecha_base: datetime,
            clave_hmac: bytes, carpeta: Path) -> dict[str, object]:
    rng = random.Random(semilla)
    estados = leer_estados()
    especies = leer_especies()
    carpeta.mkdir(parents=True, exist_ok=True)
    w = Escritores(carpeta)
    sensores_humedad: list[tuple[str, str, int, tuple[int, int]]] = []
    sensores_ambiente: list[tuple[str, str, int]] = []
    usuarios_por_region: Counter[int] = Counter()

    # Estado de cada usuario, en proporción a la población (D-01 §11 a).
    pesos = [p for *_, p in estados]
    elegidos = rng.choices(estados, weights=pesos, k=usuarios)

    for n, (estado_id, _, region, _) in enumerate(elegidos, start=1):
        r = f"r{region}"
        usuario_id = uuid_de(rng)
        correo = f"usuario{n:06d}@ejemplo.com"
        registro = fecha_base - timedelta(days=rng.randint(30, 700), seconds=rng.randint(0, 86399))
        w.fila(f"usuario_{r}", [
            region, usuario_id, rng.choice(NOMBRES),
            f"{rng.choice(APELLIDOS)} {rng.choice(APELLIDOS)}", correo,
            "scrypt$sintetico$" + hashlib.sha256(f"{semilla}:{n}".encode()).hexdigest(),
            "admin" if n <= 3 else "usuario", estado_id, "t", iso(registro), iso(registro)])
        correo_hmac = hmac.new(clave_hmac, correo.encode(), hashlib.sha256).hexdigest()
        w.fila("directorio_correo", [correo_hmac, region, usuario_id, iso(registro)])
        usuarios_por_region[region] += 1

        for _ in range(rng.choices((1, 2, 3, 4, 5), weights=(35, 30, 20, 10, 5))[0]):
            especie = rng.choice(especies)
            planta_id = uuid_de(rng)
            alta = registro + timedelta(days=rng.randint(0, 25))
            activa = rng.random() < 0.9
            con_sensor = activa and rng.random() < 0.4
            humedad_actual = ultima = None
            minimo, maximo = especie["humedad"]
            if con_sensor:
                humedad_actual = round(rng.uniform(max(0, minimo - 15), min(100, maximo + 15)), 2)
                ultima = iso(fecha_base - timedelta(minutes=rng.randint(1, 180)))
            w.fila(f"planta_{r}", [
                region, planta_id, usuario_id, especie["nombre_cientifico"],
                f"{especie['nombre_comun']} {rng.choice(APODOS)}", elegir(rng, ESPACIOS),
                rng.choice(APODOS)[3:].capitalize() if rng.random() < 0.6 else None,
                (alta - timedelta(days=rng.randint(0, 200))).date().isoformat(),
                "activa" if activa else rng.choice(("fallecida", "regalada")),
                humedad_actual, ultima, iso(alta), iso(alta)])

            if con_sensor:
                sensor_id = uuid_de(rng)
                w.fila(f"sensor_{r}", [region, sensor_id, planta_id, "humedad", None, "t", "t", iso(alta)])
                sensores_humedad.append((sensor_id, planta_id, region, (minimo, maximo)))
                if rng.random() < 0.35:
                    sensor_amb = uuid_de(rng)
                    w.fila(f"sensor_{r}", [region, sensor_amb, planta_id, "ambiente", None, "t", "t", iso(alta)])
                    sensores_ambiente.append((sensor_amb, planta_id, region))

            for _ in range(rng.randint(0, 8)):
                tipo = elegir(rng, TIPOS_CUIDADO)
                cuando = fecha_base - timedelta(days=rng.randint(0, 90), minutes=rng.randint(0, 1439))
                w.fila(f"cuidado_{r}", [
                    region, uuid_de(rng), planta_id, tipo, iso(max(cuando, alta)),
                    rng.randint(100, 800) if tipo == "riego" and rng.random() < 0.8 else None,
                    "Generado por A13" if rng.random() < 0.05 else None])

            # Alertas: a lo más una pendiente por tipo (como lo deja el trigger de A6).
            if activa and rng.random() < 0.3:
                tipo = rng.choice(("humedad_baja", "humedad_alta", "riego_pendiente"))
                generada = fecha_base - timedelta(days=rng.randint(0, 60))
                generada = max(generada, alta)
                pendiente = rng.random() < 0.25
                w.fila(f"alerta_{r}", [
                    region, uuid_de(rng), planta_id, tipo,
                    f"{especie['nombre_comun']}: alerta de {tipo.replace('_', ' ')} (dato sintético)",
                    iso(generada), "pendiente" if pendiente else "atendida",
                    None if pendiente else iso(generada + timedelta(hours=rng.randint(1, 72)))])
    w.cerrar()

    # ------------------------------------------------------------------
    # Lecturas: limpias (MongoDB, A15) y con errores (CSV para B8).
    # ------------------------------------------------------------------
    limpias = []
    muestra_h = rng.sample(sensores_humedad, k=min(800, len(sensores_humedad)))
    muestra_a = rng.sample(sensores_ambiente, k=min(200, len(sensores_ambiente)))
    por_sensor = max(1, lecturas // (len(muestra_h) + len(muestra_a)))
    inicio = fecha_base - timedelta(minutes=15 * por_sensor)
    for sensor_id, planta_id, region, (minimo, maximo) in muestra_h:
        valor = rng.uniform(minimo, maximo)
        for k in range(por_sensor):
            valor = min(100.0, max(0.0, valor + rng.uniform(-1.5, 1.2)))
            if rng.random() < 0.004:  # caída brusca: atípico real (B8 lo marca, no lo borra)
                valor = max(0.0, valor - rng.uniform(25, 40))
            limpias.append({"sensor_id": sensor_id, "planta_id": planta_id, "region_id": region,
                            "tipo": "humedad", "timestamp": inicio + timedelta(minutes=15 * k),
                            "humedad_suelo_pct": round(valor, 2)})
    for sensor_id, planta_id, region in muestra_a:
        t, h = rng.uniform(17, 27), rng.uniform(35, 65)
        for k in range(por_sensor):
            t = min(60.0, max(-20.0, t + rng.uniform(-0.4, 0.4)))
            h = min(100.0, max(0.0, h + rng.uniform(-1.0, 1.0)))
            limpias.append({"sensor_id": sensor_id, "planta_id": planta_id, "region_id": region,
                            "tipo": "ambiente", "timestamp": inicio + timedelta(minutes=15 * k),
                            "temperatura_c": round(t, 2), "humedad_relativa_pct": round(h, 2)})
    limpias = limpias[:lecturas]

    # JSONL por región para MongoDB (formato de B14: _id = sensor|milisegundos).
    archivos_mongo = {r: open(carpeta / f"lecturas_limpias_r{r}.jsonl", "w", encoding="utf-8") for r in (1, 2, 3)}
    for lec in limpias:
        doc = {k: v for k, v in lec.items() if k != "timestamp"}
        ms = int(lec["timestamp"].timestamp() * 1000)
        doc["_id"] = f"{lec['sensor_id']}|{ms}"
        doc["timestamp"] = {"$date": iso(lec["timestamp"]).replace("Z", ".000Z")}
        archivos_mongo[lec["region_id"]].write(json.dumps(doc, ensure_ascii=False) + "\n")
    for f in archivos_mongo.values():
        f.close()

    # CSV para B8: las mismas lecturas, con ~3 % de errores a propósito.
    errores: Counter[str] = Counter()
    filas_csv = []
    for lec in limpias:
        fila = {c: "" for c in COLUMNAS_LECTURAS}
        fila.update({k: (iso(v) if k == "timestamp" else v) for k, v in lec.items()})
        if rng.random() < 0.03:
            defecto = rng.choice(("dato_faltante", "tipo_mayusculas", "uuid_mayusculas", "coma_decimal",
                                  "fuera_de_rango", "fecha_sin_zona", "fecha_futura", "region_invalida",
                                  "espacios", "duplicado_exacto", "duplicado_de_clave"))
            errores[defecto] += 1
            medida = "humedad_suelo_pct" if lec["tipo"] == "humedad" else "temperatura_c"
            if defecto == "dato_faltante":
                fila[medida] = ""
            elif defecto == "tipo_mayusculas":
                fila["tipo"] = fila["tipo"].upper()
            elif defecto == "uuid_mayusculas":
                fila["sensor_id"] = "{" + fila["sensor_id"].upper() + "}"
            elif defecto == "coma_decimal":
                fila[medida] = str(fila[medida]).replace(".", ",")
            elif defecto == "fuera_de_rango":
                fila[medida] = 150 if medida == "humedad_suelo_pct" else 85
            elif defecto == "fecha_sin_zona":
                fila["timestamp"] = fila["timestamp"].rstrip("Z")
            elif defecto == "fecha_futura":
                fila["timestamp"] = iso(lec["timestamp"] + timedelta(days=800))
            elif defecto == "region_invalida":
                fila["region_id"] = 7
            elif defecto == "espacios":
                fila["tipo"] = f"  {fila['tipo']} "
            elif defecto == "duplicado_exacto":
                filas_csv.append(dict(fila))
            elif defecto == "duplicado_de_clave":
                otra = dict(fila)
                otra[medida] = round(float(fila[medida]) + 0.5, 2)
                filas_csv.append(otra)
        filas_csv.append(fila)
    with open(carpeta / "lecturas_sensores.csv", "w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUMNAS_LECTURAS)
        escritor.writeheader()
        escritor.writerows(filas_csv)

    poblacion = Counter()
    for _, _, region, pob in estados:
        poblacion[region] += pob
    total_pob = sum(poblacion.values())
    conteos = {
        "semilla": semilla,
        "fecha_base": iso(fecha_base),
        "usuarios": usuarios,
        "por_tabla_y_region": dict(sorted(w.conteos.items())),
        "usuarios_por_region": {str(r): usuarios_por_region[r] for r in (1, 2, 3)},
        "porcentaje_usuarios": {str(r): round(100 * usuarios_por_region[r] / usuarios, 2) for r in (1, 2, 3)},
        "porcentaje_poblacion": {str(r): round(100 * poblacion[r] / total_pob, 2) for r in (1, 2, 3)},
        "lecturas_limpias_por_region": dict(Counter(str(l["region_id"]) for l in limpias)),
        "lecturas_csv_filas": len(filas_csv),
        "errores_puestos_en_csv": dict(sorted(errores.items())),
        "sha256_lecturas_csv": hashlib.sha256((carpeta / "lecturas_sensores.csv").read_bytes()).hexdigest(),
    }
    (carpeta / "conteos.json").write_text(json.dumps(conteos, ensure_ascii=False, indent=2), encoding="utf-8")
    return conteos


def main() -> None:
    p = argparse.ArgumentParser(description="A13: genera los datos sintéticos del laboratorio.")
    p.add_argument("--semilla", type=int, default=2026)
    p.add_argument("--usuarios", type=int, default=100_000)
    p.add_argument("--lecturas", type=int, default=100_000)
    p.add_argument("--fecha-base", default="2026-12-01T00:00:00Z",
                   help="Instante de referencia (fijo para que sea reproducible)")
    p.add_argument("--clave-hmac", default=os.environ.get("CORREO_HMAC_KEY", ""),
                   help="Llave del HMAC del correo (por omisión CORREO_HMAC_KEY)")
    p.add_argument("--salida", type=Path, default=RAIZ / "generados" / "a13")
    a = p.parse_args()
    if not a.clave_hmac:
        raise SystemExit("Falta la llave del HMAC: define CORREO_HMAC_KEY en .env o usa --clave-hmac")
    base = datetime.fromisoformat(a.fecha_base.replace("Z", "+00:00"))
    c = generar(a.semilla, a.usuarios, a.lecturas, base, a.clave_hmac.encode(), a.salida)
    print(json.dumps({k: c[k] for k in ("semilla", "usuarios_por_region", "porcentaje_usuarios",
                                       "porcentaje_poblacion", "lecturas_csv_filas")}, ensure_ascii=False))
    print(f"Listo: archivos en {a.salida}")


if __name__ == "__main__":
    main()
