// A16 · Muestra de monitoreo del MongoDB de una región (lectura_sensor).
// Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
// Lo corre db/monitoreo/monitorear.ps1 DENTRO del contenedor:
//   docker exec mongo-norte mongosh --quiet --nodb /tmp/mongo_muestra.js
// Usa la cuenta root del contenedor (MONGO_INITDB_ROOT_*): no pasa contraseñas.
const conexion = new Mongo('mongodb://127.0.0.1:27017');
conexion.getDB('admin').auth(process.env.MONGO_INITDB_ROOT_USERNAME, process.env.MONGO_INITDB_ROOT_PASSWORD);
const base = conexion.getDB(process.env.MONGO_BASE || 'plantas');
const existe = base.getCollectionInfos({ name: 'lectura_sensor' }).length > 0;
const st = existe ? base.getCollection('lectura_sensor').stats() : { count: 0, size: 0, storageSize: 0, totalIndexSize: 0 };
const srv = conexion.getDB('admin').serverStatus();
print(JSON.stringify({
  documentos: st.count,
  bytes_datos: st.size,
  bytes_almacenamiento: st.storageSize,
  bytes_indices: st.totalIndexSize,
  // Tamaño lógico (datos + índices): el tamaño en disco (storageSize) se
  // actualiza hasta el siguiente checkpoint de WiredTiger (cada 60 s), así
  // que justo después de una carga saldría casi en cero.
  bytes_total: st.size + st.totalIndexSize,
  conexiones: srv.connections.current,
  version: srv.version,
  encendido_segundos: srv.uptime,
}));
