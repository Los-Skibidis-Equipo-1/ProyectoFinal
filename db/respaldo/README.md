# A17 · Respaldo y recuperación

Responsable: Alexa Yalee Sánchez Tejeda (issue #17). IA: generado y revisado (Claude), ver `docs/bitacora-ia.md`.

**Listo cuando:** se restaura en otro equipo y las pruebas SQL pasan.

## Qué se respalda y cómo

Se respalda **un nodo completo**: su región, la copia del anillo y las tablas globales. El respaldo es un solo archivo cifrado con tres partes:

| Parte | Qué es |
|---|---|
| `plantas.dump` | `pg_dump -Fc` de la base: esquema, datos, permisos, políticas RLS y la configuración de la base (`app.region_local`, escritor de las globales) |
| `roles.sql` | Las cuentas y su configuración (`pg_dumpall --roles-only --no-role-passwords`). **Sin contraseñas:** en una recuperación real se vuelven a poner con `06_roles.sql` y el `.env` |
| `manifiesto.txt` | Nodo, fecha, versión y el número **exacto** de filas de cada tabla (`count(*)`), para comprobar la restauración |

### Cifrado

- Ningún archivo sin cifrar sale del contenedor. El `.tar` en claro se borra en cuanto se cifra.
- **Confidencialidad:** AES-256-CBC. La llave se deriva de `RESPALDO_PASS` con PBKDF2-SHA256 de 600 000 vueltas y sal aleatoria.
- **Integridad:** HMAC-SHA256 del archivo **ya cifrado** (primero se cifra y después se sella). La llave del HMAC se deriva aparte de la del cifrado. Al restaurar, el sello se comprueba **antes** de descifrar. Si cambió un solo byte, o si la contraseña es otra, no se restaura nada. Se probó con las dos cosas.
- `RESPALDO_PASS` es la misma en quien respalda y en quien restaura. Se comparte en privado, **nunca junto con el archivo**. El archivo cifrado sí puede viajar por Drive, OneDrive o USB.

### Por qué un respaldo lógico (`pg_dump`) y no uno físico

- Cada nodo tiene replicación **lógica** (A11). Un `pg_dump` se restaura en cualquier PostgreSQL 16, en otra computadora y sin copiar la configuración del servidor. Eso es justo lo que pide el criterio del issue.
- Un respaldo físico (`pg_basebackup` más WAL archivado) permitiría volver a un **momento exacto** (PITR). Pero necesita guardar el WAL continuamente en otro lado, y ningún equipo tiene ese espacio extra encendido todo el tiempo. Queda como mejora (sección «Límites»).

## Cómo se usa

En la computadora que **respalda**, con el laboratorio prendido o con el nodo real `pg-nodo`:

```powershell
powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase respaldar
```

Deja `respaldos\respaldo_<nodo>_<fecha>.enc` y su `.hmac`. La carpeta `respaldos/` no se sube a git. La evidencia queda en `docs\evidencias\a17_respaldo_<nodo>.txt`.

En la **otra** computadora, con los dos archivos en su carpeta `respaldos\`:

```powershell
powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase restaurar -Archivo respaldos\respaldo_norte_<fecha>.enc
powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase limpiar
```

`restaurar` hace esto:

1. Crea el contenedor `pg-restaurado`, un PostgreSQL 16 vacío y aparte. No publica puertos y no toca `pg-nodo` ni el laboratorio.
2. Comprueba el sello y descifra.
3. Restaura la base **con su configuración**, pero **sin publicaciones ni suscripciones**: una copia restaurada no debe conectarse a los nodos reales.
4. Compara las filas de cada tabla contra el manifiesto.
5. Corre las pruebas SQL de A5, A6, A7, A9, A13 y A20.

Evidencia: `docs\evidencias\a17_restauracion.txt`.

## Resultado al probarlo (entorno de la IA, nodo Norte con los datos de A13)

| | |
|---|---|
| Base respaldada | 63 749 usuarios, 139 899 plantas, 559 862 cuidados, 100 000 filas del directorio |
| Tamaño del respaldo cifrado | 43 MB |
| Tiempo de respaldo | 11 s |
| Tiempo de restauración | 10 s |
| Filas restauradas | iguales al manifiesto en las 11 tablas; `app.region_local` igual |
| Pruebas SQL sobre la copia | **104 OK**: A5 17, A6 17, A7 24, A9 22, A13 14, A20 10 |
| Archivo con 1 byte cambiado | rechazado antes de descifrar |
| Contraseña equivocada | rechazado antes de descifrar |

Los tiempos de la computadora de Alexa y de la de quien restaura quedan en las evidencias `a17_*`.

## Recuperación real de un nodo (si se pierde la computadora)

1. En la computadora nueva: VPN (C9) y `db\nodo\instalar_nodo.ps1 -Fase base` (A10). Eso crea las cuentas con sus contraseñas del `.env`.
2. Restaurar el respaldo del nodo en vez de dejar la base vacía. Aún no está automatizado para `pg-nodo`: hoy el script restaura en `pg-restaurado`.
3. Rearmar la replicación con las fases `publicar` y `suscribir` de A10, y TLS con las fases `solicitud` y `activar` de A14.
4. Lo que cambió después del respaldo **no se pierde si su región tiene copia en otro nodo**: la copia del anillo (A11) se vuelve a sincronizar sola. El respaldo cubre el caso en que se pierden **los dos** nodos que tienen esa región, o un error humano que la replicación copiaría también, como un `DELETE` equivocado.

## Límites y qué falta decidir

- **Frecuencia y cuánto se guarda:** el equipo decide cada cuánto se respalda (por ejemplo, diario con el Programador de tareas de Windows) y cuántos respaldos se conservan. Cuanto más espaciados, más datos se pueden perder (RPO).
- **Sin PITR:** se puede volver al momento del último respaldo, no a cualquier minuto.
- **MongoDB** (lecturas de sensores) no entra en este respaldo. Las lecturas se pueden volver a generar y expiran con el TTL de A15. Si el equipo decide que importan, se respaldan con `mongodump` y el mismo cifrado.
- Este README no decide la política de retención de datos personales (B20). Si un respaldo guarda datos de una persona que pidió su borrado, aplica lo que el equipo decida ahí.
