import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// Revisa que se respeten las capas leyendo los `import` de cada archivo.
///
///   ui/ (pantallas y widgets)  →  ui/estado/ (controladores)
///        →  datos/ (interfaces)  →  dominio/
///
/// Si alguien rompe una regla (por ejemplo, una pantalla que importa el
/// repositorio en memoria), esta prueba falla en el CI.
void main() {
  List<String> importsDe(File archivo) => RegExp(
    r"^import '([^']+)';",
    multiLine: true,
  ).allMatches(archivo.readAsStringSync()).map((m) => m.group(1)!).toList();

  Iterable<File> dartEn(String carpeta) =>
      Directory(carpeta)
          .listSync(recursive: true)
          .whereType<File>()
          .where((f) => f.path.endsWith('.dart'));

  String nombre(File f) => f.path.replaceAll(r'\', '/');

  test('el dominio es Dart puro: no importa Flutter, datos ni ui', () {
    for (final archivo in dartEn('lib/dominio')) {
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.startsWith('package:flutter') ||
              ruta.contains('/datos/') ||
              ruta.contains('/ui/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('los datos no conocen la interfaz', () {
    for (final archivo in dartEn('lib/datos')) {
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.contains('/ui/') || ruta.startsWith('package:flutter/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('las pantallas y widgets no tocan la capa de datos', () {
    for (final archivo in dartEn('lib/ui')) {
      // Los controladores sí hablan con las interfaces de datos.
      if (nombre(archivo).contains('/ui/estado/')) continue;
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.contains('/datos/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('los controladores solo usan interfaces, no implementaciones', () {
    for (final archivo in dartEn('lib/ui/estado')) {
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.endsWith('_memoria.dart'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('solo datos/api/ usa el paquete http', () {
    for (final archivo in dartEn('lib')) {
      if (nombre(archivo).contains('/datos/api/')) continue;
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.startsWith('package:http/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('solo datos/local/ usa shared_preferences y sqflite', () {
    for (final archivo in dartEn('lib')) {
      if (nombre(archivo).contains('/datos/local/')) continue;
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.startsWith('package:shared_preferences/') ||
              ruta.startsWith('package:sqflite/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });

  test('solo ui/escaner/ usa la cámara (mobile_scanner) y qr_flutter', () {
    for (final archivo in dartEn('lib')) {
      if (nombre(archivo).contains('/ui/escaner/')) continue;
      for (final ruta in importsDe(archivo)) {
        expect(
          ruta.startsWith('package:mobile_scanner/') ||
              ruta.startsWith('package:qr_flutter/'),
          isFalse,
          reason: '${nombre(archivo)} importa $ruta',
        );
      }
    }
  });
}
