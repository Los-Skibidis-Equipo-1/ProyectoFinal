// =====================================================================
// A15 · Pruebas del MongoDB de una región (se corre en cada uno).
// Responsable: Alexa Yalee Sánchez Tejeda
// IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
//
//   docker exec -e REGION=1 -e MONGO_PASS_API -e MONGO_TTL_DIAS mongo-norte \
//       mongosh --quiet --nodb /tmp/mongo/a15_pruebas_mongo.js
//
// Las lecturas de prueba se insertan con fecha del año 2001: el TTL las
// borra solo (la prueba 10 lo comprueba), porque la cuenta de la API no
// tiene permiso de borrar.
// =====================================================================
const BASE = process.env.MONGO_BASE || 'plantas';
const USUARIO_API = process.env.MONGO_USUARIO_API || 'plantas_api';
const REGION = parseInt(process.env.REGION, 10);
const TTL_DIAS = parseInt(process.env.MONGO_TTL_DIAS || '90', 10);
let fallos = 0;

function verifica(prueba, condicion, detalle) {
  if (condicion) print('OK    ' + prueba + (detalle ? '  (' + detalle + ')' : ''));
  else { print('FALLO ' + prueba + (detalle ? '  (' + detalle + ')' : '')); fallos++; }
}
// Corre fn y regresa el código de error de MongoDB (o null si no falló).
function codigo(fn) {
  try { fn(); return null; } catch (e) { return e.code ?? [].concat(e.writeErrors || [])[0]?.code ?? -1; }
}

// Conexión de administración (solo para ver índices y acelerar el TTL en el laboratorio).
const raiz = new Mongo('mongodb://127.0.0.1:27017');
raiz.getDB('admin').auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD);
const colRaiz = raiz.getDB(BASE).getCollection('lectura_sensor');

// Conexión de la API (como B14).
const api = new Mongo('mongodb://127.0.0.1:27017');
const baseApi = api.getDB(BASE);
baseApi.auth(USUARIO_API, process.env.MONGO_PASS_API);
const col = baseApi.getCollection('lectura_sensor');

const S = '00000000-0000-4000-8000-0000000000a' + REGION;   // sensor de prueba
const P = '00000000-0000-4000-8000-0000000000b' + REGION;   // planta de prueba
const viejo = new Date('2001-01-01T00:00:00.000Z');
function lectura(extra) {
  const ts = extra.timestamp || viejo;
  return Object.assign({ _id: S + '|' + ts.getTime(), sensor_id: S, planta_id: P,
                         region_id: NumberInt(REGION), tipo: 'humedad', timestamp: ts,
                         humedad_suelo_pct: 42.5 }, extra);
}

// 1. Índices: exactamente los de B14 + el TTL.
const indices = colRaiz.getIndexes();
const nombres = indices.map(i => i.name).sort();
verifica('1 índices = _id + los 2 de B14 + TTL', JSON.stringify(nombres) ===
  JSON.stringify(['_id_', 'planta_id_1_timestamp_1', 'sensor_id_1_timestamp_-1', 'ttl_timestamp']), nombres.join(', '));
const ttl = indices.find(i => i.name === 'ttl_timestamp');
verifica('2 TTL de ' + TTL_DIAS + ' días sobre timestamp', ttl && ttl.expireAfterSeconds === TTL_DIAS * 86400);

