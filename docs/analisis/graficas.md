# Tres gráficas con Matplotlib y su proceso de análisis (B16)

Este documento dice **qué se grafica, de dónde sale cada dato, qué se decidió
en el camino y qué falta**, para que cualquiera del equipo pueda explicarlo.

- Código: `api/plantas/analisis/graficas.py` (dibujo y preparación de los
  datos) y `api/plantas/datos/reportes.py` (las dos consultas a PostgreSQL).
- Pruebas: `api/tests/analisis/test_graficas.py`,
  `api/tests/datos/test_reportes.py` y
  `api/tests/datos/test_integracion_reportes.py` (contra PostgreSQL real).
- Imágenes con datos del sistema: `docs/graficas/` (generadas el 2026-12-04
  en el laboratorio con los datos de A13; ver «Resultado con datos reales»).
- Imágenes de ejemplo: `docs/graficas/ejemplo/`. **Son datos inventados**
  (semilla fija) y lo dicen al pie.

## Las tres preguntas

| # | Pregunta | Gráfica | Fuente |
|---|----------|---------|--------|
| 1 | ¿Qué plantas están más secas o más húmedas en promedio, y cuáles quedan fuera del rango de su especie? | Barras horizontales ordenadas de la más seca a la más húmeda; naranja si el promedio queda fuera del rango ideal de su especie | Lecturas de humedad del suelo (CSV limpio de B8, que viene de MongoDB) + `especie.humedad_ideal_min/max` (PostgreSQL) |
| 2 | ¿Qué plantas tienen más alertas de riego? | Barras horizontales apiladas: `humedad_baja` y `riego_pendiente` | Tabla `alerta` (PostgreSQL) |
| 3 | ¿Qué especies hay en cada región? | Barras horizontales agrupadas: una barra por región (Norte, Centro, Sur) en cada especie | Plantas activas + `especie` (PostgreSQL) |

Cada gráfica sale como PNG **y como CSV con los mismos números** (`01_…`,
`02_…`, `03_…`): la imagen no es la única forma de leerla.

## De dónde sale cada dato

PostgreSQL está partido por región (un nodo por región), así que se consulta
**una región a la vez** y los resultados se juntan en Python. Siempre se
filtra por `region_id` con un parámetro (nunca texto armado).

```sql
-- Plantas con su especie y su rango ideal (la vista no trae el apodo)
SELECT p.planta_id, p.especie_id, e.nombre_comun, e.humedad_ideal_min,
       e.humedad_ideal_max, p.estatus, p.humedad_actual
FROM vw_planta_reporte p JOIN especie e ON e.especie_id = p.especie_id
WHERE p.region_id = %s ORDER BY p.planta_id

-- Alertas de riego (pendientes y atendidas)
SELECT planta_id, tipo, estado FROM alerta
WHERE region_id = %s AND tipo IN ('humedad_baja', 'riego_pendiente')
ORDER BY fecha_generada, alerta_id
```

Las lecturas de humedad **no están en PostgreSQL**: salen del CSV limpio de
B8. B8 no tiene línea de comandos propia; se llama a su función
`limpiar_archivo` (ver «Cómo generarlas»). El CSV de entrada es el que genera
A13 (`lecturas_sensores.csv`, las mismas lecturas que se cargan en MongoDB).
Por eso la gráfica 1 recibe `--lecturas`.

### Con qué cuenta se consulta

Con **`plantas_reportes`** (grupo `plantas_lectura`, A7), no con la de la API.
Esa cuenta solo puede leer: no puede escribir ni ver usuarios ni el apodo de
las plantas. Su contraseña sale de `PG_PASS_REPORTES` del `.env`. La prueba de
integración comprueba que `UPDATE`, `DELETE` e `INSERT` reciben «permiso
denegado» y que `SELECT apodo FROM planta` también.

## Reglas de cada gráfica

**1. Humedad promedio por planta**

- Solo cuentan lecturas de tipo `humedad`; las de `ambiente` se ignoran.
- Solo plantas **activas** con al menos **5 lecturas** (con menos, un promedio
  engaña). Las lecturas de plantas que PostgreSQL no conoce o que no están
  activas no entran.
- Los valores atípicos **sí cuentan**: B8 solo los marca. Una planta que se
  seca de golpe es justo lo que se quiere ver.
- Se muestran las 15 más secas. «Fuera del rango» es estrictamente menor al
  mínimo o mayor al máximo de **su especie** (justo en el borde cuenta como
  dentro).

**2. Alertas de riego**

- `humedad_baja` y `riego_pendiente`, pendientes y atendidas juntas (es el
  historial de riego, no solo lo que sigue abierto).
- Las 10 plantas con más alertas; el empate se resuelve por id para que el
  mismo dato dé siempre la misma gráfica.

**3. Especies por región**

- Solo plantas **activas**. Las 8 especies con más plantas; siempre aparecen
  las tres regiones aunque una tenga cero (el cero se escribe).

## Decisiones que conviene saber explicar

- **Etiqueta «Especie · primeros 8 del id»** y nunca el apodo: el apodo es dato
  privado de la persona y las gráficas se van a la carpeta `docs/` del
  repositorio.
- **Barras horizontales** porque los nombres son largos y hay que ordenarlas;
  no hay doble eje ni se mezclan escalas.
