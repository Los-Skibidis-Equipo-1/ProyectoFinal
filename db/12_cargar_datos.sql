-- =====================================================================
-- A13 · Carga de los datos sintéticos (db/generador/generar.py)
-- Responsable: Alexa Yalee Sánchez Tejeda
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
--
-- Se corre en DOS momentos (iniciar_lab.ps1 ya lo hace en este orden):
--   1. En el nodo ESCRITOR de globales (norte):   -v parte=directorio
--      Carga directorio_correo; la replicación lo lleva a los otros dos.
--   2. En el nodo PRIMARIO de cada región:        -v parte=region -v region=N
--      Carga usuario, planta, sensor, cuidado y alerta de la región N;
--      pub_frag la copia sola al nodo de respaldo (anillo de A11).
--
-- Variables:
--   parte    directorio | region
--   region   1, 2 o 3 (solo con parte=region)
--   carpeta  dónde están los CSV (por omisión /tmp/a13)
--
-- Es idempotente: ON CONFLICT DO NOTHING, se puede repetir sin duplicar.
-- Requiere el catálogo de A20 (11_catalogo_especies.sql) ya cargado: la
-- planta trae el nombre científico y aquí se cambia por especie_id.
--
-- \copy no sustituye variables; por eso se arma el comando en :cmd y luego se ejecuta.
--
-- Auditoría: los triggers de auditoría se apagan SOLO dentro de esta
-- transacción (si algo falla, ROLLBACK los vuelve a dejar encendidos) y
-- en su lugar se guarda UNA fila en auditoria con el resumen de la carga.
-- Auditar 900 000 filas sintéticas una por una no aporta nada.
-- =====================================================================
\set ON_ERROR_STOP on
\if :{?carpeta}
\else
    \set carpeta /tmp/a13
\endif
SET search_path TO app, public;

SELECT :'parte' = 'directorio' AS es_directorio \gset

\if :es_directorio
-- ---------------------------------------------------------------------
-- 1. Directorio de correos (solo en el escritor de globales)
-- ---------------------------------------------------------------------
SELECT current_setting('app.es_escritor_globales', true) IS DISTINCT FROM 'on' AS no_escritor \gset
\if :no_escritor
    \echo 'ERROR: el directorio solo se carga en el nodo escritor de globales (ESCRITOR_GLOBALES).'
    DO $$ BEGIN RAISE EXCEPTION 'Carga detenida (ver el mensaje de arriba)'; END $$;
\endif

BEGIN;
CREATE TEMP TABLE tmp_directorio (LIKE directorio_correo INCLUDING DEFAULTS) ON COMMIT DROP;
\set archivo :carpeta '/directorio_correo.csv'
\set cmd '\\copy tmp_directorio (correo_hmac, region_id, usuario_id, fecha_reserva) FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd
INSERT INTO directorio_correo (correo_hmac, region_id, usuario_id, fecha_reserva)
SELECT correo_hmac, region_id, usuario_id, fecha_reserva FROM tmp_directorio
ON CONFLICT DO NOTHING;
INSERT INTO auditoria (tabla, operacion, registro_id, usuario_app, datos_nuevos)
SELECT 'directorio_correo', 'INSERT', 'carga_masiva_a13', NULL,
       jsonb_build_object('filas_en_archivo', count(*), 'archivo', :'archivo')
FROM tmp_directorio;
COMMIT;
SELECT format('Directorio: %s filas en total', count(*)) AS resultado FROM directorio_correo;

\else
-- ---------------------------------------------------------------------
-- 2. Fragmento de una región (en su nodo primario)
-- ---------------------------------------------------------------------
SELECT NOT (:region::smallint = ANY (fn_region_local())) AS no_es_local \gset
\if :no_es_local
    \echo 'ERROR: la región' :region 'no es local en este nodo. Córrelo en su nodo primario (tabla app.fragmento).'
    DO $$ BEGIN RAISE EXCEPTION 'Carga detenida (ver el mensaje de arriba)'; END $$;
\endif
SELECT count(*) = 0 AS sin_catalogo FROM especie \gset
\if :sin_catalogo
    \echo 'ERROR: el catálogo de especies está vacío. Carga antes 11_catalogo_especies.sql (A20).'
    DO $$ BEGIN RAISE EXCEPTION 'Carga detenida (ver el mensaje de arriba)'; END $$;
\endif

BEGIN;
ALTER TABLE usuario DISABLE TRIGGER tg_usuario_auditoria;
ALTER TABLE planta  DISABLE TRIGGER tg_planta_auditoria;

CREATE TEMP TABLE tmp_usuario (LIKE usuario) ON COMMIT DROP;
CREATE TEMP TABLE tmp_planta (
    region_id smallint, planta_id uuid, usuario_id uuid, nombre_cientifico text,
    apodo text, tipo_espacio text, ubicacion_descripcion text, fecha_adquisicion date,
    estatus text, humedad_actual numeric(5,2), fecha_ultima_lectura timestamptz,
    fecha_registro timestamptz, fecha_actualizacion timestamptz) ON COMMIT DROP;
