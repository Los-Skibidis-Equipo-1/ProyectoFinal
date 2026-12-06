/// Error que lanza la capa de datos cuando una operación no se pudo hacer
/// (sin red, la API rechazó los datos, no existe el registro...).
///
/// Trae un mensaje listo para el usuario. Los controladores lo atrapan y lo
/// convierten en un `Fallo`; las pantallas nunca ven la excepción.
class ErrorDatos implements Exception {
  const ErrorDatos(this.mensaje, {this.temporal = false});

  final String mensaje;

  /// `true` si el problema es pasajero y no de los datos: sin red, tiempo
  /// agotado o servidor no disponible (5xx). En esos casos la app puede
  /// mostrar lo último que guardó en el dispositivo.
  final bool temporal;

  @override
  String toString() => 'ErrorDatos: $mensaje';
}
