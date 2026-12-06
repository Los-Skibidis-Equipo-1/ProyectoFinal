import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/plantas/formato.dart';
import 'package:plantas_app/plantas/modelo.dart';
import 'package:plantas_app/plantas/repositorio.dart';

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
    );
    expect(especie.hidratacion(30), Hidratacion.seca);
    expect(especie.hidratacion(40), Hidratacion.ideal);
    expect(especie.hidratacion(60), Hidratacion.ideal);
    expect(especie.hidratacion(75), Hidratacion.encharcada);
  });

  group('RepositorioPlantasMemoria', () {
    test('trae los ejemplos de los tres estados del sensor', () {
      final repo = RepositorioPlantasMemoria();
      final estados = repo.plantas
          .map((p) => p.estadoSensor(DateTime.now()))
          .toSet();
      expect(estados, EstadoSensor.values.toSet());
    });

    test('agregar guarda la planta sin sensor y avisa', () {
      final repo = RepositorioPlantasMemoria(conEjemplos: false);
      var avisos = 0;
      repo.addListener(() => avisos++);

      final planta = repo.agregar(
        const NuevaPlanta(especieId: 4, apodo: 'Sábila', tipoEspacio: 'patio'),
      );

      expect(repo.plantas, hasLength(1));
      expect(repo.buscar(planta.id)?.apodo, 'Sábila');
      expect(planta.tieneSensorHumedad, isFalse);
      expect(avisos, 1);
    });

    test('buscar un id que no existe devuelve null', () {
      expect(RepositorioPlantasMemoria().buscar('no-existe'), isNull);
    });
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

  group('Alertas', () {
    test('los ejemplos respetan los sensores opcionales', () {
      final repo = RepositorioPlantasMemoria();
      for (final alerta in repo.alertas) {
        final planta = repo.buscar(alerta.plantaId)!;
        if (alerta.tipo.startsWith('humedad_')) {
          expect(planta.tieneSensorHumedad, isTrue, reason: alerta.id);
        }
      }
      // Hay riego pendiente en una planta sin sensor.
      expect(
        repo.alertas.any(
          (a) =>
              a.tipo == 'riego_pendiente' &&
              !repo.buscar(a.plantaId)!.tieneSensorHumedad,
        ),
        isTrue,
      );
    });

    test('van de la más reciente a la más vieja', () {
      final fechas = RepositorioPlantasMemoria().alertas
          .map((a) => a.fecha)
          .toList();
      for (var i = 1; i < fechas.length; i++) {
        expect(fechas[i - 1].isAfter(fechas[i]), isTrue);
      }
    });

    test('atender una alerta la marca y avisa una sola vez', () {
      final repo = RepositorioPlantasMemoria();
      final antes = repo.alertasPendientes;
      var avisos = 0;
      repo.addListener(() => avisos++);

      repo.atenderAlerta('alerta-1');
      repo.atenderAlerta('alerta-1'); // la segunda vez no hace nada
      repo.atenderAlerta('no-existe');

      expect(repo.alertasPendientes, antes - 1);
      expect(avisos, 1);
    });
  });
}
