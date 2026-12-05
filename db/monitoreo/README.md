# A16 · Monitoreo de los nodos

Responsable: Alexa Yalee Sánchez Tejeda (issue #16). IA: generado y revisado (Claude), ver `docs/bitacora-ia.md`.

**Listo cuando:** se ve el crecimiento tras cargar A13.

## Qué se monitorea

`db/13_monitoreo.sql` crea en cada nodo el esquema `monitoreo`. Está separado de `app`, y las publicaciones de A11 nombran sus tablas una por una, así que **no se replica**: cada nodo se describe a sí mismo.

| Vista | Qué muestra |
|---|---|
| `monitoreo.v_nodo` | Qué nodo es, sus regiones locales, versión, desde cuándo está encendido, si tiene TLS (A14), si es el escritor de las globales, máximo de conexiones |
| `monitoreo.v_conexiones` | Conexiones activas por cuenta y estado, cuántas con TLS y desde cuándo están en ese estado |
| `monitoreo.v_replicacion` | Las copias que **salen** (con su retraso en bytes y si van cifradas), las suscripciones que **reciben** (y hace cuánto llegó el último mensaje) y los **slots** (cuánto WAL retienen; un slot inactivo llena el disco) |
| `monitoreo.v_almacenamiento` | Por tabla de `app` (las fragmentadas suman sus particiones): filas, datos, índices y total |
| `monitoreo.fn_muestra()` | Todo lo anterior en un JSON, más el tamaño de la base y del WAL, commits, rollbacks, aciertos de caché, deadlocks y archivos temporales |

En MongoDB, `mongo_muestra.js` toma documentos, tamaño de datos e índices de `lectura_sensor`, conexiones y tiempo encendido.

**Permisos (A7):**

- Solo el grupo `plantas_auditor` ve el monitoreo. Lo tiene `plantas_admin`.
- Ese grupo usa el rol predefinido `pg_monitor`, que deja leer las estadísticas de todas las sesiones sin ser superusuario.
- `plantas_api` y `plantas_reportes` **no** lo ven. Se probó: `permission denied for schema monitoreo`.

## Cómo se usa

```powershell
# Estado actual (laboratorio o nodo real; lo detecta solo)
powershell -ExecutionPolicy Bypass -File db\monitoreo\monitorear.ps1

# Con etiqueta y comparando con una muestra anterior
powershell -ExecutionPolicy Bypass -File db\monitoreo\monitorear.ps1 -Etiqueta despues -Antes antes
```

- Instala o actualiza `13_monitoreo.sql` en cada nodo. Es idempotente.
- Guarda cada muestra en `docs/evidencias/a16_<etiqueta>_<nodo>.json`.
- Escribe el reporte en `docs/evidencias/a16_<etiqueta>.md`. Con `-Antes`, el reporte incluye el crecimiento del almacenamiento, tabla por tabla.
- Necesita Python 3.10 o más nuevo, solo con la biblioteca estándar.

**`iniciar_lab.ps1 -Datos` ya lo hace solo:**

1. Toma la muestra `antes_a13` con la base recién instalada.
2. Carga A13.
3. Toma la muestra `despues_a13`.
4. Escribe el reporte `a16_despues_a13.md`.

Esa es la evidencia del issue.

## Qué revisar en el reporte

- **Avisos:** cualquier suscripción «sin proceso» o slot «INACTIVO» indica un nodo caído o una copia detenida (A12). Un slot inactivo retiene WAL hasta llenar el disco. El reporte avisa si un slot pasa de 1 GB.
- **Conexiones:** el total contra `max_connections` (100). La API tiene un límite propio de 50 (A7).
- **Crecimiento:** qué tablas crecen más con la carga. En A13, `cuidado` es la más grande porque tiene de 0 a 8 cuidados por planta. Cada nodo guarda su región y la copia de la anterior, así que su tamaño se puede comparar con el reparto de D-01.
- **Aciertos de caché:** si baja de alrededor de 90 % con uso normal, a PostgreSQL le falta memoria para lo que más se consulta.
