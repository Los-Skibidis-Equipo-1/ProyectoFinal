/// Resultado de una acción que puede fallar (guardar, iniciar sesión...).
///
/// Los controladores no le lanzan excepciones a las pantallas: les devuelven
/// un [Exito] o un [Fallo]. Como la clase es `sealed`, un `switch` sobre un
/// [Resultado] obliga a atender los dos casos; si se olvida uno, el analizador
/// marca error.
sealed class Resultado<T> {
  const Resultado();
}

final class Exito<T> extends Resultado<T> {
  const Exito(this.valor);
  final T valor;
}

final class Fallo<T> extends Resultado<T> {
  const Fallo(this.mensaje);

  /// Mensaje listo para mostrarle al usuario.
  final String mensaje;
}
