import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';

/// Implementación en memoria de [RepositorioPlantas], con datos de ejemplo.
///
/// Los datos se pierden al cerrar la app. Las plantas de ejemplo cubren los
/// tres estados del sensor, y las alertas respetan el acuerdo de sensores
/// opcionales (humedad solo en plantas con sensor; riego en cualquiera).
class RepositorioPlantasMemoria implements RepositorioPlantas {
  RepositorioPlantasMemoria({
    bool conEjemplos = true,
    this.demora = Duration.zero,
  }) {
    if (conEjemplos) {
      final ahora = DateTime.now();
      _plantas.addAll(_plantasEjemplo(ahora));
      _alertas.addAll(_alertasEjemplo(ahora));
    }
  }

  /// Retraso artificial para ver los indicadores de carga (como si fuera la
  /// red). En las pruebas es cero.
  final Duration demora;

  final _plantas = <Planta>[];
  final _alertas = <Alerta>[];
  int _siguiente = 1;
  int _siguienteRiego = 1;

  Future<void> _esperar() async {
    if (demora > Duration.zero) await Future<void>.delayed(demora);
  }

  @override
  Future<List<Planta>> listarPlantas() async {
    await _esperar();
    return List.unmodifiable(_plantas);
  }

  @override
  Future<List<Especie>> listarEspecies() async {
    await _esperar();
    return _especies;
  }

  @override
  Future<Planta> agregarPlanta(NuevaPlanta datos) async {
    await _esperar();
    final planta = Planta(
      id: 'local-${_siguiente++}',
      especieId: datos.especieId,
      apodo: datos.apodo,
      tipoEspacio: datos.tipoEspacio,
      ubicacion: datos.ubicacion,
      fechaAdquisicion: datos.fechaAdquisicion,
      fechaRegistro: DateTime.now(),
    );
    _plantas.add(planta);
    return planta;
  }

  @override
  Future<List<Alerta>> listarAlertas() async {
    await _esperar();
    return List.unmodifiable(
      [..._alertas]..sort((a, b) => b.fecha.compareTo(a.fecha)),
    );
  }

  @override
  Future<void> atenderAlerta(String alertaId) async {
    await _esperar();
    final i = _alertas.indexWhere((a) => a.id == alertaId);
    if (i == -1) throw const ErrorDatos('No existe esa alerta.');
    _alertas[i] = _alertas[i].atender();
  }

  @override
  Future<Riego> registrarRiego(String plantaId, NuevoRiego datos) async {
    await _esperar();
    // Mismas validaciones que sp_registrar_riego y el CHECK de `cuidado`.
    final i = _plantas.indexWhere((p) => p.id == plantaId);
    if (i == -1) throw const ErrorDatos('No existe esa planta.');
    if (datos.fecha.isAfter(DateTime.now())) {
      throw const ErrorDatos('La fecha del riego no puede ser futura.');
    }
    final ml = datos.cantidadMl;
    if (ml != null &&
        (ml < LimitesRiego.cantidadMinimaMl ||
            ml > LimitesRiego.cantidadMaximaMl)) {
      throw const ErrorDatos('La cantidad de agua no es válida.');
    }

    _plantas[i] = _plantas[i].conRiego(datos.fecha);

    // Atiende SOLO los recordatorios de riego de ESTA planta. Las alertas de
    // humedad no cambian: esas dependen del sensor, no del riego.
    for (var j = 0; j < _alertas.length; j++) {
      final alerta = _alertas[j];
      if (alerta.plantaId == plantaId &&
          alerta.tipo == TiposAlerta.riegoPendiente &&
          !alerta.atendida) {
        _alertas[j] = alerta.atender();
      }
    }

    return Riego(
      id: 'riego-${_siguienteRiego++}',
      plantaId: plantaId,
      fecha: datos.fecha,
      cantidadMl: ml,
    );
  }

