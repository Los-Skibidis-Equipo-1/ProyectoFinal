// =====================================================================
// A18 · Q8 y Q9 (MongoDB, lecturas de sensores) con la carga real de A13.
// Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
//
// Se corre dentro del MongoDB de una región del laboratorio (iniciar_lab.ps1
// -Datos lo hace en los 3):
//   docker exec -e REPETICIONES=7 mongo-norte mongosh --quiet --nodb /tmp/a18_explain_mongo.js
// Solo lee. "Sin índice" = hint({$natural: 1}): MongoDB recorre la colección
// completa aunque el índice exista (no se borra nada).
// =====================================================================
const N = parseInt(process.env.REPETICIONES || '7', 10);
const conexion = new Mongo('mongodb://127.0.0.1:27017');
conexion.getDB('admin').auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD);
const col = conexion.getDB(process.env.MONGO_BASE || 'plantas').getCollection('lectura_sensor');
const total = col.countDocuments({});
if (total === 0) { print('ERROR: no hay lecturas (corre iniciar_lab.ps1 -Datos)'); quit(1); }

// Peor caso: el sensor y la planta con más lecturas; el rango de Q9 es el
// último día que hay datos (A13 genera con fecha fija).
const sensor = col.aggregate([{ $group: { _id: '$sensor_id', n: { $sum: 1 } } }, { $sort: { n: -1, _id: 1 } }, { $limit: 1 }]).toArray()[0]._id;
const planta = col.aggregate([{ $group: { _id: '$planta_id', n: { $sum: 1 } } }, { $sort: { n: -1, _id: 1 } }, { $limit: 1 }]).toArray()[0]._id;
const ultima = col.find({ planta_id: planta }).sort({ timestamp: -1 }).limit(1).toArray()[0].timestamp;
const desde = new Date(ultima.getTime() - 24 * 3600 * 1000);

const consultas = [
  ['Q8 últimas 100 lecturas de un sensor', () => col.find({ sensor_id: sensor }).sort({ timestamp: -1 }).limit(100)],
  ['Q9 lecturas de una planta en un día', () => col.find({ planta_id: planta, timestamp: { $gte: desde, $lte: ultima } }).sort({ timestamp: 1 })],
];

function medir(armar, sinIndice) {
  const tiempos = []; let ex = null;
  for (let i = 0; i <= N; i++) {
    let cursor = armar();
    if (sinIndice) cursor = cursor.hint({ $natural: 1 });
    ex = cursor.explain('executionStats');
    if (i > 0) tiempos.push(ex.executionStats.executionTimeMillis);
  }
  tiempos.sort((a, b) => a - b);
  const plan = JSON.stringify(ex.queryPlanner.winningPlan);
  const indice = (plan.match(/"indexName":"([^"]+)"/) || [null, null])[1];
  return {
    mediana: tiempos[Math.floor(tiempos.length / 2)],
    devueltos: ex.executionStats.nReturned,
    revisados: ex.executionStats.totalDocsExamined,
    llaves: ex.executionStats.totalKeysExamined,
    plan: indice ? 'IXSCAN ' + indice : (plan.includes('COLLSCAN') ? 'COLLSCAN' : 'otro'),
  };
}

print(`A18 · MongoDB región ${process.env.REGION || '?'} · ${total} lecturas · ${N} repeticiones (mediana; la primera no cuenta)`);
print('');
print('consulta | con índice ms | sin índice ms | devueltos | docs revisados con / sin | plan con | plan sin');
for (const [nombre, armar] of consultas) {
  const c = medir(armar, false), s = medir(armar, true);
  print(`${nombre} | ${c.mediana} | ${s.mediana} | ${c.devueltos} | ${c.revisados} / ${s.revisados} | ${c.plan} | ${s.plan}`);
}
