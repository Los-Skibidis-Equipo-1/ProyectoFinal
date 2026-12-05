-- =====================================================================
-- A18 · Análisis de las consultas frecuentes (Q1 a Q10) con la carga real
-- de A13: EXPLAIN ANALYZE repetido, con índices y forzando recorrido
-- completo, para citar tiempos medidos en el registro de decisiones.
-- Responsable: Alexa Yalee Sánchez Tejeda
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
--
-- Se corre en un nodo del laboratorio con los datos de A13 cargados
-- (iniciar_lab.ps1 -Datos lo hace en los 3). Solo LEE: no cambia índices
-- ni datos. "Sin índices" = el planificador tiene prohibido usarlos
-- (enable_indexscan/bitmapscan/indexonlyscan = off), así se ve cuánto
-- aporta cada índice sin tener que borrarlo.
--
--   psql -U postgres -d plantas -v repeticiones=7 -f db/tests/a18_explain_carga.sql
--
-- Q8 y Q9 son de MongoDB: se miden en db/tests/a18_explain_mongo.js.
-- =====================================================================
\set ON_ERROR_STOP on
\if :{?repeticiones}
\else
    \set repeticiones 7
\endif
SET search_path TO app, public;
SET client_min_messages = warning;

-- ---------------------------------------------------------------------
-- Parámetros representativos, tomados de los datos cargados:
--   region   la región local de este nodo
--   usuario  el usuario con MÁS plantas (el peor caso de Q2, Q5 y Q6)
--   usuario_alertas  el usuario con MÁS alertas pendientes (el peor caso de Q6)
--   planta   la planta con MÁS cuidados (el peor caso de Q4)
--   ahora    la última lectura cargada: A13 genera con fecha fija, así
--            que "las últimas 2 horas" de Q10 se miden contra ese momento
-- ---------------------------------------------------------------------
SELECT (fn_region_local())[1] AS region \gset
SELECT usuario_id AS usuario FROM planta WHERE region_id = :region
GROUP BY usuario_id ORDER BY count(*) DESC, usuario_id LIMIT 1 \gset
SELECT a.usuario_id AS usuario_alertas FROM alerta al JOIN planta a USING (region_id, planta_id)
WHERE al.region_id = :region AND al.estado = 'pendiente'
GROUP BY a.usuario_id ORDER BY count(*) DESC, a.usuario_id LIMIT 1 \gset
SELECT planta_id AS planta FROM cuidado WHERE region_id = :region
GROUP BY planta_id ORDER BY count(*) DESC, planta_id LIMIT 1 \gset
SELECT correo_hmac FROM directorio_correo WHERE region_id = :region ORDER BY correo_hmac LIMIT 1 \gset
SELECT max(fecha_ultima_lectura) AS ahora FROM planta WHERE region_id = :region \gset

SELECT (SELECT count(*) FROM usuario WHERE region_id = :region) AS usuarios_region,
       (SELECT count(*) FROM planta  WHERE region_id = :region) AS plantas_region,
       (SELECT count(*) FROM cuidado WHERE region_id = :region) AS cuidados_region,
       (SELECT count(*) FROM alerta  WHERE region_id = :region) AS alertas_region,
       (SELECT count(*) FROM directorio_correo)                 AS directorio
\gset
\echo
\echo 'A18 · Nodo con región' :region '· usuarios' :usuarios_region '· plantas' :plantas_region '· cuidados' :cuidados_region '· alertas' :alertas_region '· directorio' :directorio
\echo 'Repeticiones por consulta:' :repeticiones '(se reporta la mediana; la primera corrida calienta la caché y no cuenta)'

-- ---------------------------------------------------------------------
-- Medición
-- ---------------------------------------------------------------------
CREATE TEMP TABLE resultado (
    orden int, consulta text, modo text, mediana_ms numeric, minimo_ms numeric, planeacion_ms numeric,
    filas bigint, bufers bigint, plan text);

