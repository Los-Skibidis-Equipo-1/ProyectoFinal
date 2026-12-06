/// Entidades y reglas de negocio de las plantas (capa de dominio).
///
/// No importa nada de Flutter ni de la capa de datos: es Dart puro. Por eso se
/// prueba con pruebas unitarias simples y se reutiliza en cualquier pantalla.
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
