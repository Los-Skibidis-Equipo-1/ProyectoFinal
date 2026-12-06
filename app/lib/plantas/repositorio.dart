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
}

/// Repositorio en memoria con plantas y especies de ejemplo.
///
/// Los datos se pierden al cerrar la app. Las tres plantas de ejemplo cubren
/// los tres estados del sensor (con datos, sin lecturas recientes y sin
/// sensor).
class RepositorioPlantasMemoria extends RepositorioPlantas {
  RepositorioPlantasMemoria({bool conEjemplos = true}) {
    if (conEjemplos) _plantas.addAll(_ejemplos(DateTime.now()));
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

  final _plantas = <Planta>[];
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
