# A13 · Datos sintéticos (100 000 usuarios y 100 000 lecturas)

Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude), ver `docs/bitacora-ia.md`.

## Qué genera

`generar.py` crea, **siempre igual para la misma semilla**:

| Archivo | Qué es | Dónde se carga |
|---|---|---|
| `usuario_rN.csv`, `planta_rN.csv`, `sensor_rN.csv`, `cuidado_rN.csv`, `alerta_rN.csv` | El fragmento de la región N | Nodo primario de la región N (`db/12_cargar_datos.sql`) |
| `directorio_correo.csv` | Correo (HMAC) → región de cada usuario | Nodo escritor de las globales |
| `lecturas_limpias_rN.jsonl` | Lecturas sin errores, en el formato de B14 | MongoDB de la región N (`db/mongo/02_cargar_lecturas.js`) |
| `lecturas_sensores.csv` | Las mismas lecturas con **~3 % de errores a propósito** | Entrada de la limpieza de B8 (Andrea) |
| `conteos.json` | Qué se generó y la huella SHA-256 del CSV | Evidencia (`docs/evidencias/a13_conteos.json`) |

Todo sale en `generados/a13/` (no se sube a git: está en `.gitignore`).

## Cómo se reparte

1. **Usuarios por población (D-01 §11 a).** El estado de cada usuario se elige al azar con
   peso igual a la población del estado (`db/02_datos_base.sql`). Así cada región queda
   con su proporción (Norte 35.5 %, Centro 36.4 %, Sur 28.1 %).
2. **Plantas:** de 1 a 5 por usuario (35 % tiene una), con especies del catálogo de A20.
   El 90 % está activa.
3. **Sensores:** el 40 % de las plantas activas tiene sensor de humedad; de esas, el 35 %
   también tiene uno de ambiente.
4. **Cuidados:** de 0 a 8 por planta en los últimos 90 días. **Alertas:** a lo más una por
   planta (nunca dos pendientes del mismo tipo, como exige el trigger de A6).
5. **Lecturas:** 1 000 sensores (800 de humedad y 200 de ambiente) con 100 lecturas cada
   uno, una cada 15 minutos. La humedad cambia poco a poco dentro del rango de la
   especie y de vez en cuando cae de golpe: esos son atípicos de verdad, para que B8 los
   marque.

## Datos personales

Ningún dato es de una persona real. Los nombres son combinaciones al azar. Los correos
son `usuarioNNNNNN@ejemplo.com`. El `password_hash` no corresponde a ninguna contraseña,
así que nadie puede iniciar sesión con estos usuarios. Por eso los CSV se pueden
compartir dentro del equipo. Aun así no se suben a git (pesan unos 240 MB).

## Errores puestos en `lecturas_sensores.csv` (para B8)

Con la semilla 2026 se generan 100 571 filas. Al pasarlas por
`plantas.analisis.limpieza.limpiar_archivo` de Andrea (B8), cada error se detecta en su
motivo exacto:

| Error puesto | Cuántos | B8 lo reporta como |
|---|---:|---|
| región 7 | 288 | eliminada · `region_invalida` |
| fecha sin zona horaria | 280 | eliminada · `fecha_sin_zona` |
| fecha 800 días en el futuro | 227 | eliminada · `fecha_futura` |
| medida vacía | 265 | eliminada · `dato_faltante` |
| humedad 150 % o temperatura 85 °C | 269 | eliminada · `fuera_de_rango` |
| fila repetida igual | 277 | eliminada · `duplicado_exacto` |
| mismo sensor e instante, otro valor | 294 | eliminada · `duplicado_de_clave` |
| espacios en `tipo` | 261 | corregida · `espacios_sobrantes` |
| `tipo` en MAYÚSCULAS | 269 | corregida · `mayusculas_a_minusculas` |
| UUID en mayúsculas y con llaves | 292 | corregida · `uuid_normalizado` |
| coma decimal | 309 | corregida · `coma_decimal` |

Resultado: 100 571 filas de entrada, 98 671 de salida y 1 063 lecturas marcadas como
atípicas (no se borran).

## Uso

```powershell
# Desde la raíz del repo. La llave del HMAC sale de CORREO_HMAC_KEY en .env
# (iniciar_lab.ps1 -Datos ya la carga y corre todo esto solo).
python db\generador\generar.py --semilla 2026
```

Opciones: `--usuarios`, `--lecturas`, `--fecha-base` (fija, para que sea reproducible),
`--salida`.

* **Reproducible:** con la misma semilla los 21 archivos salen idénticos, byte por byte.
  Con otra semilla salen otros datos.
* Las lecturas **no dependen de la llave del HMAC**. Con la semilla 2026,
  `lecturas_sensores.csv` siempre tiene la huella
  `2b044bcc968667389c85b8e14e61b71cd65d31a1ed8453f0d8827e00c476e72c`.
  Con ella Andrea puede comprobar que limpia el mismo archivo.
* Solo usa la biblioteca estándar de Python 3.10 o más nueva: no hace falta instalar nada.
