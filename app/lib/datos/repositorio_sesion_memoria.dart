import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_sesion.dart';
import 'package:plantas_app/dominio/usuario.dart';

/// Implementación en memoria de [RepositorioSesion] (sesión simulada).
///
/// - Las cuentas registradas se guardan en un mapa mientras la app corre.
/// - Un correo registrado necesita su contraseña; uno no registrado entra con
///   cualquier contraseña (para poder probar la app sin registrarse).
/// - Registrar un correo repetido falla, como el 409 de la API.
///
/// Las contraseñas nunca salen de este mapa en memoria. Con la API, la app ya
/// no las guarda: la API las verifica con scrypt.
class RepositorioSesionMemoria implements RepositorioSesion {
  RepositorioSesionMemoria({this.demora = Duration.zero});

  final Duration demora;
  final _cuentas = <String, NuevoUsuario>{};

  Future<void> _esperar() async {
    if (demora > Duration.zero) await Future<void>.delayed(demora);
  }

  @override
  Future<Usuario> iniciarSesion({
    required String correo,
    required String password,
  }) async {
    await _esperar();
    final clave = normalizarCorreo(correo);
    final cuenta = _cuentas[clave];
    if (cuenta != null && cuenta.password != password) {
      throw const ErrorDatos('Correo o contraseña incorrectos.');
    }
    return Usuario(correo: clave, nombre: cuenta?.nombre);
  }

  @override
  Future<void> registrar(NuevoUsuario datos) async {
    await _esperar();
    final clave = normalizarCorreo(datos.correo);
    if (_cuentas.containsKey(clave)) {
      throw const ErrorDatos('Ya existe una cuenta con ese correo.');
    }
    _cuentas[clave] = datos;
  }

  @override
  Future<void> cerrarSesion() => _esperar();

  /// En modo demo no se guarda la sesión: siempre se empieza en el login.
  @override
  Future<Usuario?> restaurarSesion() async => null;
}
