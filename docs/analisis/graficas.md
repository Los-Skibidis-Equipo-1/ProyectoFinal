# Tres gráficas con Matplotlib y su proceso de análisis (B16)

Este documento dice **qué se grafica, de dónde sale cada dato, qué se decidió
en el camino y qué falta**, para que cualquiera del equipo pueda explicarlo.

- Código: `api/plantas/analisis/graficas.py` (dibujo y preparación de los
  datos) y `api/plantas/datos/reportes.py` (las dos consultas a PostgreSQL).
- Pruebas: `api/tests/analisis/test_graficas.py`,
  `api/tests/datos/test_reportes.py` y
  `api/tests/datos/test_integracion_reportes.py` (contra PostgreSQL real).
- Imágenes de ejemplo: `docs/graficas/ejemplo/`. **Son datos inventados**
  (semilla fija) y lo dicen al pie. Las imágenes con datos reales se generan
  en el laboratorio (ver «Qué falta»).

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
- Cobertura de líneas: 99.8 % entre `graficas.py` y `reportes.py` (solo queda
  sin ejecutar `sys.exit(main())`). Se probaron 23 fallas metidas a propósito en el
  código y las 23 las detectó alguna prueba.

## Qué falta (por eso este issue se deja abierto)

- Las imágenes de `docs/graficas/ejemplo/` **no son resultados del sistema**.
  El criterio «salen de consultas reales» se cumple cuando se corra el comando
  de arriba en el laboratorio, con los tres nodos arriba y datos reales: eso
  depende de los nodos (A9/A15) y de las lecturas de A13 (Alexa).
- Las lecturas de la gráfica 1 salen del CSV de A13 limpiado con B8, no se
  leen de MongoDB. Con los datos de A13 la gráfica 2 sale con todas las
  plantas en 1 alerta (el generador crea a lo más una por planta), así que el
  orden es solo por id: para que sea informativa hacen falta más alertas
  atendidas por planta.
- Al correrlo con datos reales hay que revisar a ojo que ninguna etiqueta se
  corte (los nombres de especie más largos).