CREATE FUNCTION pg_temp.medir(p_orden int, p_consulta text, p_sql text, p_modo text, p_n int)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    j jsonb; tiempos numeric[] := '{}'; planes numeric[] := '{}'; i int; p jsonb;
BEGIN
    IF p_modo = 'sin índices' THEN
        PERFORM set_config('enable_indexscan', 'off', true);
        PERFORM set_config('enable_bitmapscan', 'off', true);
        PERFORM set_config('enable_indexonlyscan', 'off', true);
    ELSE
        PERFORM set_config('enable_indexscan', 'on', true);
        PERFORM set_config('enable_bitmapscan', 'on', true);
        PERFORM set_config('enable_indexonlyscan', 'on', true);
    END IF;
    FOR i IN 0 .. p_n LOOP
        EXECUTE 'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' || p_sql INTO j;
        IF i > 0 THEN
            tiempos := tiempos || (j -> 0 ->> 'Execution Time')::numeric;
            planes  := planes  || (j -> 0 ->> 'Planning Time')::numeric;
        END IF;
    END LOOP;
    p := j -> 0 -> 'Plan';
    INSERT INTO resultado VALUES (
        p_orden, p_consulta, p_modo,
        (SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY t)::numeric, 3) FROM unnest(tiempos) t),
        (SELECT round(min(t), 3) FROM unnest(tiempos) t),
        (SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY t)::numeric, 3) FROM unnest(planes) t),
        (p ->> 'Actual Rows')::bigint,
        coalesce((p ->> 'Shared Hit Blocks')::bigint, 0) + coalesce((p ->> 'Shared Read Blocks')::bigint, 0),
        -- Resumen del plan: cada recorrido que SÍ se ejecutó, con su índice y
        -- su tabla, sin repetir (las particiones que PostgreSQL descarta al
        -- ejecutar salen con 0 vueltas y no se cuentan).
        (SELECT string_agg(DISTINCT x.tipo || coalesce(' ' || x.tabla, '') || coalesce(' [' || x.indice || ']', ''), ' + ')
         FROM (SELECT n ->> 'Node Type' AS tipo, n ->> 'Relation Name' AS tabla, n ->> 'Index Name' AS indice
               FROM jsonb_path_query(p, 'strict $.** ? (@."Node Type" like_regex "Scan$" && @."Actual Loops" > 0)') n) x));
    PERFORM set_config('enable_indexscan', 'on', true);
    PERFORM set_config('enable_bitmapscan', 'on', true);
    PERFORM set_config('enable_indexonlyscan', 'on', true);
END;
$$;

-- Las consultas son las de A4 (db/tests/a4_consultas.sql), con los
-- parámetros de arriba ya sustituidos.
SELECT format($q$SELECT region_id, usuario_id FROM directorio_correo WHERE correo_hmac = %L$q$, :'correo_hmac') AS q1 \gset
SELECT format($q$SELECT planta_id, apodo, estatus FROM planta WHERE region_id = %s AND usuario_id = %L$q$, :region, :'usuario') AS q2 \gset
SELECT format($q$SELECT p.apodo, e.nombre_comun, e.humedad_ideal_min, e.humedad_ideal_max
                 FROM planta p JOIN especie e ON e.especie_id = p.especie_id
                 WHERE p.region_id = %s AND p.planta_id = %L::uuid$q$, :region, :'planta') AS q3 \gset
SELECT format($q$SELECT tipo, fecha_hora, cantidad_ml FROM cuidado
                 WHERE region_id = %s AND planta_id = %L::uuid ORDER BY fecha_hora DESC LIMIT 20$q$, :region, :'planta') AS q4 \gset
SELECT format($q$SELECT p.apodo, ur.fecha_hora AS ultimo_riego,
                        ur.fecha_hora + make_interval(days => e.frecuencia_riego_dias) AS proximo_riego
                 FROM planta p JOIN especie e ON e.especie_id = p.especie_id
                 LEFT JOIN LATERAL (SELECT c.fecha_hora FROM cuidado c
                                    WHERE c.region_id = p.region_id AND c.planta_id = p.planta_id AND c.tipo = 'riego'
                                    ORDER BY c.fecha_hora DESC LIMIT 1) ur ON true
                 WHERE p.region_id = %s AND p.usuario_id = %L$q$, :region, :'usuario') AS q5 \gset
