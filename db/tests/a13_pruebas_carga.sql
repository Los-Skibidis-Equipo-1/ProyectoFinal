-- =====================================================================
-- A13 · Pruebas de la carga sintética. Se corre en CADA nodo después de
-- 12_cargar_datos.sql (iniciar_lab.ps1 lo hace). Solo lee.
--   psql -v usuarios=100000 -f db/tests/a13_pruebas_carga.sql
-- Responsable: Alexa Yalee Sánchez Tejeda
-- IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
-- =====================================================================
\set ON_ERROR_STOP on
\if :{?usuarios}
\else
    \set usuarios 100000
\endif
\ir _ayudantes.sql
SET search_path TO app, public;
SELECT set_config('a13.usuarios', :'usuarios', false) \gset

-- 1. El directorio (global) llegó completo a este nodo.
SELECT pg_temp.espera('1 directorio con ' || :usuarios || ' usuarios',
    format('SELECT count(*) = %s FROM app.directorio_correo', :usuarios), 60);

-- 2. Reparto por región igual al de la población (D-01 §11 a): máximo 1 punto de diferencia.
SELECT pg_temp.verifica('2 región ' || p.region_id || ': ' || round(u.pct, 2) || ' % de usuarios vs '
                        || round(p.pct, 2) || ' % de población (dif. ≤ 1 punto)',
                        abs(u.pct - p.pct) <= 1)
FROM (SELECT region_id, 100.0 * sum(poblacion_aprox) / sum(sum(poblacion_aprox)) OVER () AS pct
      FROM estado GROUP BY region_id) p
JOIN (SELECT region_id, 100.0 * count(*) / sum(count(*)) OVER () AS pct
      FROM directorio_correo GROUP BY region_id) u USING (region_id)
ORDER BY p.region_id;

-- 3. Las regiones que guarda este nodo (la suya y la copia del anillo)
--    tienen los mismos usuarios que el directorio dice.
WITH yo AS (SELECT nodo_primario AS nodo FROM fragmento
            WHERE region_id = ANY (fn_region_local()) LIMIT 1),
     guardadas AS (SELECT f.region_id FROM fragmento f, yo
                   WHERE f.nodo_primario = yo.nodo OR f.nodo_copia = yo.nodo)
SELECT pg_temp.espera('3 región ' || region_id || ': usuarios = filas del directorio',
    format($q$SELECT (SELECT count(*) FROM app.usuario WHERE region_id = %1$s)
                   = (SELECT count(*) FROM app.directorio_correo WHERE region_id = %1$s)$q$, region_id), 60)
FROM guardadas ORDER BY region_id;

-- 4. Cada usuario está en el directorio con SU región y SU id (nadie mal ubicado).
SELECT pg_temp.verifica('4 ningún usuario fuera del directorio o en otra región',
    NOT EXISTS (SELECT 1 FROM usuario u
                LEFT JOIN directorio_correo d USING (usuario_id)
                WHERE d.usuario_id IS NULL OR d.region_id <> u.region_id));

-- 5. Dentro de cada región guardada aquí, cada estado sigue a su población
--    (dif. ≤ 1 punto del total de su región).
SELECT pg_temp.verifica('5 región ' || region_id || ': sus ' || count(*) || ' estados siguen a su población (dif. máx. '
                        || round(max(abs(pct_usuarios - pct_poblacion)), 2) || ' puntos)',
                        bool_and(abs(pct_usuarios - pct_poblacion) <= 1))
FROM (SELECT e.region_id,
             100.0 * e.poblacion_aprox / sum(e.poblacion_aprox) OVER (PARTITION BY e.region_id) AS pct_poblacion,
             100.0 * count(u.usuario_id) / sum(count(u.usuario_id)) OVER (PARTITION BY e.region_id) AS pct_usuarios
      FROM estado e
      JOIN usuario u ON u.estado_id = e.estado_id AND u.region_id = e.region_id
      GROUP BY e.region_id, e.estado_id, e.poblacion_aprox) x
GROUP BY region_id ORDER BY region_id;

-- 6. Integridad que no cubren las llaves foráneas.
SELECT pg_temp.verifica('6a cada planta usa una especie del catálogo A20',
    NOT EXISTS (SELECT 1 FROM planta p LEFT JOIN especie e USING (especie_id) WHERE e.especie_id IS NULL));
SELECT pg_temp.verifica('6b a lo más UNA alerta pendiente por planta y tipo',
    NOT EXISTS (SELECT 1 FROM alerta WHERE estado = 'pendiente'
                GROUP BY region_id, planta_id, tipo HAVING count(*) > 1));
SELECT pg_temp.verifica('6c sensores solo en plantas activas',
    NOT EXISTS (SELECT 1 FROM sensor s JOIN planta p USING (region_id, planta_id) WHERE p.estatus <> 'activa'));
SELECT pg_temp.verifica('6d ningún correo real (todos @ejemplo.com)',
    NOT EXISTS (SELECT 1 FROM usuario WHERE correo NOT LIKE '%@ejemplo.com'));

-- 7. La carga quedó registrada en la auditoría local (una fila, no 900 000).
SELECT pg_temp.verifica('7 auditoría: una fila de resumen por carga, sin filas sueltas de la carga',
    EXISTS (SELECT 1 FROM auditoria WHERE registro_id LIKE 'carga_masiva_a13%')
    AND (SELECT count(*) FROM auditoria WHERE tabla IN ('usuario', 'planta')) < 1000);

-- Resumen para la evidencia
\echo
\echo 'Resumen de este nodo'
SELECT r.region_id, r.nombre AS region,
       (SELECT count(*) FROM directorio_correo d WHERE d.region_id = r.region_id) AS directorio,
       round(100.0 * (SELECT count(*) FROM directorio_correo d WHERE d.region_id = r.region_id)
             / (SELECT count(*) FROM directorio_correo), 2) AS pct_usuarios,
       round(100.0 * (SELECT sum(poblacion_aprox) FROM estado e WHERE e.region_id = r.region_id)
             / (SELECT sum(poblacion_aprox) FROM estado), 2) AS pct_poblacion,
       (SELECT count(*) FROM usuario u WHERE u.region_id = r.region_id) AS usuarios_aqui,
       (SELECT count(*) FROM planta  p WHERE p.region_id = r.region_id) AS plantas_aqui,
       (SELECT count(*) FROM sensor  s WHERE s.region_id = r.region_id) AS sensores_aqui,
       (SELECT count(*) FROM cuidado c WHERE c.region_id = r.region_id) AS cuidados_aqui,
       (SELECT count(*) FROM alerta  a WHERE a.region_id = r.region_id) AS alertas_aqui
FROM region r ORDER BY r.region_id;
