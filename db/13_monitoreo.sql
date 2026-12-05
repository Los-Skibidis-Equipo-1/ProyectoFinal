-- =====================================================================
-- A16 · Monitoreo del nodo: estado, conexiones, replicación y almacenamiento
-- Responsable: Alexa Yalee Sánchez Tejeda
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
--
-- Se instala en CADA nodo (después de 01 a 08). Crea el esquema
-- `monitoreo`, separado de `app`: no está en ninguna publicación
-- (09 nombra sus tablas una por una), así que no se replica y cada nodo
-- se describe a sí mismo.
--
--   monitoreo.v_nodo            quién es este nodo y cómo está
--   monitoreo.v_conexiones      conexiones activas por cuenta y estado
--   monitoreo.v_replicacion     copias que salen, suscripciones y slots
--   monitoreo.v_almacenamiento  tamaño y filas de cada tabla de app
--   monitoreo.fn_muestra()      todo lo anterior en un JSON (lo guarda
--                               db/monitoreo/monitorear.ps1 para comparar
--                               antes y después de cargar A13)
--
-- Quién lo ve: el grupo plantas_auditor (lo tiene plantas_admin, A7), con
-- el rol predefinido pg_monitor, que deja leer las estadísticas de todas
-- las sesiones sin ser superusuario. La API y los reportes no lo ven.
-- =====================================================================
\set ON_ERROR_STOP on

CREATE SCHEMA IF NOT EXISTS monitoreo;
COMMENT ON SCHEMA monitoreo IS 'A16: vistas de monitoreo del nodo (no se replica)';

-- ---------------------------------------------------------------------
-- Estado del nodo
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW monitoreo.v_nodo AS
SELECT
    (SELECT string_agg(f.nodo_primario, ',' ORDER BY f.region_id)
       FROM app.fragmento f WHERE f.region_id = ANY (app.fn_region_local()))   AS nodo,
    array_to_string(app.fn_region_local(), ',')                                 AS regiones_locales,
    current_setting('server_version')                                           AS version,
    pg_postmaster_start_time()                                                  AS encendido_desde,
    date_trunc('second', now() - pg_postmaster_start_time())                    AS tiempo_encendido,
    pg_is_in_recovery()                                                         AS en_recuperacion,
    current_setting('ssl')                                                      AS tls,
    coalesce(current_setting('app.es_escritor_globales', true), 'off') = 'on'   AS escritor_globales,
    current_setting('max_connections')::int                                     AS max_conexiones,
    now()                                                                       AS fecha;

-- ---------------------------------------------------------------------
-- Conexiones activas (sin contar procesos internos de PostgreSQL)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW monitoreo.v_conexiones AS
SELECT coalesce(usename::text, '(sin cuenta)')                AS cuenta,
       coalesce(state, '-')                                   AS estado,
       count(*)                                               AS conexiones,
       count(*) FILTER (WHERE ssl)                            AS con_tls,
       max(date_trunc('second', now() - state_change))        AS mas_antigua_en_ese_estado
FROM pg_stat_activity a
LEFT JOIN pg_stat_ssl s USING (pid)
WHERE a.backend_type IN ('client backend', 'walsender')
  AND a.pid <> pg_backend_pid()
GROUP BY 1, 2;

-- ---------------------------------------------------------------------
-- Replicación: lo que sale de este nodo, lo que recibe y lo que retiene
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW monitoreo.v_replicacion AS
SELECT 'sale'::text                                              AS sentido,
       r.application_name                                        AS nombre,
       r.state                                                   AS estado,
       pg_wal_lsn_diff(pg_current_wal_lsn(), r.replay_lsn)::bigint AS retraso_bytes,
       NULL::interval                                            AS sin_mensajes_desde,
       s.ssl                                                     AS tls
FROM pg_stat_replication r
LEFT JOIN pg_stat_ssl s USING (pid)
UNION ALL
SELECT 'recibe', sub.subname,
       CASE WHEN st.pid IS NULL THEN 'sin proceso' ELSE 'recibiendo' END,
       NULL,
       date_trunc('second', now() - st.last_msg_receipt_time),
       NULL
FROM pg_subscription sub
LEFT JOIN pg_stat_subscription st ON st.subid = sub.oid AND st.relid IS NULL
UNION ALL
SELECT 'slot', sl.slot_name,
       CASE WHEN sl.active THEN 'activo' ELSE 'INACTIVO (retiene WAL)' END,
       pg_wal_lsn_diff(pg_current_wal_lsn(), sl.restart_lsn)::bigint,
       NULL, NULL
