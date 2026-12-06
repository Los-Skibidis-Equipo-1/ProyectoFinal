import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';

/// Copia de lo último que llegó de la API, guardada en el dispositivo para
/// mostrarla cuando no hay conexión.
class Instantanea {
  const Instantanea({
    required this.usuario,
    required this.guardadoEn,
    required this.plantas,
    required this.especies,
    required this.alertas,
  });

  /// Correo de quien tenía la sesión: una instantánea de otra persona nunca
  /// se muestra.
  final String usuario;
  final DateTime guardadoEn;
  final List<Planta> plantas;
  final List<Especie> especies;
  final List<Alerta> alertas;
}

/// Interfaz del almacenamiento local de los datos (caché).
///
/// Implementaciones:
/// - [AlmacenSqlite]: Android, en una base SQLite privada de la app.
/// - [AlmacenPreferencias]: web (localStorage) y escritorio (archivo en la
///   carpeta de datos de la app). Es la alternativa, porque `sqflite` no
///   funciona en web y en escritorio necesita otro paquete.
/// - [AlmacenMemoria]: pruebas.
///
/// Si lo guardado está dañado o es de una versión vieja, [leer] devuelve
/// `null`: la caché se ignora, no truena la app.
abstract interface class AlmacenLocal {
  Future<Instantanea?> leer();

  /// Reemplaza la instantánea guardada (solo se guarda una: la más reciente).
  Future<void> guardar(Instantanea instantanea);

  Future<void> borrar();
}
