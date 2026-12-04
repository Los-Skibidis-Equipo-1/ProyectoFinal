-- =====================================================================
-- A20 · Pruebas del catálogo de especies
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
--
-- Se puede correr en CUALQUIER nodo: en el escritor comprueba lo que se
-- cargó y en los otros dos, que llegó por la replicación (A11).
--   psql -U postgres -d plantas -f db/tests/a20_pruebas_catalogo.sql
-- Solo lee: no cambia nada.
-- =====================================================================

\set ON_ERROR_STOP on
\pset tuples_only on
SET search_path TO app;
\ir _ayudantes.sql

-- En los nodos que no son el escritor, espera a que llegue por la replicación.
SELECT pg_temp.espera('01 el catálogo tiene 30 especies o más',
       'SELECT count(*) >= 30 FROM app.especie', 30);
SELECT pg_temp.verifica('02 cada especie tiene fuente, con la fila exacta de G837',
       NOT EXISTS (SELECT 1 FROM especie
                   WHERE fuente IS NULL OR fuente NOT LIKE '%G837%' OR fuente NOT LIKE '%fila «%'));
SELECT pg_temp.verifica('03 cada especie cita también la fuente de la temperatura máxima (P1012)',
       NOT EXISTS (SELECT 1 FROM especie WHERE fuente NOT LIKE '%P1012%'));
SELECT pg_temp.verifica('04 cada especie trae cuidados en texto',
       NOT EXISTS (SELECT 1 FROM especie WHERE coalesce(trim(cuidados), '') = ''));
SELECT pg_temp.verifica('05 humedad y riego siguen la regla del equipo (D 10–30 %/14 d, I 30–50 %/7 d, M 50–70 %/3 d)',
       NOT EXISTS (SELECT 1 FROM especie
                   WHERE (humedad_ideal_min, humedad_ideal_max, frecuencia_riego_dias)
                         NOT IN ((10, 30, 14), (30, 50, 7), (50, 70, 3))));
SELECT pg_temp.verifica('06 la luz es sombra, indirecta o directa',
       NOT EXISTS (SELECT 1 FROM especie WHERE luz NOT IN ('sombra', 'indirecta', 'directa')));
SELECT pg_temp.verifica('07 temperaturas coherentes (mínima nocturna entre 5 y 20 °C, máxima 24 °C)',
       NOT EXISTS (SELECT 1 FROM especie
                   WHERE temp_min NOT BETWEEN 5 AND 20 OR temp_max <> 24 OR temp_min >= temp_max));
SELECT pg_temp.verifica('08 ejemplo: el nopal (Opuntia, agua D, luz H, 62 °F) quedó como 10–30 %, cada 14 días, directa, 16.7 °C',
       EXISTS (SELECT 1 FROM especie
               WHERE nombre_cientifico = 'Opuntia spp.'
                 AND (humedad_ideal_min, humedad_ideal_max, frecuencia_riego_dias, luz, temp_min)
                   = (10, 30, 14, 'directa', 16.7)));
SELECT pg_temp.verifica('09 ejemplo: la lengua de suegra (agua I-M) usa el primer código, I: 30–50 % cada 7 días',
       EXISTS (SELECT 1 FROM especie
               WHERE nombre_cientifico = 'Sansevieria trifasciata'
                 AND (humedad_ideal_min, humedad_ideal_max, frecuencia_riego_dias) = (30, 50, 7)));
SELECT pg_temp.verifica('10 fn_estado_hidratacion (A5) funciona con el catálogo: 20 % en un nopal es óptimo y en un helecho es bajo',
       fn_estado_hidratacion(20, (SELECT humedad_ideal_min FROM especie WHERE nombre_cientifico = 'Opuntia spp.'),
                                 (SELECT humedad_ideal_max FROM especie WHERE nombre_cientifico = 'Opuntia spp.')) = 'optima'
   AND fn_estado_hidratacion(20, (SELECT humedad_ideal_min FROM especie WHERE nombre_cientifico = 'Nephrolepis spp.'),
                                 (SELECT humedad_ideal_max FROM especie WHERE nombre_cientifico = 'Nephrolepis spp.')) = 'baja');

\echo ''
\echo 'Resumen del catálogo por regla de riego y luz:'
\pset tuples_only off
SELECT frecuencia_riego_dias AS riego_cada_dias,
       humedad_ideal_min || '–' || humedad_ideal_max || ' %' AS humedad_suelo,
       count(*) FILTER (WHERE luz = 'sombra')    AS sombra,
       count(*) FILTER (WHERE luz = 'indirecta') AS indirecta,
       count(*) FILTER (WHERE luz = 'directa')   AS directa,
       count(*) AS especies
FROM especie GROUP BY 1, 2 ORDER BY 1 DESC;

\echo 'Pruebas de A20 terminadas: si todas dicen OK, el catálogo cumple.'
