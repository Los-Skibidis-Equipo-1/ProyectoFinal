import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/local/serializacion_local.dart';
import 'package:sqflite/sqflite.dart';

/// [AlmacenLocal] en SQLite (`sqflite`), para Android.
///
/// La base vive en la carpeta privada de la app (otras apps no la pueden
/// leer). Tiene una sola tabla con una sola fila: la instantánea más
/// reciente, como JSON. Es una caché, no la base principal: la fuente de
/// verdad siguen siendo PostgreSQL y MongoDB detrás de la API.
class AlmacenSqlite implements AlmacenLocal {
  AlmacenSqlite({this.nombreArchivo = 'plantas_cache.db'});

  final String nombreArchivo;
  Future<Database>? _base;

  static const _tabla = 'instantanea';

  Future<Database> _abrir() => _base ??= () async {
    final carpeta = await getDatabasesPath();
    return openDatabase(
      '$carpeta/$nombreArchivo',
      version: 1,
      onCreate: (db, _) => db.execute('''
        CREATE TABLE $_tabla (
          id          INTEGER PRIMARY KEY CHECK (id = 1),
          usuario     TEXT NOT NULL,
          guardado_en TEXT NOT NULL,
          datos       TEXT NOT NULL
        )
      '''),
    );
  }();

  @override
  Future<Instantanea?> leer() async {
    final db = await _abrir();
    final filas = await db.query(_tabla, where: 'id = ?', whereArgs: [1]);
    if (filas.isEmpty) return null;
    return instantaneaDesdeTexto(filas.first['datos'] as String?);
  }

  @override
  Future<void> guardar(Instantanea instantanea) async {
    final db = await _abrir();
    await db.insert(_tabla, {
      'id': 1,
      'usuario': instantanea.usuario,
      'guardado_en': instantanea.guardadoEn.toUtc().toIso8601String(),
      'datos': instantaneaATexto(instantanea),
    }, conflictAlgorithm: ConflictAlgorithm.replace);
  }

  @override
  Future<void> borrar() async {
    final db = await _abrir();
    await db.delete(_tabla);
  }
}
