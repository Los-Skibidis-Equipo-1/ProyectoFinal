/// Reglas de validación de los datos que captura el usuario (capa de dominio).
///
/// Son funciones puras: reciben el texto del campo y devuelven `null` si está
/// bien o el mensaje de error si no. Flutter muestra ese mensaje debajo del
/// campo. Al no depender de pantallas, se prueban con pruebas unitarias.
///
/// Los límites copian los de la API (`docs/openapi.json`, esquemas
/// `RegistroEntrada`, `SesionEntrada` y `PlantaEntrada`). Si la API cambia un límite, se cambia
/// aquí y en ningún otro lado.
library;

abstract final class Limites {
  static const nombre = 80;
  static const apellidos = 120;
  static const correo = 254;
  static const passwordMinimo = 8;
  static const passwordMaximo = 128;
  static const apodo = 80;
  static const ubicacion = 200;
}

/// Algo@algo.algo, sin espacios. No intenta cubrir todo el estándar de
/// correos: la confirmación real de que el correo existe no es de la app.
final _formatoCorreo = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$');

/// Caracteres de control (NUL, saltos de línea, tabuladores...). La API los
/// rechaza, así que la app avisa antes de enviarlos.
final _caracterDeControl = RegExp(r'[\x00-\x1F\x7F]');

/// Largo en caracteres reales. `String.length` cuenta unidades UTF-16 y un
/// emoji contaría 2; Python (la API) cuenta 1. `runes` cuenta igual que Python.
int largo(String texto) => texto.runes.length;

String? _textoObligatorio(
  String? valor, {
  required String siVacio,
  required int maximo,
}) {
  final texto = valor?.trim() ?? '';
  if (texto.isEmpty) return siVacio;
  if (largo(texto) > maximo) return 'Máximo $maximo caracteres.';
  if (_caracterDeControl.hasMatch(texto)) {
    return 'Tiene caracteres no permitidos.';
  }
  return null;
}

String? validarNombre(String? valor) => _textoObligatorio(
  valor,
  siVacio: 'Escribe tu nombre.',
  maximo: Limites.nombre,
);

String? validarApellidos(String? valor) => _textoObligatorio(
  valor,
  siVacio: 'Escribe tus apellidos.',
  maximo: Limites.apellidos,
);

String? validarCorreo(String? valor) {
  final texto = valor?.trim() ?? '';
  if (texto.isEmpty) return 'Escribe tu correo.';
  if (largo(texto) > Limites.correo) {
    return 'Máximo ${Limites.correo} caracteres.';
  }
  if (!_formatoCorreo.hasMatch(texto)) {
    return 'Escribe un correo válido, como nombre@ejemplo.com.';
  }
  return null;
}

/// Contraseña al crear la cuenta: aquí sí se exige el mínimo.
///
/// No se le quitan los espacios: son parte de la contraseña.
String? validarPasswordNueva(String? valor) {
  final texto = valor ?? '';
  if (texto.isEmpty) return 'Escribe una contraseña.';
  if (largo(texto) < Limites.passwordMinimo) {
    return 'Debe tener al menos ${Limites.passwordMinimo} caracteres.';
  }
  if (largo(texto) > Limites.passwordMaximo) {
    return 'Máximo ${Limites.passwordMaximo} caracteres.';
  }
  if (_caracterDeControl.hasMatch(texto)) {
    return 'Tiene caracteres no permitidos.';
  }
  return null;
}

/// Contraseña al iniciar sesión: solo que no esté vacía ni sea enorme.
///
/// No se revisa el mínimo a propósito: decir "debe tener 8 caracteres" en el
/// inicio de sesión le da pistas a quien intenta adivinar contraseñas. Si es
/// incorrecta, eso lo dice la API.
String? validarPasswordSesion(String? valor) {
  final texto = valor ?? '';
  if (texto.isEmpty) return 'Escribe tu contraseña.';
  if (largo(texto) > Limites.passwordMaximo) {
    return 'Máximo ${Limites.passwordMaximo} caracteres.';
  }
  return null;
}

String? validarConfirmacion(String? valor, String original) {
  if (valor == null || valor.isEmpty) return 'Repite la contraseña.';
  if (valor != original) return 'Las contraseñas no coinciden.';
  return null;
}

String? validarEstado(int? estadoId) =>
    estadoId == null ? 'Elige tu estado.' : null;

// ---------------------------------------------------------------------------
// Alta de planta (C5): mismos límites que `PlantaEntrada` de la API.
// ---------------------------------------------------------------------------

String? validarApodo(String? valor) => _textoObligatorio(
  valor,
  siVacio: 'Escribe un apodo para tu planta.',
  maximo: Limites.apodo,
);

String? validarEspecie(int? especieId) =>
    especieId == null ? 'Elige la especie.' : null;

String? validarTipoEspacio(String? valor) =>
    (valor == null || valor.isEmpty) ? 'Elige dónde está la planta.' : null;

/// La ubicación es opcional: vacía está bien.
String? validarUbicacion(String? valor) {
  final texto = valor?.trim() ?? '';
  if (texto.isEmpty) return null;
  if (largo(texto) > Limites.ubicacion) {
    return 'Máximo ${Limites.ubicacion} caracteres.';
  }
  if (_caracterDeControl.hasMatch(texto)) {
    return 'Tiene caracteres no permitidos.';
  }
  return null;
}

/// La fecha de adquisición es opcional, pero no puede ser futura.
String? validarFechaAdquisicion(DateTime? fecha, DateTime hoy) {
  if (fecha == null) return null;
  final finDeHoy = DateTime(hoy.year, hoy.month, hoy.day + 1);
  if (!fecha.isBefore(finDeHoy)) return 'La fecha no puede ser futura.';
  return null;
}
