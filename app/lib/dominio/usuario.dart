/// Usuarios (capa de dominio, Dart puro).
library;

/// Quien tiene la sesión abierta. Por ahora solo se conoce el correo; con la
/// API llegan el nombre y la región (`UsuarioSalida`).
class Usuario {
  const Usuario({required this.correo, this.nombre});

  final String correo;
  final String? nombre;
}

/// Lo que captura el formulario de registro (igual que `RegistroEntrada`).
class NuevoUsuario {
  const NuevoUsuario({
    required this.nombre,
    required this.apellidos,
    required this.correo,
    required this.password,
    required this.estadoId,
  });

  final String nombre;
  final String apellidos;
  final String correo;
  final String password;
  final int estadoId;
}

/// El correo se compara en minúsculas y sin espacios, igual que la API
/// (`correo_hmac` se calcula sobre el correo normalizado).
String normalizarCorreo(String correo) => correo.trim().toLowerCase();
