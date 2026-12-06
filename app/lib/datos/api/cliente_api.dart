import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:plantas_app/datos/error_datos.dart';

/// Cliente HTTP de la API: manda y recibe JSON, agrega el token y convierte
/// TODOS los problemas (sin red, tiempo agotado, errores HTTP, JSON inválido)
/// en [ErrorDatos] con un mensaje para el usuario.
///
/// Lo comparten los repositorios de la API: el de sesión guarda aquí el token
/// y el de plantas lo usa en cada llamada.
class ClienteApi {
  ClienteApi({
    required String urlBase,
    http.Client? cliente,
    this.tiempoLimite = const Duration(seconds: 15),
  }) : _urlBase = urlBase.endsWith('/')
           ? urlBase.substring(0, urlBase.length - 1)
           : urlBase,
       _cliente = cliente ?? http.Client();

  final String _urlBase;
  final http.Client _cliente;
  final Duration tiempoLimite;

  /// Token JWT de la sesión. Solo vive en memoria: al cerrar la app se pierde.
  String? token;

  static const sinConexion =
      'No hay conexión con el servidor. Revisa tu internet e inténtalo de '
      'nuevo.';
  static const tiempoAgotado =
      'El servidor tardó demasiado en responder. Inténtalo de nuevo.';
  static const sesionVencida =
      'Tu sesión expiró. Cierra sesión y vuelve a entrar.';
  static const errorServidor =
      'El servidor tuvo un problema. Inténtalo más tarde.';
  static const respuestaInvalida = 'El servidor respondió algo inesperado.';

  Future<Object?> get(String ruta) => _enviar('GET', ruta);

  Future<Object?> post(String ruta, [Map<String, Object?>? cuerpo]) =>
      _enviar('POST', ruta, cuerpo);

  Future<Object?> _enviar(
    String metodo,
    String ruta, [
    Map<String, Object?>? cuerpo,
  ]) async {
    final solicitud = http.Request(metodo, Uri.parse('$_urlBase$ruta'))
      ..headers['Accept'] = 'application/json';
    final t = token;
    if (t != null) solicitud.headers['Authorization'] = 'Bearer $t';
    if (cuerpo != null) {
      solicitud.headers['Content-Type'] = 'application/json; charset=utf-8';
      solicitud.body = jsonEncode(cuerpo);
    }

    final http.Response respuesta;
    try {
      final enviada = await _cliente.send(solicitud).timeout(tiempoLimite);
      respuesta = await http.Response.fromStream(enviada).timeout(tiempoLimite);
    } on TimeoutException {
      throw const ErrorDatos(tiempoAgotado, temporal: true);
    } on http.ClientException {
      // Sin red, servidor apagado, DNS que no resuelve, CORS en la web...
      throw const ErrorDatos(sinConexion, temporal: true);
    } on Exception {
      // Otros problemas de red que no llegan como ClientException (por
      // ejemplo, un certificado TLS inválido en Windows o Android).
      throw const ErrorDatos(sinConexion, temporal: true);
    }

    final codigo = respuesta.statusCode;
    if (codigo >= 200 && codigo < 300) {
      if (respuesta.body.isEmpty) return null;
      return _decodificar(respuesta);
    }
    throw ErrorDatos(
      _mensajeDeError(respuesta, conToken: t != null),
      // 5xx: el servidor o un nodo no está disponible por ahora.
      temporal: codigo >= 500,
    );
  }

  Object? _decodificar(http.Response respuesta) {
    try {
      // utf8 a mano: así los acentos salen bien aunque falte el charset.
      return jsonDecode(utf8.decode(respuesta.bodyBytes));
    } on FormatException {
      throw const ErrorDatos(respuestaInvalida);
    }
  }

  /// Mensaje para un error HTTP. La API responde `{"detalle": "..."}`
  /// (`ErrorSalida` y `ErrorDeDatos`); si viene, se usa ese texto.
  String _mensajeDeError(http.Response respuesta, {required bool conToken}) {
    final codigo = respuesta.statusCode;
    if (codigo == 401 && conToken) return sesionVencida;
    if (codigo >= 500) return errorServidor;
    try {
      final cuerpo = jsonDecode(utf8.decode(respuesta.bodyBytes));
      if (cuerpo is Map && cuerpo['detalle'] is String) {
        return cuerpo['detalle'] as String;
      }
    } on FormatException {
      // Sin JSON: se usa el mensaje genérico de abajo.
    }
    return 'No se pudo completar la operación (error $codigo).';
  }
}
