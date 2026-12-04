-- =====================================================================
-- A20 · Catálogo de especies con fuente
-- PostgreSQL 16
-- Responsable: Alexa Yalee Sánchez Tejeda
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
-- Explicación completa y tabla: docs/datos/catalogo-especies.md
--
-- De dónde sale cada dato
--   * db/datos/especies_g837.csv guarda, sin cambiarlos, los códigos de
--     luz, riego, humedad del aire y temperatura mínima nocturna de:
--       Streich, A. M. (2007). Guide to Selecting Houseplants (G837).
--       University of Nebraska–Lincoln Extension.
--       https://extensionpubs.unl.edu/publication/g837/na/pdf/view
--   * La temperatura máxima (24 °C) sale de:
--       DelPrince, J. M. Care and Selection of Indoor Plants (P1012).
--       Mississippi State University Extension.
--       https://extension.msstate.edu/publications/care-selection-indoor-plants
--   * La conversión de códigos a % de humedad del suelo y a días de riego
--     es una REGLA DEL EQUIPO (la fuente no da números), escrita aquí y en
--     el documento. Cada especie guarda en `fuente` la fila exacta de G837.
--
-- Es una tabla GLOBAL: se corre SOLO en el nodo escritor de las globales
-- (D-01 §4) y llega a los otros nodos por la replicación de A11.
--   psql -U postgres -d plantas -f db/11_catalogo_especies.sql
-- (el CSV se lee desde /tmp/db/datos/, donde lo deja `docker cp db`).
-- Se puede correr varias veces: actualiza en lugar de duplicar.
-- =====================================================================

\set ON_ERROR_STOP on

SELECT current_setting('app.es_escritor_globales', true) = 'on' AS es_escritor \gset
\if :es_escritor
\else
    \echo 'ERROR: este nodo no es el escritor de las tablas globales; corre 11 solo en el escritor (ESCRITOR_GLOBALES).'
    \quit
\endif

BEGIN;
SET search_path TO app;

-- 1. Los datos tal como vienen en la fuente.
CREATE TEMP TABLE especie_fuente (
    nombre_comun       text NOT NULL,
    nombre_cientifico  text NOT NULL,
    nombre_en_fuente   text NOT NULL,
    botanico_en_fuente text NOT NULL,
    luz                text NOT NULL,   -- L, M, H o combinaciones (L-M, M-H, L-M-H)
    agua               text NOT NULL,   -- D, I, M o combinación (I-M)
    humedad            text NOT NULL,   -- L, M, H o combinación (aire)
    temp_noche_min_f   text NOT NULL    -- «62-65» o «55» (°F)
) ON COMMIT DROP;

\copy especie_fuente FROM '/tmp/db/datos/especies_g837.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

-- 2. Regla del equipo (docs/datos/catalogo-especies.md):
--    * Si la fuente da una combinación de códigos (I-M, L-M, M-H), se usa
--      el PRIMERO: el más seco o el de menos luz. Regar de menos es más
--      seguro que de más (P1012: el exceso de riego es la primera causa de
--      muerte de las plantas de interior).
--    * Agua -> % de humedad del suelo y días de riego:
--        D (dejar secar por completo)      10–30 %   cada 14 días
--        I (secar al tacto antes de regar) 30–50 %   cada 7 días
--        M (uniformemente húmedo)          50–70 %   cada 3 días
--    * Luz -> L: sombra, M: indirecta, H: directa.
--    * temp_min = el valor más bajo de la mínima nocturna, de °F a °C.
--    * temp_max = 24 °C (límite superior del rango diurno ideal de P1012).
WITH especie_convertida AS (
SELECT f.*,
       split_part(f.agua, '-', 1) AS agua_usada,
       split_part(f.luz,  '-', 1) AS luz_usada,
       round(((split_part(f.temp_noche_min_f, '-', 1)::numeric - 32) * 5 / 9), 1) AS temp_min_c
FROM especie_fuente f
)
INSERT INTO especie (nombre_comun, nombre_cientifico, humedad_ideal_min, humedad_ideal_max,
                     frecuencia_riego_dias, luz, temp_min, temp_max, cuidados, fuente)
SELECT c.nombre_comun,
       c.nombre_cientifico,
       CASE c.agua_usada WHEN 'D' THEN 10 WHEN 'I' THEN 30 WHEN 'M' THEN 50 END,
       CASE c.agua_usada WHEN 'D' THEN 30 WHEN 'I' THEN 50 WHEN 'M' THEN 70 END,
       CASE c.agua_usada WHEN 'D' THEN 14 WHEN 'I' THEN 7  WHEN 'M' THEN 3  END,
       CASE c.luz_usada  WHEN 'L' THEN 'sombra' WHEN 'M' THEN 'indirecta' WHEN 'H' THEN 'directa' END,
       c.temp_min_c,
       24.0,
       concat_ws(' ',
           CASE c.agua_usada
               WHEN 'D' THEN 'Dejar que la tierra se seque por completo entre riegos.'
               WHEN 'I' THEN 'Regar cuando la tierra se sienta seca al tacto.'
               WHEN 'M' THEN 'Mantener la tierra húmeda de forma pareja, sin encharcar.' END,
           CASE c.luz_usada
               WHEN 'L' THEN 'Tolera poca luz (lejos de la ventana).'
               WHEN 'M' THEN 'Luz brillante sin sol directo.'
               WHEN 'H' THEN 'Junto a una ventana soleada o con mucha luz.' END,
           CASE split_part(c.humedad, '-', 1)
               WHEN 'L' THEN 'Humedad del aire baja (25–30 %).'
               WHEN 'M' THEN 'Humedad del aire media (30–50 %).'
               WHEN 'H' THEN 'Humedad del aire alta (más de 50 %): rociar o usar charola con piedras y agua.' END,
           format('No dejar por debajo de %s °C en la noche.', c.temp_min_c)),
       format('Streich, A. M. (2007). Guide to Selecting Houseplants (G837). University of Nebraska–Lincoln Extension. '
              'https://extensionpubs.unl.edu/publication/g837/na/pdf/view — fila «%s» (%s): luz %s, agua %s, humedad %s, '
              'mínima nocturna %s °F. Temperatura máxima: DelPrince, J. M., Care and Selection of Indoor Plants (P1012), '
              'Mississippi State University Extension, rango diurno ideal 18–24 °C. Conversión a %% y días: regla del equipo '
              '(docs/datos/catalogo-especies.md).',
              c.nombre_en_fuente, c.botanico_en_fuente, c.luz, c.agua, c.humedad, c.temp_noche_min_f)
FROM especie_convertida c
ON CONFLICT (nombre_cientifico) DO UPDATE
   SET nombre_comun          = EXCLUDED.nombre_comun,
       humedad_ideal_min     = EXCLUDED.humedad_ideal_min,
       humedad_ideal_max     = EXCLUDED.humedad_ideal_max,
       frecuencia_riego_dias = EXCLUDED.frecuencia_riego_dias,
       luz                   = EXCLUDED.luz,
       temp_min              = EXCLUDED.temp_min,
       temp_max              = EXCLUDED.temp_max,
       cuidados              = EXCLUDED.cuidados,
       fuente                = EXCLUDED.fuente;

COMMIT;

SELECT count(*) AS especies_en_catalogo FROM app.especie;