- **Matplotlib sin `pyplot`**: se usa `Figure` + `FigureCanvasAgg`. `pyplot`
  guarda las figuras en un estado global y, si se generan muchas, se quedan en
  memoria; además no necesita pantalla, así que corre igual en el servidor.
- **PNG reproducible**: se guarda sin la marca de versión de Matplotlib, así que
  el mismo dato produce **el mismo archivo** (hay una prueba) y Git no registra
  cambios falsos. La escritura es atómica (archivo temporal y `os.replace`).
- **Todo o nada**: si a una gráfica no le alcanzan los datos no se escribe
  ninguna; un juego a medias confunde.
- **Un nodo caído no se esconde**: por omisión el comando falla. Con
  `--permitir-regiones-caidas` sigue y escribe **«SIN DATOS de: Centro»** al
  pie de las gráficas.
- **Colores**: azul `#257de0`, naranja `#f47230` y aqua `#00b894`, revisados con
  el validador de paletas (daltonismo: todas las parejas pasan). Naranja y
  aqua tienen menos de 3:1 de contraste con el blanco, por eso el valor va
  escrito en cada barra y hay tabla CSV. Texto en gris oscuro, nunca en el
  color de la serie. Barras de a lo sumo 24 px y 2 px de separación entre
  segmentos apilados.

## Cómo generarlas

Desde `api/`, con las direcciones de los nodos y `PG_PASS_REPORTES` en el
entorno (ver `.env.example`):

1. Limpiar el CSV de lecturas con B8 (desde `api/`; las comillas dobles por
   fuera y las simples por dentro funcionan en PowerShell):

   ```powershell
   python -c "from plantas.analisis.limpieza import limpiar_archivo; print(limpiar_archivo('../generados/a13/lecturas_sensores.csv', '../generados/a13/lecturas_limpias.csv', '../generados/a13/reporte_b8.json').a_diccionario())"
   ```

2. Generar las gráficas:

   ```powershell
   python -m plantas.analisis.graficas --lecturas ..\generados\a13\lecturas_limpias.csv --salida ..\docs\graficas
   ```

Opciones: `--regiones 1 2` (solo algunas), `--permitir-regiones-caidas`.
Para ver cómo quedan sin base de datos:

```powershell
python -m plantas.analisis.graficas --ejemplo --salida ..\docs\graficas\ejemplo
```

## Qué se probó y qué no

- Los números de cada gráfica se prueban con tablas pequeñas cuyo resultado se
  calcula a mano (bordes del rango, mínimo de lecturas, empates, topes,
  plantas inactivas o desconocidas).
- El dibujo se prueba sobre lo que hay en la figura (anchos de barra, colores,
  textos, leyenda, que ninguna barra pase de 24 px, el hueco entre segmentos).
- Las dos consultas se probaron contra un PostgreSQL 16 real **de mi equipo**
  con la cuenta `plantas_reportes` (7 pruebas de integración, que se saltan si
  no hay base).
- Las 7 pruebas de integración de B16 también corrieron en el laboratorio de
  Andrea contra los 3 nodos con los datos de A13 (con las otras pruebas de
  integración: 79 en OK y 3 saltadas por diseño, 2026-12-04).
- Cobertura de líneas: 99.8 % entre `graficas.py` y `reportes.py` (solo queda
  sin ejecutar `sys.exit(main())`). Se probaron 23 fallas metidas a propósito en el
  código y las 23 las detectó alguna prueba.

## Resultado con datos reales (2026-12-04)

Se generaron en el equipo de Andrea con el laboratorio de 3 nodos (A9, A15),
las consultas con la cuenta `plantas_reportes` y el CSV de A13 limpiado con B8
(100 571 filas de entrada y 98 671 de salida). Archivos: `docs/graficas/01_…`,
`02_…` y `03_…` (PNG y CSV con los mismos números). Las tres regiones
respondieron: el pie no dice «SIN DATOS».

- **Gráfica 1:** las 15 plantas más secas tienen promedios de 0.6 % a 2.3 % y
  todas quedan fuera del rango ideal de su especie. Es una característica de
  los datos sintéticos de A13 (hay plantas que se secan casi por completo) y no
  del dibujo.
- **Gráfica 2:** todas las plantas tienen 1 alerta, así que el orden es solo
  por id (el generador de A13 crea a lo más una alerta por planta). La consulta
  es correcta; el dato no da para un ranking.
- **Gráfica 3:** las 8 especies más frecuentes tienen de 1 460 a 1 993 plantas
  por región, y el Sur tiene menos (unas 1 500 contra unas 1 900 en el Norte),
  en línea con el reparto 36/36/28 % de D-01.
- **Revisión a ojo:** ninguna etiqueta se corta. La más larga («Planta del
  dinero (hiedra sueca) · 00015ad5») queda a 3 píxeles del borde izquierdo de
  la gráfica 2: justo. Con nombres más largos habría que ampliar el margen.

## Qué falta

- Las lecturas de la gráfica 1 salen del CSV de A13 limpiado con B8, no se
  leen de MongoDB.
- Para que la gráfica 2 sea informativa hacen falta más alertas **atendidas**
  por planta en el generador de A13 (el trigger solo impide dos pendientes del
  mismo tipo). Se le pide a Alexa.
