// Pruebas de la LÓGICA del riego (C8): dominio, datos y controlador.
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';

import 'apoyo/app_de_prueba.dart';

void main() {
  final ahora = DateTime(2026, 12, 5, 18);

  // fn_proximo_riego = COALESCE(max(riego) + frecuencia, fecha_registro)
  group('proximoRiego (como fn_proximo_riego)', () {
    test('último riego + frecuencia', () {
      expect(
        proximoRiego(
          ultimoRiego: DateTime(2026, 12, 1, 9),
          fechaRegistro: DateTime(2026, 11, 1),
          frecuenciaDias: 7,
          ahora: ahora,
        ),
        DateTime(2026, 12, 8, 9),
      );
    });

    test('nunca regada: toca desde el registro, sin sumar la frecuencia', () {
      expect(
        proximoRiego(
          ultimoRiego: null,
          fechaRegistro: DateTime(2026, 12, 3),
          frecuenciaDias: 2,
          ahora: ahora,
        ),
        DateTime(2026, 12, 3),
      );
    });

    test('sin riego ni registro: toca ya', () {
      expect(
        proximoRiego(
          ultimoRiego: null,
          fechaRegistro: null,
          frecuenciaDias: 7,
          ahora: ahora,
        ),
        ahora,
      );
    });
  });

  group('diasParaRiego cuenta días de calendario', () {
    test('hoy, mañana y atrasado', () {
      expect(diasParaRiego(DateTime(2026, 12, 5, 23), ahora), 0);
      expect(diasParaRiego(DateTime(2026, 12, 6, 1), ahora), 1);
      expect(diasParaRiego(DateTime(2026, 12, 3, 20), ahora), -2);
    });

    test('mañana temprano es 1 día aunque falten pocas horas', () {
      final noche = DateTime(2026, 12, 5, 23, 30);
      expect(diasParaRiego(DateTime(2026, 12, 6, 0, 30), noche), 1);
    });
  });

  group('Validaciones del riego', () {
    test('cantidad opcional, entera, de 1 a 20000 ml', () {
      expect(validarCantidadMl(null), isNull);
      expect(validarCantidadMl('  '), isNull);
      expect(validarCantidadMl('1'), isNull);
      expect(validarCantidadMl('20000'), isNull);
      expect(validarCantidadMl('0'), contains('entre 1 y 20000'));
      expect(validarCantidadMl('20001'), contains('entre 1 y 20000'));
      expect(validarCantidadMl('-5'), contains('entre 1 y 20000'));
      expect(validarCantidadMl('2.5'), contains('números enteros'));
      expect(validarCantidadMl('mucha'), contains('números enteros'));
    });

    test('fecha obligatoria y no futura', () {
      expect(validarFechaRiego(null, ahora), 'Elige la fecha del riego.');
      expect(validarFechaRiego(ahora, ahora), isNull);
      expect(
        validarFechaRiego(ahora.add(const Duration(minutes: 1)), ahora),
        'La fecha del riego no puede ser futura.',
      );
    });
  });

  group('Planta.conRiego', () {
    const base = Planta(id: 'p', especieId: 1, apodo: 'A', tipoEspacio: 'casa');

    test('guarda el riego más reciente', () {
      final regada = base.conRiego(DateTime(2026, 12, 1));
      expect(regada.fechaUltimoRiego, DateTime(2026, 12, 1));
      expect(base.fechaUltimoRiego, isNull); // la original no cambia
    });

    test('un riego registrado tarde no reemplaza a uno más nuevo', () {
      final regada = base
          .conRiego(DateTime(2026, 12, 4))
          .conRiego(DateTime(2026, 12, 1));
      expect(regada.fechaUltimoRiego, DateTime(2026, 12, 4));
    });
  });

  group(
    'RepositorioPlantasMemoria.registrarRiego (como sp_registrar_riego)',
    () {
      test('guarda el último riego de la planta', () async {
        final repo = RepositorioPlantasMemoria();
        final fecha = DateTime.now().subtract(const Duration(minutes: 1));

        final riego = await repo.registrarRiego(
          'ejemplo-3',
          NuevoRiego(fecha: fecha, cantidadMl: 250),
        );

        expect(riego.cantidadMl, 250);
        final planta = (await repo.listarPlantas()).firstWhere(
          (p) => p.id == 'ejemplo-3',
        );
        expect(planta.fechaUltimoRiego, fecha);
      });

      test('atiende SOLO el riego pendiente de esa planta', () async {
        final repo = RepositorioPlantasMemoria();

        await repo.registrarRiego(
          'ejemplo-1',
          NuevoRiego(fecha: DateTime.now()),
        );

        final alertas = await repo.listarAlertas();
        Alerta de(String id) => alertas.firstWhere((a) => a.id == id);
        // alerta-3: riego pendiente del Pothos → atendida.
        expect(de('alerta-3').atendida, isTrue);
        // alerta-1: riego pendiente de OTRA planta → sigue pendiente.
        expect(de('alerta-1').atendida, isFalse);
        // alerta-2: humedad (depende del sensor, no del riego) → sin cambio.
        expect(de('alerta-2').atendida, isFalse);
      });

      test('rechaza planta inexistente, fecha futura y cantidad inválida', () {
        final repo = RepositorioPlantasMemoria();
        final ahoraReal = DateTime.now();

        expect(
          repo.registrarRiego('no-existe', NuevoRiego(fecha: ahoraReal)),
          throwsA(isA<ErrorDatos>()),
        );
        expect(
          repo.registrarRiego(
            'ejemplo-1',
            NuevoRiego(fecha: ahoraReal.add(const Duration(days: 1))),
          ),
          throwsA(isA<ErrorDatos>()),
        );
        expect(
          repo.registrarRiego(
            'ejemplo-1',
            NuevoRiego(fecha: ahoraReal, cantidadMl: 0),
          ),
          throwsA(isA<ErrorDatos>()),
        );
      });
    },
  );

  group('ControladorPlantas.registrarRiego', () {
    test('Exito: actualiza la planta y baja las alertas pendientes', () async {
      final c = ControladorPlantas(RepositorioPlantasMemoria());
      await c.cargar();
      var avisos = 0;
      c.addListener(() => avisos++);

      final resultado = await c.registrarRiego(
        'ejemplo-3',
        NuevoRiego(fecha: DateTime.now()),
      );

      expect(resultado, isA<Exito<Riego>>());
      expect(c.buscar('ejemplo-3')!.fechaUltimoRiego, isNotNull);
      expect(c.alertasPendientes, 2);
      expect(avisos, 1);
    });

    test('Fallo: no cambia nada si el repositorio falla', () async {
      final c = ControladorPlantas(RepositorioQueFallaAlGuardar());
      await c.cargar();

      final resultado = await c.registrarRiego(
        'ejemplo-3',
        NuevoRiego(fecha: DateTime.now()),
      );

      expect(resultado, isA<Fallo<Riego>>());
      expect(c.buscar('ejemplo-3')!.fechaUltimoRiego, isNull);
      expect(c.alertasPendientes, 3);
    });
  });
}
