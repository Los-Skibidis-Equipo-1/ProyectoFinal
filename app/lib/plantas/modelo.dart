/// Modelo de datos de las plantas en la app.
///
/// Los campos copian los de la API (`docs/openapi.json`): `Planta` es
/// `PlantaSalida`, `NuevaPlanta` es `PlantaEntrada`. Así, cuando la app se
/// conecte a la API, solo hay que convertir JSON a estas clases.
library;

/// Los tres estados del sensor de humedad (acuerdo del 2026-11-27).
enum EstadoSensor {
  /// La planta no tiene sensor de humedad: se usa completa, pero las
  /// funciones de humedad se deshabilitan (sin ocultarlas).
  sinSensor,

  /// Tiene sensor, pero no ha mandado lecturas recientes: el sensor no
  /// responde.
  sinLecturasRecientes,

  /// Tiene sensor y datos recientes: todo normal.
  conDatos,
}

/// Cómo está la humedad respecto al rango ideal de la especie.
enum Hidratacion { seca, ideal, encharcada }

class Especie {
  const Especie({
    required this.id,
    required this.nombreComun,
    required this.humedadIdealMin,
    required this.humedadIdealMax,
  });

  final int id;
  final String nombreComun;
  final double humedadIdealMin;
  final double humedadIdealMax;

  Hidratacion hidratacion(double humedad) {
    if (humedad < humedadIdealMin) return Hidratacion.seca;
    if (humedad > humedadIdealMax) return Hidratacion.encharcada;
    return Hidratacion.ideal;
  }
}

class Planta {
  const Planta({
    required this.id,
    required this.especieId,
    required this.apodo,
    required this.tipoEspacio,
    this.ubicacion,
    this.fechaAdquisicion,
    this.tieneSensorHumedad = false,
    this.humedadActual,
    this.fechaUltimaLectura,
  });

  /// Si la última lectura tiene más de esto, el sensor "no responde".
  static const lecturaReciente = Duration(hours: 2);

  final String id;
  final int especieId;
  final String apodo;
  final String tipoEspacio;
  final String? ubicacion;
  final DateTime? fechaAdquisicion;
  final bool tieneSensorHumedad;
  final double? humedadActual;
  final DateTime? fechaUltimaLectura;

  /// Recibe `ahora` como parámetro para que las pruebas no dependan del reloj.
  EstadoSensor estadoSensor(DateTime ahora) {
    if (!tieneSensorHumedad) return EstadoSensor.sinSensor;
    final ultima = fechaUltimaLectura;
    if (humedadActual == null ||
        ultima == null ||
        ahora.difference(ultima) > lecturaReciente) {
      return EstadoSensor.sinLecturasRecientes;
    }
    return EstadoSensor.conDatos;
  }
}

/// Lo que captura el formulario de alta (igual que `PlantaEntrada`).
///
/// No trae nada del sensor: los sensores se registran aparte, así que una
/// planta nueva empieza sin sensor y se puede usar completa.
class NuevaPlanta {
  const NuevaPlanta({
    required this.especieId,
    required this.apodo,
    required this.tipoEspacio,
    this.ubicacion,
    this.fechaAdquisicion,
  });

  final int especieId;
  final String apodo;
  final String tipoEspacio;
  final String? ubicacion;
  final DateTime? fechaAdquisicion;
}

/// Una alerta o recordatorio de una planta.
///
/// [tipo] es el texto que guarda la base (`humedad_baja`, `riego_pendiente`...).
/// Se deja como texto, no como enum, para que un tipo nuevo de la API no rompa
/// la app: se muestra con un ícono genérico.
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
  final bool atendida;

  /// Copia de la alerta marcada como atendida (las alertas no se modifican:
  /// se reemplazan por una copia).
  Alerta atender() => Alerta(
    id: id,
    plantaId: plantaId,
    tipo: tipo,
    fecha: fecha,
    mensaje: mensaje,
    atendida: true,
  );
}
