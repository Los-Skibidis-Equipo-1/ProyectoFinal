# Lecturas de sensores en MongoDB (B14)

Cómo guarda y consulta la API las lecturas de humedad, temperatura y humedad
relativa. Código: `api/plantas/datos/mongo.py` (repositorio),
`api/plantas/servicios/lecturas.py` (servicio) y la ruta
`GET /plantas/{planta_id}/lecturas`. Pruebas: `api/tests/datos/test_mongo.py`,
`api/tests/servicios/test_lecturas.py` y `api/tests/web/test_lecturas.py`.

## Qué hace

| Pieza | Qué promete |
|---|---|
| `NodosMongo` | Un cliente por región, abierto hasta que se usa. Credencial propia de la API (`plantas_api`), `tz_aware=True` y tiempos máximos de espera. |
| `guardar_lectura` | La lectura va **solo** al MongoDB de su región (`lectura.region_id`). Es idempotente: el `_id` es `sensor_id\|milisegundos UTC`, así que repetir una escritura no duplica. Si el nodo no responde se reintenta 3 veces (1 s entre intentos) y luego lanza `LecturaNoGuardada`. |
| `ultimas_lecturas_de_sensor` (Q8) | Las últimas de un sensor, la más nueva primero. Límite de 1 a 1000. |
| `lecturas_de_planta` (Q9) | Las de una planta entre `desde` (incluida) y `hasta` (excluida), de la más vieja a la más nueva. Máximo 31 días y 1000 lecturas; si hay más, quedan las más recientes. |
| `ServicioDeLecturas` | Antes de tocar MongoDB comprueba en PostgreSQL que la planta es de la persona del token. Una planta ajena da 404 igual que una inexistente y MongoDB ni se consulta. |

## Decisiones de seguridad

- **Región y persona salen del token**, nunca de la URL ni del cuerpo.
- **Sin inyección de operadores**: los filtros se arman solo con UUID ya
  validados (como texto) y fechas `datetime`. Un `{"$ne": ""}` o un texto raro
  se rechaza antes de llegar a MongoDB. Las pruebas comprueban la forma exacta
  del filtro.
- **Errores sin datos internos**: el mensaje del servidor no se devuelve ni se
  anota (solo el nombre del tipo de error). Nodo caído al leer: 503; error
  inesperado: 500 genérico.
- **Contraseña** en `MONGO_PASS_API`, fuera de `repr` y de los mensajes.
- **Documentos dañados** en la base (fuera de rango, tipo desconocido) se omiten
  y se anota cuántos fueron; no se anotan sus valores.
- Las fechas deben llevar zona horaria (si no, 422). Se guardan en milisegundos
  porque es lo que BSON conserva.

## Lo que debe existir en cada MongoDB (A15, Alexa)

La API **no crea índices ni usuarios**: su cuenta solo lee y escribe. Para que
las consultas de arriba no recorran toda la colección hacen falta:

1. Índice `(sensor_id: 1, timestamp: -1)` para Q8.
2. Índice `(planta_id: 1, timestamp: 1)` para Q9.
3. Índice de expiración (TTL) sobre `timestamp`, con los días que se decidan.
4. Usuario `plantas_api` con rol `readWrite` solo sobre la base `plantas`
   (`authSource` = la misma base). Contraseña en `MONGO_PASS_API`.
5. Colección `lectura_sensor` en la base `plantas` (o los nombres que se
   acuerden y se pongan en `MONGO_BASE`).

La constante `INDICES` de `mongo.py` los lista, y una prueba comprueba que cada
consulta de la API usa solo campos que esos índices cubren.

## Variables de entorno

Están en `.env.example`. Los nombres (`MONGO_PASS_API`, `MONGO_<REGION>_HOST`,
`API_MONGO_<REGION>_HOST` y `_PUERTO`, `MONGO_BASE`, `MONGO_USUARIO_API`,
`MONGO_AUTH_BASE`) son una propuesta mía: **hay que confirmarlos con A15**.

## Qué no se probó

No había `pymongo` ni un servidor MongoDB en el entorno donde se escribió esto
(sin red), así que las pruebas usan un MongoDB de mentira
(`api/tests/datos/falsos_mongo.py`) que imita lo que la API usa: milisegundos,
`_id` único y los errores de `pymongo`. Falta comprobar con el servidor real,
cuando A15 lo levante:

- que `pymongo` abra la conexión con las opciones indicadas y los errores
  tengan la jerarquía esperada (`ServerSelectionTimeoutError` es un
  `ConnectionFailure`, `DuplicateKeyError` es un `OperationFailure`);
- que una lectura guardada quede en el MongoDB de su región y no en otro (el
  criterio de aceptación del issue #34);
- que los índices existan y las consultas los usen (`explain()`).

Por eso el pull request usa `Refs #34` y no `Closes #34`.