  /// Catálogo de ejemplo. Los id y rangos reales vienen del catálogo de
  /// especies de la base (A20) cuando la app lea `GET /especies`.
  static const _especies = [
    Especie(
      id: 1,
      nombreComun: 'Pothos',
      humedadIdealMin: 40,
      humedadIdealMax: 60,
      frecuenciaRiegoDias: 7,
    ),
    Especie(
      id: 2,
      nombreComun: 'Monstera',
      humedadIdealMin: 40,
      humedadIdealMax: 60,
      frecuenciaRiegoDias: 7,
    ),
    Especie(
      id: 3,
      nombreComun: 'Albahaca',
      humedadIdealMin: 50,
      humedadIdealMax: 70,
      frecuenciaRiegoDias: 2,
    ),
    Especie(
      id: 4,
      nombreComun: 'Sábila',
      humedadIdealMin: 10,
      humedadIdealMax: 30,
      frecuenciaRiegoDias: 14,
    ),
    Especie(
      id: 5,
      nombreComun: 'Helecho',
      humedadIdealMin: 60,
      humedadIdealMax: 80,
      frecuenciaRiegoDias: 3,
    ),
  ];

  static List<Planta> _plantasEjemplo(DateTime ahora) => [
    Planta(
      id: 'ejemplo-1',
      especieId: 1,
      apodo: 'Pothos de la sala',
      tipoEspacio: 'casa',
      ubicacion: 'Repisa junto a la ventana',
      fechaAdquisicion: DateTime(2025, 3, 14),
      tieneSensorHumedad: true,
      humedadActual: 48,
      fechaUltimaLectura: ahora.subtract(const Duration(minutes: 10)),
      fechaRegistro: ahora.subtract(const Duration(days: 60)),
      // Frecuencia 7 días: se regó hace 8, va 1 día atrasado (alerta-3).
      fechaUltimoRiego: ahora.subtract(const Duration(days: 8)),
    ),
    Planta(
      id: 'ejemplo-2',
      especieId: 2,
      apodo: 'Monstera del estudio',
      tipoEspacio: 'departamento',
      tieneSensorHumedad: true,
      humedadActual: 32,
      fechaUltimaLectura: ahora.subtract(const Duration(days: 3)),
      fechaRegistro: ahora.subtract(const Duration(days: 30)),
      // Frecuencia 7 días: se regó hace 3, le faltan 4.
      fechaUltimoRiego: ahora.subtract(const Duration(days: 3)),
    ),
    // Nunca regada: le toca desde que se registró (como fn_proximo_riego),
    // hace 1 día, así que va 1 día atrasada (alerta-1). Funciona aunque no
    // tenga sensor.
    Planta(
      id: 'ejemplo-3',
      especieId: 3,
      apodo: 'Albahaca del patio',
      tipoEspacio: 'patio',
      fechaRegistro: ahora.subtract(const Duration(days: 1)),
    ),
  ];

  static List<Alerta> _alertasEjemplo(DateTime ahora) => [
    Alerta(
      id: 'alerta-1',
      plantaId: 'ejemplo-3',
      tipo: TiposAlerta.riegoPendiente,
      fecha: ahora.subtract(const Duration(hours: 1)),
    ),
    Alerta(
      id: 'alerta-2',
      plantaId: 'ejemplo-2',
      tipo: TiposAlerta.humedadBaja,
      mensaje: 'La humedad bajó a 32 % (ideal 40–60 %).',
      fecha: ahora.subtract(const Duration(days: 3)),
    ),
    Alerta(
      id: 'alerta-3',
      plantaId: 'ejemplo-1',
      tipo: TiposAlerta.riegoPendiente,
      fecha: ahora.subtract(const Duration(hours: 5)),
    ),
    Alerta(
      id: 'alerta-4',
      plantaId: 'ejemplo-1',
      tipo: TiposAlerta.humedadAlta,
      mensaje: 'La humedad subió a 72 % (ideal 40–60 %).',
      fecha: ahora.subtract(const Duration(days: 6)),
      atendida: true,
    ),
  ];
}
