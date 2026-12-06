import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/ui/comunes/formato.dart';

void main() {
  final ahora = DateTime(2026, 12, 4, 12);

  group('estadoSensor (acuerdo de sensores opcionales)', () {
    test('sin sensor', () {
      const planta = Planta(
        id: 'p',
        especieId: 1,
        apodo: 'A',
        tipoEspacio: 'casa',
      );
      expect(planta.estadoSensor(ahora), EstadoSensor.sinSensor);
    });

    test('con sensor y lectura reciente', () {
      final planta = Planta(
        id: 'p',
        especieId: 1,
        apodo: 'A',
        tipoEspacio: 'casa',
        tieneSensorHumedad: true,
        humedadActual: 50,
        fechaUltimaLectura: ahora.subtract(const Duration(minutes: 30)),
      );
      expect(planta.estadoSensor(ahora), EstadoSensor.conDatos);
    });

    test('con sensor y lectura vieja: no responde', () {
      final planta = Planta(
        id: 'p',
        especieId: 1,
        apodo: 'A',
        tipoEspacio: 'casa',
        tieneSensorHumedad: true,
        humedadActual: 50,
        fechaUltimaLectura: ahora.subtract(const Duration(hours: 3)),
      );
      expect(planta.estadoSensor(ahora), EstadoSensor.sinLecturasRecientes);
    });

    test('con sensor que nunca ha mandado lecturas: no responde', () {
      const planta = Planta(
        id: 'p',
        especieId: 1,
        apodo: 'A',
        tipoEspacio: 'casa',
        tieneSensorHumedad: true,
      );
      expect(planta.estadoSensor(ahora), EstadoSensor.sinLecturasRecientes);
    });
  });

  test('hidratación según el rango de la especie', () {
    const especie = Especie(
      id: 1,
      nombreComun: 'Pothos',
      humedadIdealMin: 40,
      humedadIdealMax: 60,
      frecuenciaRiegoDias: 7,
    );
    expect(especie.hidratacion(30), Hidratacion.seca);
    expect(especie.hidratacion(40), Hidratacion.ideal);
    expect(especie.hidratacion(60), Hidratacion.ideal);
    expect(especie.hidratacion(75), Hidratacion.encharcada);
  });

  group('formato', () {
    test('fecha', () {
      expect(formatoFecha(DateTime(2025, 3, 4)), '04/03/2025');
    });

    test('hace cuánto', () {
      expect(haceCuanto(ahora, ahora), 'hace un momento');
      expect(
        haceCuanto(ahora.subtract(const Duration(minutes: 10)), ahora),
        'hace 10 min',
      );
      expect(
        haceCuanto(ahora.subtract(const Duration(hours: 3)), ahora),
        'hace 3 h',
      );
      expect(
        haceCuanto(ahora.subtract(const Duration(days: 1)), ahora),
        'hace 1 día',
      );
      expect(
        haceCuanto(ahora.subtract(const Duration(days: 3)), ahora),
        'hace 3 días',
      );
    });
  });

  group('Alertas (reglas de dominio)', () {
    test('qué tipos requieren sensor', () {
      expect(TiposAlerta.requiereSensor(TiposAlerta.humedadBaja), isTrue);
      expect(TiposAlerta.requiereSensor(TiposAlerta.humedadAlta), isTrue);
      expect(TiposAlerta.requiereSensor(TiposAlerta.temperatura), isTrue);
      expect(TiposAlerta.requiereSensor(TiposAlerta.riegoPendiente), isFalse);
    });

    test('filtros', () {
      final pendiente = Alerta(
        id: 'a',
        plantaId: 'p',
        tipo: TiposAlerta.riegoPendiente,
        fecha: ahora,
      );
      final atendida = pendiente.atender();

      expect(FiltroAlertas.pendientes.incluye(pendiente), isTrue);
      expect(FiltroAlertas.pendientes.incluye(atendida), isFalse);
      expect(FiltroAlertas.atendidas.incluye(atendida), isTrue);
      expect(FiltroAlertas.todas.incluye(pendiente), isTrue);
      expect(FiltroAlertas.todas.incluye(atendida), isTrue);
    });

    test('atender devuelve una copia y no cambia la original', () {
      final original = Alerta(
        id: 'a',
        plantaId: 'p',
        tipo: TiposAlerta.humedadBaja,
        fecha: ahora,
      );
      final copia = original.atender();
      expect(original.atendida, isFalse);
      expect(copia.atendida, isTrue);
      expect(copia.id, original.id);
    });
  });
}
