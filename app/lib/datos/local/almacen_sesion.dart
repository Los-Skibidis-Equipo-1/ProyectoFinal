import 'dart:convert';

import 'package:plantas_app/dominio/usuario.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Sesión guardada para no pedir la contraseña cada vez que se abre la app.
class SesionGuardada {
  const SesionGuardada({required this.token, required this.usuario});

  final String token;
  final Usuario usuario;
}

/// Interfaz del almacenamiento de la sesión (token y usuario).
///
/// Nunca guarda la contraseña: solo el token que dio la API, que caduca solo
/// (7 días, D-03) y se borra al cerrar sesión.
abstract interface class AlmacenSesion {
  Future<SesionGuardada?> leer();
  Future<void> guardar(SesionGuardada sesion);
  Future<void> borrar();
}

/// [AlmacenSesion] con `shared_preferences` (D-11).
///
/// Queda en el almacenamiento privado de la app (Android la aísla de otras
/// apps), pero sin cifrar; en web, en `localStorage`. Riesgos y alternativa
/// (`flutter_secure_storage`) documentados en `docs/registro-decisiones.md`.
/// Cambiarlo es escribir otra clase que cumpla esta interfaz.
class AlmacenSesionPreferencias implements AlmacenSesion {
  static const claveToken = 'sesion_token';
  static const claveUsuario = 'sesion_usuario';

  @override
  Future<SesionGuardada?> leer() async {
    final prefs = await SharedPreferences.getInstance();
    final token = prefs.getString(claveToken);
    final usuario = prefs.getString(claveUsuario);
    if (token == null || token.isEmpty || usuario == null) return null;
    try {
      final j = jsonDecode(usuario) as Map<String, Object?>;
      return SesionGuardada(
        token: token,
        usuario: Usuario(
          correo: j['correo']! as String,
          nombre: j['nombre'] as String?,
        ),
      );
    } on Object {
      return null; // dañada: como si no hubiera sesión
    }
  }

  @override
  Future<void> guardar(SesionGuardada sesion) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(claveToken, sesion.token);
    await prefs.setString(
      claveUsuario,
      jsonEncode({
        'correo': sesion.usuario.correo,
        'nombre': sesion.usuario.nombre,
      }),
    );
  }

  @override
  Future<void> borrar() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(claveToken);
    await prefs.remove(claveUsuario);
  }
}
