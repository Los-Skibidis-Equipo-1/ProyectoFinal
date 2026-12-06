import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/local/serializacion_local.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// [AlmacenLocal] con `shared_preferences`: la alternativa para web
/// (`localStorage` del navegador) y escritorio (archivo en la carpeta de
/// datos de la app). Guarda la instantánea como un solo texto JSON.
class AlmacenPreferencias implements AlmacenLocal {
  static const clave = 'cache_plantas';

  @override
  Future<Instantanea?> leer() async {
    final prefs = await SharedPreferences.getInstance();
    return instantaneaDesdeTexto(prefs.getString(clave));
  }

  @override
  Future<void> guardar(Instantanea instantanea) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(clave, instantaneaATexto(instantanea));
  }

  @override
  Future<void> borrar() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(clave);
  }
}