FROM pg_replication_slots sl;

-- ---------------------------------------------------------------------
-- Almacenamiento de las tablas de app (las fragmentadas suman sus 3
-- particiones; en este nodo solo tienen datos la región local y la copia)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW monitoreo.v_almacenamiento AS
WITH tablas AS (
    SELECT coalesce(padre.relname, c.relname) AS tabla, c.oid, c.relname AS particion
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'app'
    LEFT JOIN pg_inherits i ON i.inhrelid = c.oid
    LEFT JOIN pg_class padre ON padre.oid = i.inhparent
    WHERE c.relkind = 'r'
)
SELECT t.tabla,
       count(*)                                              AS particiones,
       -- El mayor de dos conteos aproximados: reltuples (lo guarda ANALYZE y
       -- sobrevive a reinicios) y n_live_tup (se actualiza en cada INSERT,
       -- también los que llegan por replicación, pero se pierde si el
       -- servidor se apaga mal). Así ninguna partición sale en 0 por no
       -- haberse analizado todavía.
       sum(greatest(c.reltuples, coalesce(st.n_live_tup, 0), 0))::bigint AS filas,
       sum(pg_table_size(t.oid))::bigint                     AS bytes_datos,
       sum(pg_indexes_size(t.oid))::bigint                   AS bytes_indices,
       sum(pg_total_relation_size(t.oid))::bigint            AS bytes_total,
       pg_size_pretty(sum(pg_total_relation_size(t.oid)))    AS total
FROM tablas t
JOIN pg_class c ON c.oid = t.oid
LEFT JOIN pg_stat_user_tables st ON st.relid = t.oid
GROUP BY t.tabla;

-- ---------------------------------------------------------------------
-- Todo en un JSON (una "muestra" con fecha)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION monitoreo.fn_muestra()
RETURNS jsonb
LANGUAGE sql STABLE
SET search_path = pg_catalog
AS $$
SELECT jsonb_build_object(
    'nodo',         (SELECT to_jsonb(n) FROM monitoreo.v_nodo n),
    'conexiones',   coalesce((SELECT jsonb_agg(to_jsonb(c) ORDER BY c.cuenta, c.estado) FROM monitoreo.v_conexiones c), '[]'),
    'replicacion',  coalesce((SELECT jsonb_agg(to_jsonb(r) ORDER BY r.sentido, r.nombre) FROM monitoreo.v_replicacion r), '[]'),
    'tablas',       coalesce((SELECT jsonb_agg(to_jsonb(t) ORDER BY t.tabla) FROM monitoreo.v_almacenamiento t), '[]'),
    'base', jsonb_build_object(
        'bytes',          pg_database_size(current_database()),
        'wal_bytes',      (SELECT coalesce(sum(size), 0) FROM pg_ls_waldir()),
        'commits',        d.xact_commit,
        'rollbacks',      d.xact_rollback,
        'aciertos_cache', round(100.0 * d.blks_hit / nullif(d.blks_hit + d.blks_read, 0), 2),
        'deadlocks',      d.deadlocks,
        'bytes_temporales', d.temp_bytes)
)
FROM pg_stat_database d
WHERE d.datname = current_database();
$$;

-- ---------------------------------------------------------------------
-- Permisos: solo el grupo auditor (plantas_admin lo tiene, A7)
-- ---------------------------------------------------------------------
REVOKE ALL ON SCHEMA monitoreo FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA monitoreo FROM PUBLIC;
REVOKE ALL ON FUNCTION monitoreo.fn_muestra() FROM PUBLIC;
GRANT USAGE ON SCHEMA monitoreo TO plantas_auditor;
GRANT SELECT ON ALL TABLES IN SCHEMA monitoreo TO plantas_auditor;
GRANT EXECUTE ON FUNCTION monitoreo.fn_muestra() TO plantas_auditor;
GRANT pg_monitor TO plantas_auditor;
-- v_nodo usa app.fragmento y app.fn_region_local(): el auditor necesita leerlos.
GRANT USAGE ON SCHEMA app TO plantas_auditor;
GRANT SELECT ON app.fragmento TO plantas_auditor;
GRANT EXECUTE ON FUNCTION app.fn_region_local() TO plantas_auditor;

\echo 'Monitoreo (A16) instalado: esquema monitoreo.'
