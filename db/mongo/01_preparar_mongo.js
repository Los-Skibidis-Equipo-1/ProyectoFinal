// =====================================================================
// A15 · Prepara el MongoDB de UNA región para las lecturas de sensores.
// Responsable: Alexa Yalee Sánchez Tejeda
// IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
//
// D-01 §7: un MongoDB por región, sin réplica entre ellos. La API (B14,
// api/plantas/datos/mongo.py) solo lee e inserta; TODO lo que es
// administración (colección, validador, índices, TTL, cuenta) está aquí y
// se corre con la cuenta root del contenedor.
//
// Se corre DENTRO del contenedor (iniciar_lab.ps1 ya lo hace):
//   docker exec -e REGION=1 -e MONGO_PASS_API -e MONGO_TTL_DIAS mongo-norte \
//       mongosh --quiet --nodb /tmp/mongo/01_preparar_mongo.js
// Ninguna contraseña va en la línea de comandos: la de root la tiene el
// contenedor (MONGO_INITDB_ROOT_*) y la de la API llega por -e.
//
// Es idempotente: se puede correr las veces que sea.
// =====================================================================

const BASE = process.env.MONGO_BASE || 'plantas';
const COLECCION = 'lectura_sensor';              // mongo.py: COLECCION
const USUARIO_API = process.env.MONGO_USUARIO_API || 'plantas_api';
const ROL_API = 'lecturas_api';
const REGION = parseInt(process.env.REGION, 10);
const TTL_DIAS = parseInt(process.env.MONGO_TTL_DIAS || '90', 10);

function fallar(mensaje) { print('ERROR: ' + mensaje); quit(1); }
if (![1, 2, 3].includes(REGION)) fallar('REGION debe ser 1, 2 o 3');
if (!process.env.MONGO_PASS_API) fallar('falta MONGO_PASS_API (.env)');
if (!(TTL_DIAS >= 1 && TTL_DIAS <= 3650)) fallar('MONGO_TTL_DIAS debe ser un entero de 1 a 3650');

const conexion = new Mongo('mongodb://127.0.0.1:27017');
const admin = conexion.getDB('admin');
admin.auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD);
const base = conexion.getDB(BASE);

// ---------------------------------------------------------------------
// 1. Colección con validador: el mismo documento que arma B14
//    (LecturaSensor.a_documento + _id = "<sensor_id>|<milisegundos>").
//    region_id solo puede ser la de ESTE nodo: una lectura de otra región
//    aquí sería un error de enrutamiento de la API.
// ---------------------------------------------------------------------
const UUID = '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$';
const NUMERO = ['double', 'int', 'long', 'decimal'];
const validador = {
  $jsonSchema: {
    bsonType: 'object',
    required: ['_id', 'sensor_id', 'planta_id', 'region_id', 'tipo', 'timestamp'],
    additionalProperties: false,
    properties: {
      _id: { bsonType: 'string', pattern: UUID.slice(0, -1) + '\\|[0-9]{1,15}$' },
      sensor_id: { bsonType: 'string', pattern: UUID },
      planta_id: { bsonType: 'string', pattern: UUID },
      region_id: { bsonType: ['int', 'long'], enum: [REGION] },
      tipo: { enum: ['humedad', 'ambiente'] },
      timestamp: { bsonType: 'date' },
      humedad_suelo_pct: { bsonType: NUMERO, minimum: 0, maximum: 100 },
      temperatura_c: { bsonType: NUMERO, minimum: -20, maximum: 60 },
      humedad_relativa_pct: { bsonType: NUMERO, minimum: 0, maximum: 100 },
    },
    // Cada tipo trae SUS medidas y ninguna del otro (como en B7/B8).
    oneOf: [
      { properties: { tipo: { enum: ['humedad'] } },
        required: ['humedad_suelo_pct'],
        not: { anyOf: [{ required: ['temperatura_c'] }, { required: ['humedad_relativa_pct'] }] } },
      { properties: { tipo: { enum: ['ambiente'] } },
        required: ['temperatura_c', 'humedad_relativa_pct'],
        not: { required: ['humedad_suelo_pct'] } },
    ],
  },
};

if (base.getCollectionInfos({ name: COLECCION }).length === 0) {
  base.createCollection(COLECCION, { validator: validador, validationLevel: 'strict', validationAction: 'error' });
  print('1. Colección ' + BASE + '.' + COLECCION + ' creada con validador (región ' + REGION + ')');
} else {
  base.runCommand({ collMod: COLECCION, validator: validador, validationLevel: 'strict', validationAction: 'error' });
  print('1. Colección ' + BASE + '.' + COLECCION + ' ya existía: validador actualizado (región ' + REGION + ')');
}
const col = base.getCollection(COLECCION);

// ---------------------------------------------------------------------
// 2. Índices: los dos que usa B14 (mongo.py: INDICES) + la expiración.
//    El TTL necesita un índice de UN solo campo; MongoDB borra un
//    documento cuando timestamp + expireAfterSeconds ya pasó.
// ---------------------------------------------------------------------
col.createIndex({ sensor_id: 1, timestamp: -1 }, { name: 'sensor_id_1_timestamp_-1' });   // Q8
col.createIndex({ planta_id: 1, timestamp: 1 }, { name: 'planta_id_1_timestamp_1' });     // Q9
const segundos = TTL_DIAS * 24 * 3600;
const ttl = col.getIndexes().find(i => JSON.stringify(i.key) === JSON.stringify({ timestamp: 1 }));
if (!ttl) {
  col.createIndex({ timestamp: 1 }, { name: 'ttl_timestamp', expireAfterSeconds: segundos });
} else if (ttl.expireAfterSeconds !== segundos) {
  base.runCommand({ collMod: COLECCION, index: { keyPattern: { timestamp: 1 }, expireAfterSeconds: segundos } });
}
print('2. Índices: ' + col.getIndexes().map(i => i.name + (i.expireAfterSeconds ? ' (TTL ' + i.expireAfterSeconds / 86400 + ' días)' : '')).join(', '));

// ---------------------------------------------------------------------
// 3. Cuenta de la API: solo find e insert en la colección de lecturas.
//    Sin update, delete, índices ni otras colecciones (mínimo privilegio).
// ---------------------------------------------------------------------
const privilegios = [{ resource: { db: BASE, collection: COLECCION }, actions: ['find', 'insert'] }];
if (base.getRole(ROL_API)) base.updateRole(ROL_API, { privileges: privilegios, roles: [] });
else base.createRole({ role: ROL_API, privileges: privilegios, roles: [] });

const roles = [{ role: ROL_API, db: BASE }];
if (base.getUser(USUARIO_API)) base.updateUser(USUARIO_API, { pwd: process.env.MONGO_PASS_API, roles: roles });
else base.createUser({ user: USUARIO_API, pwd: process.env.MONGO_PASS_API, roles: roles });
print('3. Cuenta ' + USUARIO_API + ' (autenticación en "' + BASE + '") con rol ' + ROL_API + ': find + insert');
print('Listo: MongoDB de la región ' + REGION + ' preparado.');
