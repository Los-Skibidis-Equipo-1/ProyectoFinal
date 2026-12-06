/// Riego de las plantas (capa de dominio, Dart puro).
///
/// Las reglas copian las de la base:
/// - `CHECK` de la tabla `cuidado`: en un riego, `cantidad_ml` es opcional y,
///   si viene, va de 1 a 20 000.
/// - `sp_registrar_riego`: la fecha no puede estar vacía ni en el futuro, y al
///   registrar el riego se atienden las alertas `riego_pendiente` de la planta.
/// - `fn_proximo_riego`: próximo riego = último riego + frecuencia de la
///   especie; si nunca se ha regado, toca desde la fecha de registro
///   (`COALESCE(max(riego) + frecuencia, fecha_registro)`).
///
/// El riego funciona en todas las plantas, tengan o no sensor.
library;

abstract final class LimitesRiego {
  static const cantidadMinimaMl = 1;
  static const cantidadMaximaMl = 20000;
}

/// Un riego ya registrado.
class Riego {
  const Riego({
    required this.id,
    required this.plantaId,
    required this.fecha,
    this.cantidadMl,
  });

  final String id;
  final String plantaId;
  final DateTime fecha;
  final int? cantidadMl;
}

/// Lo que captura el formulario de riego.
class NuevoRiego {
  const NuevoRiego({required this.fecha, this.cantidadMl});

  final DateTime fecha;
  final int? cantidadMl;
}

/// Fecha del próximo riego, igual que `fn_proximo_riego` de la base:
///
/// ```sql
/// COALESCE(max(riego.fecha_hora) + frecuencia_riego_dias, fecha_registro)
/// ```
///
/// - Ya se regó: último riego + frecuencia.
/// - Nunca se ha regado: la fecha de registro (le toca desde que se dio de
///   alta; NO se suma la frecuencia).
/// - Sin riego ni fecha de registro: toca ya ([ahora]).
DateTime proximoRiego({
  required DateTime? ultimoRiego,
  required DateTime? fechaRegistro,
  required int frecuenciaDias,
  required DateTime ahora,
}) {
  if (ultimoRiego != null) {
    return ultimoRiego.add(Duration(days: frecuenciaDias));
  }
  return fechaRegistro ?? ahora;
}

/// Días de calendario que faltan para [proximo]: positivo = faltan, 0 = toca
/// hoy, negativo = atrasado. Cuenta días completos, no horas: regar "mañana a
/// las 8" cuenta como 1 día aunque falten 14 horas.
int diasParaRiego(DateTime proximo, DateTime ahora) {
  final dia = DateTime.utc(proximo.year, proximo.month, proximo.day);
  final hoy = DateTime.utc(ahora.year, ahora.month, ahora.day);
  return dia.difference(hoy).inDays;
}

/// Cantidad de agua en ml: opcional; si se escribe, entero de 1 a 20 000.
String? validarCantidadMl(String? valor) {
  final texto = valor?.trim() ?? '';
  if (texto.isEmpty) return null;
  final numero = int.tryParse(texto);
  if (numero == null) return 'Escribe solo números enteros (ml).';
  if (numero < LimitesRiego.cantidadMinimaMl ||
      numero > LimitesRiego.cantidadMaximaMl) {
    return 'Debe estar entre ${LimitesRiego.cantidadMinimaMl} y '
        '${LimitesRiego.cantidadMaximaMl} ml.';
  }
  return null;
}

/// Fecha del riego: obligatoria y no futura (como `sp_registrar_riego`).
String? validarFechaRiego(DateTime? fecha, DateTime ahora) {
  if (fecha == null) return 'Elige la fecha del riego.';
  if (fecha.isAfter(ahora)) return 'La fecha del riego no puede ser futura.';
  return null;
}
