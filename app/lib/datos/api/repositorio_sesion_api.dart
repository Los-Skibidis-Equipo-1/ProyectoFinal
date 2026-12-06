import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/convertidores.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/local/almacen_sesion.dart';
import 'package:plantas_app/datos/repositorio_sesion.dart';
import 'package:plantas_app/dominio/usuario.dart';

/// [RepositorioSesion] contra la API: `POST /sesion` y `POST /registro`.
class RepositorioSesionApi implements RepositorioSesion {
  RepositorioSesionApi(this._api, {this._almacen});

  final ClienteApi _api;

  /// Dónde se guarda la sesión en el dispositivo. Sin almacén (pruebas), la
  /// sesión solo vive en memoria.
  final AlmacenSesion? _almacen;

  @override
  Future<Usuario> iniciarSesion({
    required String correo,
    required String password,
  }) async {
    // Una sesión vieja no debe viajar en la solicitud de inicio de sesión.
    _api.token = null;
    final respuesta = comoMapa(
      await _api.post('/sesion', {'correo': correo, 'password': password}),
    );
    final token = respuesta['token'];
    if (token is! String || token.isEmpty) {
      throw const ErrorDatos('El servidor no devolvió una sesión válida.');
    }
    _api.token = token;
    final usuario = usuarioDesdeJson(comoMapa(respuesta['usuario']));
    await _almacen?.guardar(SesionGuardada(token: token, usuario: usuario));
    return usuario;
  }

  @override
  Future<void> registrar(NuevoUsuario datos) async {
    await _api.post('/registro', registroAJson(datos));
  }

  /// La API no tiene ruta para cerrar sesión (el token caduca solo): basta
  /// con olvidar el token en la app y borrarlo del dispositivo.
  @override
  Future<void> cerrarSesion() async {
    _api.token = null;
    await _almacen?.borrar();
  }

  /// Sin red: solo lee el dispositivo. Si el token ya venció, la primera
  /// llamada a la API responde 401 y la app pide volver a entrar.
  @override
  Future<Usuario?> restaurarSesion() async {
    final guardada = await _almacen?.leer();
    if (guardada == null) return null;
    _api.token = guardada.token;
    return guardada.usuario;
  }
}
