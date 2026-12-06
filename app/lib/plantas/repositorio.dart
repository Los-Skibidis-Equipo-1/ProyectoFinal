import 'package:flutter/material.dart';

import 'modelo.dart';

/// Acceso a los datos de las plantas.
///
/// Las pantallas solo conocen esta clase abstracta, no de dónde salen los
/// datos. Hoy la implementación es en memoria ([RepositorioPlantasMemoria]);
/// cuando la app consuma la API se agrega otra implementación y las pantallas
/// no cambian. Es la separación entre interfaz y acceso a datos.
///
/// Extiende [ChangeNotifier]: al agregar una planta avisa a las pantallas para
/// que se redibujen.
abstract class RepositorioPlantas extends ChangeNotifier {
  List<Planta> get plantas;
  List<Especie> get especies;

  Planta? buscar(String id);
  Especie? especie(int id);
  Planta agregar(NuevaPlanta datos);

  /// Alertas de todas las plantas, de la más reciente a la más vieja.
  List<Alerta> get alertas;

  /// Cuántas alertas faltan por atender (la insignia de la barra).
  int get alertasPendientes => alertas.where((a) => !a.atendida).length;

  void atenderAlerta(String id);
}

/// Repositorio en memoria con plantas y especies de ejemplo.
///
/// Los datos se pierden al cerrar la app. Las tres plantas de ejemplo cubren
/// los tres estados del sensor (con datos, sin lecturas recientes y sin
/// sensor).
class RepositorioPlantasMemoria extends RepositorioPlantas {
  RepositorioPlantasMemoria({bool conEjemplos = true}) {
    if (conEjemplos) {
      final ahora = DateTime.now();
      _plantas.addAll(_ejemplos(ahora));
      _alertas.addAll(_alertasEjemplo(ahora));
    }
  }

  /// Catálogo de ejemplo. Los id y rangos reales vienen del catálogo de
  /// especies de la base (A20) cuando la app lea `GET /especies`.
  static const _especies = [
    Especie(
      id: 1,
      nombreComun: 'Pothos',
      humedadIdealMin: 40,
      humedadIdealMax: 60,
    ),
    Especie(
      id: 2,
      nombreComun: 'Monstera',
      humedadIdealMin: 40,
      humedadIdealMax: 60,
    ),
    Especie(
      id: 3,
      nombreComun: 'Albahaca',
      humedadIdealMin: 50,
      humedadIdealMax: 70,
    ),
    Especie(
      id: 4,
      nombreComun: 'Sábila',
      humedadIdealMin: 10,
      humedadIdealMax: 30,
    ),
    Especie(
      id: 5,
      nombreComun: 'Helecho',
      humedadIdealMin: 60,
      humedadIdealMax: 80,
    ),
  ];

  static List<Planta> _ejemplos(DateTime ahora) => [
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
    ),
    Planta(
      id: 'ejemplo-2',
      especieId: 2,
      apodo: 'Monstera del estudio',
      tipoEspacio: 'departamento',
      tieneSensorHumedad: true,
      humedadActual: 32,
      fechaUltimaLectura: ahora.subtract(const Duration(days: 3)),
    ),
    const Planta(
      id: 'ejemplo-3',
      especieId: 3,
      apodo: 'Albahaca del patio',
      tipoEspacio: 'patio',
    ),
  ];

  /// Alertas de ejemplo que respetan el acuerdo de sensores opcionales:
  /// las de humedad solo en plantas con sensor (Pothos y Monstera); las de
  /// riego pendiente en cualquiera, incluida la Albahaca, que no tiene sensor.
  static List<Alerta> _alertasEjemplo(DateTime ahora) => [
    Alerta(
      id: 'alerta-1',
      plantaId: 'ejemplo-3',
      tipo: 'riego_pendiente',
      fecha: ahora.subtract(const Duration(hours: 1)),
    ),
    Alerta(
      id: 'alerta-2',
      plantaId: 'ejemplo-2',
      tipo: 'humedad_baja',
      mensaje: 'La humedad bajó a 32 % (ideal 40–60 %).',
      fecha: ahora.subtract(const Duration(days: 3)),
    ),
    Alerta(
      id: 'alerta-3',
      plantaId: 'ejemplo-1',
      tipo: 'riego_pendiente',
      fecha: ahora.subtract(const Duration(hours: 5)),
    ),
    Alerta(
      id: 'alerta-4',
      plantaId: 'ejemplo-1',
      tipo: 'humedad_alta',
      mensaje: 'La humedad subió a 72 % (ideal 40–60 %).',
      fecha: ahora.subtract(const Duration(days: 6)),
      atendida: true,
    ),
  ];

  final _plantas = <Planta>[];
  final _alertas = <Alerta>[];
  int _siguiente = 1;

  @override
  List<Planta> get plantas => List.unmodifiable(_plantas);

  @override
  List<Especie> get especies => _especies;

  @override
  Planta? buscar(String id) {
    for (final planta in _plantas) {
      if (planta.id == id) return planta;
    }
    return null;
  }

  @override
  Especie? especie(int id) {
    for (final especie in _especies) {
      if (especie.id == id) return especie;
    }
    return null;
  }

  @override
  Planta agregar(NuevaPlanta datos) {
    final planta = Planta(
      id: 'local-${_siguiente++}',
      especieId: datos.especieId,
      apodo: datos.apodo,
      tipoEspacio: datos.tipoEspacio,
      ubicacion: datos.ubicacion,
      fechaAdquisicion: datos.fechaAdquisicion,
    );
    _plantas.add(planta);
    notifyListeners();
    return planta;
  }

  @override
  List<Alerta> get alertas =>
      List.unmodifiable([..._alertas]..sort((a, b) => b.fecha.compareTo(a.fecha)));

  @override
  void atenderAlerta(String id) {
    final i = _alertas.indexWhere((a) => a.id == id);
    if (i == -1 || _alertas[i].atendida) return;
    _alertas[i] = _alertas[i].atender();
    notifyListeners();
  }
}

/// Pone el repositorio al alcance de las pantallas (igual que AlcanceSesion).
class AlcancePlantas extends InheritedNotifier<RepositorioPlantas> {
  const AlcancePlantas({
    super.key,
    required RepositorioPlantas repositorio,
    required super.child,
  }) : super(notifier: repositorio);

  /// Quien lo llama se redibuja cuando el repositorio avisa de un cambio.
  static RepositorioPlantas de(BuildContext context) {
    final alcance = context
        .dependOnInheritedWidgetOfExactType<AlcancePlantas>();
    assert(alcance != null, 'No hay un AlcancePlantas arriba en el árbol.');
    return alcance!.notifier!;
  }
}
