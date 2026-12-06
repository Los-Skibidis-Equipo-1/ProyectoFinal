import 'package:plantas_app/dominio/usuario.dart';

/// Interfaz del acceso a las cuentas: iniciar sesión, registrarse y cerrar.
///
/// Hoy la cumple [RepositorioSesionMemoria]; con la integración la cumplirá
/// uno que llame a `POST /sesion` y `POST /registro` de la API y guarde el
/// token. Si algo falla, los métodos lanzan `ErrorDatos`.
abstract interface class RepositorioSesion {
  Future<Usuario> iniciarSesion({
    required String correo,
    required String password,
  });

  Future<void> registrar(NuevoUsuario datos);

  /// Cierra la sesión del lado del servidor (cuando haya API: borra el token).
  Future<void> cerrarSesion();
}