// 3-8. Validador y permisos de la cuenta de la API.
const ok = lectura({});
let c = codigo(() => col.insertOne(ok));
verifica('3 la API inserta una lectura válida', c === null || c === 11000);
verifica('4 la misma lectura otra vez se rechaza por _id (idempotencia de B14)', codigo(() => col.insertOne(ok)) === 11000);
verifica('5 la API puede leer (find)', col.findOne({ _id: ok._id }) !== null);
const t2 = new Date(viejo.getTime() + 1000);
verifica('6a validador: humedad 150 % se rechaza', codigo(() => col.insertOne(lectura({ timestamp: t2, humedad_suelo_pct: 150 }))) === 121);
verifica('6b validador: lectura de OTRA región se rechaza', codigo(() => col.insertOne(lectura({ timestamp: t2, region_id: NumberInt(REGION % 3 + 1) }))) === 121);
verifica('6c validador: humedad con temperatura (medidas cruzadas) se rechaza', codigo(() => col.insertOne(lectura({ timestamp: t2, temperatura_c: 20 }))) === 121);
verifica('6d validador: campo extra se rechaza', codigo(() => col.insertOne(lectura({ timestamp: t2, notas: 'x' }))) === 121);
verifica('6e validador: sensor_id que no es UUID se rechaza', codigo(() => col.insertOne(lectura({ timestamp: t2, sensor_id: 'abc' }))) === 121);
verifica('6f validador: fecha como texto se rechaza', codigo(() => col.insertOne(Object.assign(lectura({ timestamp: t2 }), { timestamp: '2001-01-01' }))) === 121);
const amb = { _id: S + '|' + (viejo.getTime() + 2000), sensor_id: S, planta_id: P, region_id: NumberInt(REGION),
              tipo: 'ambiente', timestamp: new Date(viejo.getTime() + 2000), temperatura_c: 21.5, humedad_relativa_pct: 48 };
c = codigo(() => col.insertOne(amb));
verifica('6g validador: lectura de ambiente válida entra', c === null || c === 11000);
verifica('7a la API NO puede borrar', codigo(() => col.deleteOne({ _id: ok._id })) === 13);
verifica('7b la API NO puede modificar', codigo(() => col.updateOne({ _id: ok._id }, { $set: { humedad_suelo_pct: 1 } })) === 13);
verifica('7c la API NO puede crear índices', codigo(() => col.createIndex({ tipo: 1 })) === 13);
verifica('7d la API NO puede tocar otra colección', codigo(() => baseApi.getCollection('otra').insertOne({ a: 1 })) === 13);

// 8-9. Las consultas de B14 usan su índice (no recorren toda la colección).
const p8 = JSON.stringify(col.find({ sensor_id: S }).sort({ timestamp: -1 }).limit(100).explain());
verifica('8 Q8 (últimas de un sensor) usa sensor_id_1_timestamp_-1',
  p8.includes('"indexName":"sensor_id_1_timestamp_-1"') && !p8.includes('COLLSCAN'));
const p9 = JSON.stringify(col.find({ planta_id: P, timestamp: { $gte: viejo, $lt: new Date('2001-01-31') } })
  .sort({ timestamp: -1 }).limit(100).explain());
verifica('9 Q9 (planta en un rango) usa planta_id_1_timestamp_1',
  p9.includes('"indexName":"planta_id_1_timestamp_1"') && !p9.includes('COLLSCAN'));

// 10. El TTL borra las lecturas viejas. En el laboratorio se baja la revisión del TTL a 5 s
//     (por omisión MongoDB revisa cada 60 s); en producción no se toca.
raiz.getDB('admin').runCommand({ setParameter: 1, ttlMonitorSleepSecs: 5 });
const inicio = Date.now();
while (colRaiz.countDocuments({ sensor_id: S }) > 0 && Date.now() - inicio < 90000) sleep(1000);
verifica('10 el TTL borró solo las lecturas de prueba de 2001', colRaiz.countDocuments({ sensor_id: S }) === 0,
  Math.round((Date.now() - inicio) / 1000) + ' s');

// Resumen
const total = colRaiz.countDocuments({});
const otras = colRaiz.countDocuments({ region_id: { $ne: REGION } });
verifica('11 ninguna lectura de otra región en este nodo', otras === 0, total + ' lecturas en total');
print('');
print(fallos === 0 ? 'Pruebas de A15 terminadas: todas OK' : 'Pruebas de A15: ' + fallos + ' FALLO(S)');
quit(fallos === 0 ? 0 : 1);