SELECT format($q$SELECT a.tipo, a.mensaje, a.fecha_generada, p.apodo
                 FROM alerta a JOIN planta p ON p.region_id = a.region_id AND p.planta_id = a.planta_id
                 WHERE p.region_id = %1$s AND p.usuario_id = %2$L AND a.region_id = %1$s AND a.estado = 'pendiente'
                 ORDER BY a.fecha_generada DESC$q$, :region, :'usuario_alertas') AS q6 \gset
SELECT $q$SELECT especie_id, nombre_comun, nombre_cientifico FROM especie WHERE nombre_comun ILIKE '%palm%'$q$ AS q7 \gset
SELECT format($q$SELECT p.planta_id, p.apodo, p.humedad_actual, e.humedad_ideal_min, e.humedad_ideal_max
                 FROM planta p JOIN especie e ON e.especie_id = p.especie_id
                 WHERE p.region_id = %s AND p.estatus = 'activa' AND p.humedad_actual IS NOT NULL
                   AND p.fecha_ultima_lectura >= %L::timestamptz - interval '2 hours'
                   AND (p.humedad_actual < e.humedad_ideal_min OR p.humedad_actual > e.humedad_ideal_max)$q$,
              :region, :'ahora') AS q10 \gset

SELECT count(*) AS mediciones FROM (SELECT pg_temp.medir(o, c, q, m, :repeticiones)
FROM (VALUES
    (1,  'Q1 iniciar sesión (directorio)',      :'q1'),
    (2,  'Q2 plantas de un usuario',            :'q2'),
    (3,  'Q3 detalle de planta con especie',    :'q3'),
    (4,  'Q4 historial de cuidados (20)',       :'q4'),
    (5,  'Q5 último riego por planta',          :'q5'),
    (6,  'Q6 alertas pendientes de un usuario', :'q6'),
    (7,  'Q7 buscar especie por nombre',        :'q7'),
    (10, 'Q10 plantas fuera de rango (2 h)',    :'q10')) AS c(o, c, q)
CROSS JOIN (VALUES ('con índices'), ('sin índices')) AS m(m)) x \g /dev/null

-- ---------------------------------------------------------------------
-- Resultado
-- ---------------------------------------------------------------------
\echo
\echo '=== Tiempos de ejecución (mediana de las repeticiones, en milisegundos) ==='
\echo '    planear_ms: lo que tarda PostgreSQL en armar el plan (con índices); la API lo evita al reutilizar consultas preparadas'
SELECT c.consulta,
       c.mediana_ms                                              AS con_indices_ms,
       s.mediana_ms                                              AS sin_indices_ms,
       CASE WHEN c.mediana_ms > 0 THEN round(s.mediana_ms / c.mediana_ms, 1) END AS veces_mas_rapido,
       c.planeacion_ms                                           AS planear_ms,
       c.filas,
       c.bufers                                                  AS bufers_con,
       s.bufers                                                  AS bufers_sin
FROM resultado c JOIN resultado s USING (orden)
WHERE c.modo = 'con índices' AND s.modo = 'sin índices'
ORDER BY orden;

\echo
\echo '=== Plan elegido (recorridos que se ejecutaron) ==='
\x on
SELECT c.consulta, c.plan AS con_indices, s.plan AS sin_indices
FROM resultado c JOIN resultado s USING (orden)
WHERE c.modo = 'con índices' AND s.modo = 'sin índices'
ORDER BY orden;
\x off

\echo
\echo '=== Índices de app en este nodo: tamaño y si se usaron en esta medición ==='
SELECT s.indexrelname AS indice, s.relname AS particion,
       pg_size_pretty(pg_relation_size(s.indexrelid)) AS tamano, s.idx_scan AS usos_totales
FROM pg_stat_user_indexes s
WHERE s.schemaname = 'app' AND s.relname ~ ('(_r' || :region || '|^especie|^directorio_correo)$')
ORDER BY pg_relation_size(s.indexrelid) DESC;