CREATE TEMP TABLE tmp_sensor  (LIKE sensor)  ON COMMIT DROP;
CREATE TEMP TABLE tmp_cuidado (LIKE cuidado) ON COMMIT DROP;
CREATE TEMP TABLE tmp_alerta  (LIKE alerta)  ON COMMIT DROP;

\set archivo :carpeta '/usuario_r' :region '.csv'
\set cmd '\\copy tmp_usuario FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd
\set archivo :carpeta '/planta_r' :region '.csv'
\set cmd '\\copy tmp_planta FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd
\set archivo :carpeta '/sensor_r' :region '.csv'
\set cmd '\\copy tmp_sensor FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd
\set archivo :carpeta '/cuidado_r' :region '.csv'
\set cmd '\\copy tmp_cuidado FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd
\set archivo :carpeta '/alerta_r' :region '.csv'
\set cmd '\\copy tmp_alerta FROM ' :'archivo' ' WITH (FORMAT csv)'
:cmd

-- Ningún archivo puede traer filas de otra región ni especies que no existan.
SELECT set_config('a13.region', :'region', true) \gset
DO $$
DECLARE
    r smallint := current_setting('a13.region')::smallint;
    ajenas bigint;
    sin_especie bigint;
BEGIN
    SELECT (SELECT count(*) FROM tmp_usuario WHERE region_id <> r)
         + (SELECT count(*) FROM tmp_planta  WHERE region_id <> r)
         + (SELECT count(*) FROM tmp_sensor  WHERE region_id <> r)
         + (SELECT count(*) FROM tmp_cuidado WHERE region_id <> r)
         + (SELECT count(*) FROM tmp_alerta  WHERE region_id <> r) INTO ajenas;
    IF ajenas > 0 THEN
        RAISE EXCEPTION 'Los CSV traen % filas de otra región', ajenas;
    END IF;
    SELECT count(*) INTO sin_especie
    FROM tmp_planta t LEFT JOIN app.especie e USING (nombre_cientifico)
    WHERE e.especie_id IS NULL;
    IF sin_especie > 0 THEN
        RAISE EXCEPTION '% plantas con una especie que no está en el catálogo de A20', sin_especie;
    END IF;
END;
$$;

INSERT INTO usuario SELECT * FROM tmp_usuario ON CONFLICT DO NOTHING;
INSERT INTO planta (region_id, planta_id, usuario_id, especie_id, apodo, tipo_espacio,
                    ubicacion_descripcion, fecha_adquisicion, estatus, humedad_actual,
                    fecha_ultima_lectura, fecha_registro, fecha_actualizacion)
SELECT t.region_id, t.planta_id, t.usuario_id, e.especie_id, t.apodo, t.tipo_espacio,
       t.ubicacion_descripcion, t.fecha_adquisicion, t.estatus, t.humedad_actual,
       t.fecha_ultima_lectura, t.fecha_registro, t.fecha_actualizacion
FROM tmp_planta t JOIN especie e USING (nombre_cientifico)
ON CONFLICT DO NOTHING;
INSERT INTO sensor  SELECT * FROM tmp_sensor  ON CONFLICT DO NOTHING;
INSERT INTO cuidado SELECT * FROM tmp_cuidado ON CONFLICT DO NOTHING;
INSERT INTO alerta  SELECT * FROM tmp_alerta  ON CONFLICT DO NOTHING;

INSERT INTO auditoria (tabla, operacion, registro_id, usuario_app, datos_nuevos)
SELECT 'carga_masiva', 'INSERT', 'carga_masiva_a13_r' || :region, NULL,
       jsonb_build_object('region', :region, 'carpeta', :'carpeta',
                          'usuario', (SELECT count(*) FROM tmp_usuario),
                          'planta',  (SELECT count(*) FROM tmp_planta),
                          'sensor',  (SELECT count(*) FROM tmp_sensor),
                          'cuidado', (SELECT count(*) FROM tmp_cuidado),
                          'alerta',  (SELECT count(*) FROM tmp_alerta));

ALTER TABLE usuario ENABLE TRIGGER tg_usuario_auditoria;
ALTER TABLE planta  ENABLE TRIGGER tg_planta_auditoria;
COMMIT;

ANALYZE usuario; ANALYZE planta; ANALYZE sensor; ANALYZE cuidado; ANALYZE alerta;

SELECT format('Región %s: %s usuarios, %s plantas, %s sensores, %s cuidados, %s alertas',
              :region,
              (SELECT count(*) FROM usuario WHERE region_id = :region),
              (SELECT count(*) FROM planta  WHERE region_id = :region),
              (SELECT count(*) FROM sensor  WHERE region_id = :region),
              (SELECT count(*) FROM cuidado WHERE region_id = :region),
              (SELECT count(*) FROM alerta  WHERE region_id = :region)) AS resultado;
\endif
