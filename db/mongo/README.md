# A15 · MongoDB por región (lecturas de sensores)

Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude), ver `docs/bitacora-ia.md`.

Según D-01 §7 hay **un MongoDB por región**. No se replican entre ellos ni usan sharding:
cada uno guarda solo las lecturas de su región. La API (B14,
`api/plantas/datos/mongo.py`) elige el nodo según `region_id`.

En el laboratorio son `mongo-norte`, `mongo-centro` y `mongo-sur`
(`db/lab/docker-compose.yml`). Desde tu computadora se llega por
`localhost:27041`, `27042` y `27043`.

## Qué deja listo `01_preparar_mongo.js`

| Pieza | Detalle |
|---|---|
| Base y colección | `plantas.lectura_sensor` (los nombres que usa B14) |
| Validador (`$jsonSchema`, estricto) | El documento de B14 exacto: `_id = "<sensor_id>\|<milisegundos>"`. Los UUID van en minúsculas. `region_id` solo puede ser **la de ese nodo**. `tipo` es `humedad` o `ambiente` y cada uno lleva **solo sus medidas** (humedad 0–100, temperatura −20 a 60). `timestamp` es fecha BSON. No se admiten campos de más. |
| Índice Q8 | `{sensor_id: 1, timestamp: -1}`: las últimas lecturas de un sensor |
| Índice Q9 | `{planta_id: 1, timestamp: 1}`: las lecturas de una planta en un rango |
| TTL | `{timestamp: 1}` con `expireAfterSeconds = MONGO_TTL_DIAS × 86 400` (90 días si no se define) |
| Cuenta `plantas_api` | Se autentica en la base `plantas`. Su rol `lecturas_api` solo tiene `find` e `insert` sobre esa colección: no puede borrar, modificar, crear índices ni tocar otra colección. |

Se corre con la cuenta root del contenedor (`MONGO_INITDB_ROOT_*`), que lo lee de su
propio entorno. La contraseña de la API llega con `docker exec -e MONGO_PASS_API`, así que
**ninguna contraseña aparece en la línea de comandos**. Se puede correr las veces que
sea: actualiza el validador, el TTL y la contraseña sin duplicar nada.

## Plazo del TTL: falta que lo decida el equipo

Los 90 días son una **propuesta**, no una decisión. Al definirlo hay que considerar:

* Las gráficas de B16 y las consultas Q9 piden rangos de hasta 31 días
  (`DIAS_MAXIMOS_POR_CONSULTA` en `mongo.py`).
* Con 15 minutos entre lecturas, cada sensor genera unas 2 900 lecturas por mes.
* Si una lectura no se borra, se guarda un dato del hogar sin fecha de caducidad. Eso
  toca la minimización de datos que Andrea revisa en Seguridad.

Cuando el equipo decida el plazo, se registra en `docs/registro-decisiones.md` y se pone
en `MONGO_TTL_DIAS` del `.env`. Al volver a correr `01_preparar_mongo.js` el índice se
ajusta solo (`collMod`), sin borrarlo.

## Pruebas (`db/tests/a15_pruebas_mongo.js`)

Son 20 pruebas por nodo. Las inserciones las hace la cuenta de la API y el TTL borra las
lecturas de prueba.

1. Índices exactos: `_id`, los 2 de B14 y el TTL.
2. TTL con el plazo configurado.
3. La API inserta una lectura válida.
4. Una lectura repetida se rechaza por `_id` (la idempotencia de B14).
5. La API lee.
6. El validador rechaza (código 121): humedad 150 %, otra región, medidas cruzadas, un
   campo de más, un UUID mal formado y una fecha como texto. Acepta una lectura de
   ambiente válida.
7. Sin permiso (código 13): borrar, modificar, crear índices y escribir en otra colección.
8. Q8 usa su índice: `IXSCAN`, sin `COLLSCAN`.
9. Q9 usa su índice.
10. El TTL borra las lecturas de prueba. Tienen fecha de 2001, así que expiran de
    inmediato. En el laboratorio la revisión del TTL se baja a 5 s; por omisión es cada
    60 s.
11. El nodo no guarda lecturas de otra región.

## Carga de las lecturas de A13 (`02_cargar_lecturas.js`)

Las lecturas se cargan **con la cuenta `plantas_api`**, no con root. Así la carga misma
comprueba que esa cuenta puede insertar y que el validador acepta los documentos tal como
los arma B14. Se insertan en lotes de 1 000. Si una lectura ya estaba, se cuenta como
repetida y no truena.

## Para el nodo de cada computadora (VPN)

Los mismos dos scripts sirven en el MongoDB de cada computadora: se cambian el contenedor
y `REGION`. Qué puertos se abren en la VPN lo definen C9 y A10. **No se abre el puerto
27017 fuera de la VPN.**
