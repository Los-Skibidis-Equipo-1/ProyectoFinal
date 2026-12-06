/// Error que lanza la capa de datos cuando una operación no se pudo hacer
/// (sin red, la API rechazó los datos, no existe el registro...).
///
/// Trae un mensaje listo para el usuario. Los controladores lo atrapan y lo
/// convierten en un `Fallo`; las pantallas nunca ven la excepción.
class ErrorDatos implements Exception {
  const ErrorDatos(this.mensaje);

  final String mensaje;

  @override
  String toString() => 'ErrorDatos: $mensaje';
}
