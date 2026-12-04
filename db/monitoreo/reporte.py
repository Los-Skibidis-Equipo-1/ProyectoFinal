"""A16 · Reporte de monitoreo a partir de las muestras JSON.

Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude),
ver docs/bitacora-ia.md. Lo llama db/monitoreo/monitorear.ps1.

Cada muestra es un archivo ``a16_<etiqueta>_<nodo>.json`` con lo que devuelve
``monitoreo.fn_muestra()`` (PostgreSQL) y, si hay, ``a16_<etiqueta>_mongo_<nodo>.json``
con las estadísticas del MongoDB de esa región.

    python reporte.py CARPETA ETIQUETA                 estado actual
    python reporte.py CARPETA ETIQUETA --antes OTRA    crecimiento de OTRA a ETIQUETA

Escribe Markdown en la salida estándar. Solo biblioteca estándar.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

NODOS = ("norte", "centro", "sur")


def tam(b: float | int | None) -> str:
    if b is None:
        return "-"
    b = float(b)
    for unidad in ("B", "kB", "MB", "GB"):
        if abs(b) < 1024 or unidad == "GB":
            return f"{b:.0f} {unidad}" if unidad == "B" else f"{b:.1f} {unidad}"
        b /= 1024
    return f"{b:.1f} GB"


def num(n: float | int | None) -> str:
    return "-" if n is None else f"{int(n):,}".replace(",", " ")


def barra(valor: float, maximo: float, ancho: int = 20) -> str:
    if maximo <= 0 or valor <= 0:
        return ""
    return "█" * max(1, round(ancho * valor / maximo))


def leer(carpeta: Path, etiqueta: str) -> dict[str, dict]:
    muestras = {}
    for nodo in NODOS:
        pg = carpeta / f"a16_{etiqueta}_{nodo}.json"
        if pg.exists():
            muestras[nodo] = {"pg": json.loads(pg.read_text(encoding="utf-8-sig"))}
            mg = carpeta / f"a16_{etiqueta}_mongo_{nodo}.json"
            if mg.exists():
                muestras[nodo]["mongo"] = json.loads(mg.read_text(encoding="utf-8-sig"))
    if not muestras:
        raise SystemExit(f"No hay muestras a16_{etiqueta}_<nodo>.json en {carpeta}")
    return muestras


def estado(muestras: dict[str, dict], etiqueta: str) -> list[str]:
    out = [f"## Estado de los nodos ({etiqueta})", "",
           "| Nodo | Regiones | Encendido | TLS | Escritor globales | Conexiones (con TLS) | Base | WAL | Aciertos de caché |",
           "|---|---|---|---|---|---|---|---|---|"]
    for nodo, m in muestras.items():
        pg = m["pg"]; n = pg["nodo"]; b = pg["base"]
        total = sum(c["conexiones"] for c in pg["conexiones"])
        tls = sum(c["con_tls"] for c in pg["conexiones"])
        out.append(f"| {nodo} | {n['regiones_locales']} | {n['tiempo_encendido']} | {n['tls']} | "
                   f"{'sí' if n['escritor_globales'] else 'no'} | {total} de {n['max_conexiones']} ({tls}) | "
                   f"{tam(b['bytes'])} | {tam(b['wal_bytes'])} | {b['aciertos_cache']} % |")
    out += ["", "### Conexiones por cuenta", "", "| Nodo | Cuenta | Estado | Conexiones | Con TLS |", "|---|---|---|---|---|"]
    for nodo, m in muestras.items():
        for c in m["pg"]["conexiones"]:
            out.append(f"| {nodo} | {c['cuenta']} | {c['estado']} | {c['conexiones']} | {c['con_tls']} |")
    out += ["", "### Replicación", "",
            "| Nodo | Sentido | Nombre | Estado | Retraso / WAL retenido | Sin mensajes desde | TLS |", "|---|---|---|---|---|---|---|"]
    alertas = []
    for nodo, m in muestras.items():
        for r in m["pg"]["replicacion"]:
            out.append(f"| {nodo} | {r['sentido']} | {r['nombre']} | {r['estado']} | {tam(r['retraso_bytes'])} | "
                       f"{r['sin_mensajes_desde'] or '-'} | {'-' if r['tls'] is None else ('sí' if r['tls'] else 'NO')} |")
            if r["estado"] in ("sin proceso", "INACTIVO (retiene WAL)"):
                alertas.append(f"{nodo}: {r['sentido']} `{r['nombre']}` {r['estado']}")
            if r["sentido"] == "slot" and (r["retraso_bytes"] or 0) > 1024 ** 3:
                alertas.append(f"{nodo}: el slot `{r['nombre']}` retiene más de 1 GB de WAL")
    out += ["", "### Avisos", ""] + ([f"- ⚠️ {a}" for a in alertas] or ["- Ninguno: todas las copias y suscripciones están activas."])
    return out


def crecimiento(antes: dict[str, dict], despues: dict[str, dict], e_antes: str, e_despues: str) -> list[str]:
    out = [f"## Crecimiento del almacenamiento ({e_antes} → {e_despues})", ""]
    resumen = ["| Nodo | Base antes | Base después | Crecimiento | |", "|---|---|---|---|---|"]
    crec = {n: despues[n]["pg"]["base"]["bytes"] - antes[n]["pg"]["base"]["bytes"] for n in despues if n in antes}
    maximo = max(crec.values(), default=0)
    for nodo, d in crec.items():
        resumen.append(f"| {nodo} | {tam(antes[nodo]['pg']['base']['bytes'])} | {tam(despues[nodo]['pg']['base']['bytes'])} | "
                       f"+{tam(d)} | {barra(d, maximo)} |")
    out += resumen + [""]
    for nodo in despues:
        if nodo not in antes:
            continue
        a = {t["tabla"]: t for t in antes[nodo]["pg"]["tablas"]}
        filas = []
        for t in despues[nodo]["pg"]["tablas"]:
            x = a.get(t["tabla"], {"filas": 0, "bytes_total": 0})
            filas.append((t["bytes_total"] - x["bytes_total"], t, x))
        filas.sort(key=lambda f: -f[0])
        tope = max((f[0] for f in filas), default=0)
        out += [f"### {nodo}", "", "| Tabla | Filas antes | Filas después | Tamaño antes | Tamaño después | Crecimiento | |",
                "|---|---|---|---|---|---|---|"]
        for d, t, x in filas:
            if d == 0 and t["filas"] == x["filas"]:
                continue
            out.append(f"| {t['tabla']} | {num(x['filas'])} | {num(t['filas'])} | {tam(x['bytes_total'])} | "
                       f"{tam(t['bytes_total'])} | +{tam(d)} | {barra(d, tope)} |")
        if "mongo" in despues[nodo]:
            mb, ma = despues[nodo]["mongo"], antes[nodo].get("mongo", {})
            out.append(f"| *MongoDB* lectura_sensor | {num(ma.get('documentos'))} | {num(mb.get('documentos'))} | "
                       f"{tam(ma.get('bytes_total'))} | {tam(mb.get('bytes_total'))} | "
                       f"+{tam(mb.get('bytes_total', 0) - ma.get('bytes_total', 0))} | |")
        out.append("")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="A16: reporte de monitoreo")
    p.add_argument("carpeta", type=Path)
    p.add_argument("etiqueta")
    p.add_argument("--antes", help="etiqueta de la muestra anterior, para el crecimiento")
    a = p.parse_args()
    despues = leer(a.carpeta, a.etiqueta)
    lineas = ["# A16 · Monitoreo de los nodos", ""]
    lineas += estado(despues, a.etiqueta) + [""]
    if a.antes:
        lineas += crecimiento(leer(a.carpeta, a.antes), despues, a.antes, a.etiqueta)
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lineas))


if __name__ == "__main__":
    main()
