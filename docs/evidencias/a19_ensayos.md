# A19 · Ensayo de la prueba de falla en vivo

Responsable: Alexa Yalee Sánchez Tejeda (issue #19). IA: asistido (Claude), ver `docs/bitacora-ia.md`.

**Listo cuando:** se hace sin tropiezos dos veces seguidas.

## Cómo se ensayó

En el laboratorio de 3 nodos (`db/lab`) se corrió `db/lab/ensayo_a12.ps1` **dos veces seguidas**. El script hace la misma demostración que el guion de A12 (`docs/evidencias/a12_guion.md`):

- **Escenario 1, pérdida de nodo:**
  1. Se apaga Centro.
  2. `promover.sh` pide el quórum de 2 de 3 nodos y Sur pasa a atender la región 2.
  3. Centro se vuelve a encender.
  4. `reincorporar.sh` lo deja como copia y se comprueba que recibió lo escrito durante la caída.
- **Escenario 2, partición de red:**
  1. Se aísla Centro sin apagarlo y alguien le escribe estando aislado.
  2. Se promueve Sur.
  3. Se repara la red y Centro se reincorpora.
  4. Se comprueba que lo escrito en el nodo aislado se descartó y nunca llegó a Sur, es decir, que no hubo dos primarios.

Cada escenario parte de un laboratorio recién instalado (`iniciar_lab.ps1`, con A9 y A11 en OK).

## Resultado

| | Corrida 1 | Corrida 2 |
|---|---|---|
| Evidencia | `a19_ensayo_1.txt` | `a19_ensayo_2.txt` |
| Inicio | 2026-12-06 10:24 | 2026-12-06 10:27 |
| Duración total | 2.8 min | 2.9 min |
| Pasos con OK | 11 | 11 |
| Errores | 0 | 0 |
| Final | «ENSAYO DE A12 COMPLETO» | «ENSAYO DE A12 COMPLETO» |

Las líneas con `ERROR: new row violates row-level security` que aparecen dentro de pasos marcados `OK` son el resultado **esperado**: la copia rechaza las escrituras de la API.

### Tiempos de cada paso (para D-01 §8)

| Paso | Corrida 1 | Corrida 2 |
|---|---|---|
| Promoción por pérdida de nodo (3 rondas de quórum) | 29 s | 29 s |
| Reincorporación del nodo que regresa | 3 s | 3 s |
| Detección de la partición por el tercer nodo (`wal_sender_timeout` = 15 s) | 9 s | 11 s |
| Promoción durante la partición | 25 s | 33 s |
| Reincorporación después de la partición | 3 s | 3 s |

Es decir, la región caída vuelve a aceptar escrituras **en menos de 35 segundos** después de pedir la promoción. Lo que el nodo caído confirmó sin alcanzar a replicarlo se pierde, como declara D-01 §8 (RPO > 0). En el escenario 2 se comprobó con la escritura hecha en el nodo aislado.

## Antes de las dos corridas buenas

La primera vez que se intentó, el ensayo no arrancó: el `.env` de la computadora de Alexa había regresado a una versión anterior y le faltaba `MONGO_PASS_API`. Se recuperó la versión buena del historial de versiones de OneDrive y se recrearon los contenedores del laboratorio. Después de eso, las dos corridas seguidas salieron sin tropiezos.

**Para la presentación:** antes de empezar, revisar que el `.env` tenga todas las variables:

```powershell
powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1
```

Este comando se detiene y dice qué falta.

## Para la presentación ante los profesores

- **Demostración principal:** el guion manual de `a12_guion.md`, paso por paso, explicando cada uno.
- **Plan B:** si algo se traba, se corre `ensayo_a12.ps1` y se muestra que llega a «COMPLETO» en unos 3 minutos.
- **Nodos reales por la VPN (A10 y A14):** solo si los profesores lo piden. Los scripts son los mismos; cambian las direcciones.
