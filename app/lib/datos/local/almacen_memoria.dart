import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/local/almacen_sesion.dart';
import 'package:plantas_app/datos/local/serializacion_local.dart';

/// [AlmacenLocal] en memoria, para las pruebas. Pasa por el mismo JSON que
/// las implementaciones reales, así se prueba también la serialización.
class AlmacenMemoria implements AlmacenLocal {
  String? _texto;

  @override
  Future<Instantanea?> leer() async => instantaneaDesdeTexto(_texto);

  @override
  Future<void> guardar(Instantanea instantanea) async {
    _texto = instantaneaATexto(instantanea);
  }

  @override
  Future<void> borrar() async {
    _texto = null;
  }
}

/// [AlmacenSesion] en memoria, para las pruebas.
class AlmacenSesionMemoria implements AlmacenSesion {
  SesionGuardada? _sesion;

  @override
  Future<SesionGuardada?> leer() async => _sesion;

  @override
  Future<void> guardar(SesionGuardada sesion) async {
    _sesion = sesion;
  }

  @override
  Future<void> borrar() async {
    _sesion = null;
  }
}
