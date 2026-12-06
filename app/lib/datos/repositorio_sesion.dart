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

  /// Cierra la sesión: olvida el token y lo borra del dispositivo.
  Future<void> cerrarSesion();

  /// Recupera la sesión guardada en el dispositivo (si la hay) SIN usar la
  /// red, para que al abrir la app sin conexión se vean los datos guardados.
  /// Devuelve `null` si no hay sesión guardada.
  Future<Usuario?> restaurarSesion();
}
