/// Alertas y recordatorios (capa de dominio, Dart puro).
library;

/// Tipos de alerta: exactamente los valores del `CHECK ck_alerta_tipo` de la
/// tabla `alerta` (`db/01_esquema.sql`).
abstract final class TiposAlerta {
  static const humedadBaja = 'humedad_baja';
  static const humedadAlta = 'humedad_alta';
  static const temperatura = 'temperatura';
  static const riegoPendiente = 'riego_pendiente';

  /// Regla del acuerdo de sensores opcionales (2026-11-27): estos tipos solo
  /// existen en plantas con sensor. Las de humedad necesitan el sensor de
  /// humedad; la de temperatura, el de ambiente. El riego pendiente funciona
  /// en todas las plantas.
  static bool requiereSensor(String tipo) =>
      tipo == humedadBaja || tipo == humedadAlta || tipo == temperatura;
}

/// Una alerta o recordatorio de una planta.
///
/// [tipo] es el texto que guarda la base. Se deja como texto, no como enum,
/// para que un tipo nuevo de la API no rompa la app.
class Alerta {
  const Alerta({
    required this.id,
    required this.plantaId,
    required this.tipo,
    required this.fecha,
    this.mensaje,
    this.atendida = false,
  });

  final String id;
  final String plantaId;
  final String tipo;
  final DateTime fecha;
  final String? mensaje;

  /// En la base es la columna `estado` (`'pendiente'` o `'atendida'`).
  final bool atendida;

  /// Copia de la alerta marcada como atendida. Las alertas no se modifican:
  /// se reemplazan por una copia, así nadie las cambia por accidente.
  Alerta atender() => Alerta(
    id: id,
    plantaId: plantaId,
    tipo: tipo,
    fecha: fecha,
    mensaje: mensaje,
    atendida: true,
  );
}

/// Filtros de la lista de alertas.
enum FiltroAlertas {
  pendientes,
  atendidas,
  todas;

  bool incluye(Alerta alerta) => switch (this) {
    FiltroAlertas.pendientes => !alerta.atendida,
    FiltroAlertas.atendidas => alerta.atendida,
    FiltroAlertas.todas => true,
  };
}
