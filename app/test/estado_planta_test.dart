// Pruebas del estado general de una planta (colores de la lista).
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/ui/plantas/estado_planta.dart';
import 'package:plantas_app/ui/tema.dart';

void main() {
  final ahora = DateTime(2026, 12, 6, 12);
  const especie = Especie(
    id: 1,
    nombreComun: 'Pothos',
    frecuenciaRiegoDias: 7,
    humedadIdealMin: 40,
    humedadIdealMax: 70,
  );

  Planta planta({
    DateTime? ultimoRiego,
    bool sensor = false,
    double? humedad,
    DateTime? ultimaLectura,
  }) => Planta(
    id: '1',
    especieId: 1,
    apodo: 'Prueba',
    tipoEspacio: 'casa',
    fechaRegistro: ahora.subtract(const Duration(days: 30)),
    fechaUltimoRiego: ultimoRiego,
    tieneSensorHumedad: sensor,
    humedadActual: humedad,
    fechaUltimaLectura: ultimaLectura,
  );

  test('riego al día y sin sensor: óptimo', () {
    final p = planta(ultimoRiego: ahora.subtract(const Duration(days: 2)));
    expect(estadoDePlanta(p, especie, ahora).nivel, NivelEstado.optimo);
  });

  test('riego atrasado: crítico', () {
    final p = planta(ultimoRiego: ahora.subtract(const Duration(days: 9)));
    final estado = estadoDePlanta(p, especie, ahora);
    expect(estado.nivel, NivelEstado.critico);
    expect(estado.motivo, 'Riego atrasado');
  });

  test('riego que toca hoy: atención', () {
    final p = planta(ultimoRiego: ahora.subtract(const Duration(days: 7)));
    expect(estadoDePlanta(p, especie, ahora).nivel, NivelEstado.atencion);
  });

  test('humedad por debajo del rango con datos recientes: crítico', () {
    final p = planta(
      ultimoRiego: ahora.subtract(const Duration(days: 1)),
      sensor: true,
      humedad: 20,
      ultimaLectura: ahora.subtract(const Duration(minutes: 10)),
    );
    final estado = estadoDePlanta(p, especie, ahora);
    expect(estado.nivel, NivelEstado.critico);
    expect(estado.motivo, 'Humedad baja');
  });

  test('sensor sin lecturas recientes: atención', () {
    final p = planta(
      ultimoRiego: ahora.subtract(const Duration(days: 1)),
      sensor: true,
      humedad: 55,
      ultimaLectura: ahora.subtract(const Duration(days: 2)),
    );
    expect(estadoDePlanta(p, especie, ahora).nivel, NivelEstado.atencion);
  });

  test('cada nivel tiene sus colores, distintos entre sí', () {
    const colores = ColoresEstado.claro;
    final optimo = colores.paraNivel(NivelEstado.optimo).color;
    final atencion = colores.paraNivel(NivelEstado.atencion).color;
    final critico = colores.paraNivel(NivelEstado.critico).color;
    expect({optimo, atencion, critico}, hasLength(3));
  });
}
