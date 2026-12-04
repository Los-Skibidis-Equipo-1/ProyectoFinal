// =====================================================================
// A15 · Carga las lecturas sintéticas de A13 en el MongoDB de su región.
// Responsable: Alexa Yalee Sánchez Tejeda
// IA: generado y revisado (Claude) — ver docs/bitacora-ia.md
//
// Entra con la cuenta de la API (plantas_api), no con root: así la carga
// misma prueba que esa cuenta puede insertar y que el validador acepta los
// documentos que arma B14.
//
//   docker exec -e REGION=1 -e MONGO_PASS_API -e ARCHIVO=/tmp/a13/lecturas_limpias_r1.jsonl \
//       mongo-norte mongosh --quiet --nodb /tmp/mongo/02_cargar_lecturas.js
//
// Idempotente: una lectura que ya está (mismo _id) se cuenta como repetida.
// =====================================================================
const fs = require('fs');
const BASE = process.env.MONGO_BASE || 'plantas';
const USUARIO_API = process.env.MONGO_USUARIO_API || 'plantas_api';
const ARCHIVO = process.env.ARCHIVO;
const LOTE = 1000;

if (!ARCHIVO || !fs.existsSync(ARCHIVO)) { print('ERROR: no existe ARCHIVO=' + ARCHIVO); quit(1); }

const conexion = new Mongo('mongodb://127.0.0.1:27017');
const base = conexion.getDB(BASE);
base.auth(USUARIO_API, process.env.MONGO_PASS_API);
const col = base.getCollection('lectura_sensor');

const lineas = fs.readFileSync(ARCHIVO, 'utf8').split('\n').filter(l => l.trim() !== '');
let nuevas = 0, repetidas = 0;
for (let i = 0; i < lineas.length; i += LOTE) {
  const lote = lineas.slice(i, i + LOTE).map(l => {
    const doc = EJSON.parse(l);              // {"$date": ...} -> Date
    doc.region_id = NumberInt(doc.region_id);  // como lo guarda pymongo (int32)
    return doc;
  });
  try {
    col.insertMany(lote, { ordered: false });
    nuevas += lote.length;
  } catch (e) {
    const errores = [].concat(e.writeErrors || []);
    const otros = errores.filter(w => (w.code ?? w.err?.code) !== 11000);
    if (errores.length === 0 || otros.length > 0) {
      print('ERROR al insertar: ' + (otros[0]?.errmsg ?? otros[0]?.err?.errmsg ?? e.message));
      quit(1);
    }
    repetidas += errores.length;
    nuevas += lote.length - errores.length;
  }
}
print(`Región ${process.env.REGION}: ${lineas.length} lecturas en el archivo, ${nuevas} nuevas, ${repetidas} ya estaban.`);
