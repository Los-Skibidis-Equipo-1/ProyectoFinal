// Pruebas del RIEGO desde la pantalla de detalle (C8).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/app_de_prueba.dart';

void main() {
  String textoDe(WidgetTester tester, String clave) =>
      tester.widget<Text>(find.byKey(Key(clave))).data!;

  group('Lo que muestra', () {
    testWidgets('planta atrasada (Pothos: cada 7 días, regado hace 8)', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.detallePlanta('ejemplo-1'));

      expect(textoDe(tester, 'riego_ultimo'), startsWith('hace 8 días'));
      expect(textoDe(tester, 'riego_proximo'), 'Atrasado 1 día');
    });

    testWidgets('planta al día (Monstera: cada 7 días, regada hace 3)', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.detallePlanta('ejemplo-2'));

      expect(textoDe(tester, 'riego_proximo'), startsWith('En 4 días'));
    });

    testWidgets('planta sin sensor y nunca regada también tiene riego', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.detallePlanta('ejemplo-3'));

      expect(textoDe(tester, 'riego_ultimo'), 'Nunca se ha regado');
      expect(textoDe(tester, 'riego_proximo'), 'Atrasado 1 día');
      // El botón funciona aunque no haya sensor.
      final boton = tester.widget<ButtonStyleButton>(
        find.byKey(const Key('riego_registrar')),
      );
      expect(boton.onPressed, isNotNull);
    });
  });

  group('Registrar', () {
    testWidgets('registra un riego, actualiza el detalle y atiende la alerta', (
      tester,
    ) async {
      final app = await montarApp(
        tester,
        ruta: Rutas.detallePlanta('ejemplo-3'),
      );
      expect(app.plantas.alertasPendientes, 3);

      await tocar(tester, find.byKey(const Key('riego_registrar')));
      await escribir(tester, 'riego_cantidad', '250');
      await tocar(tester, find.byKey(const Key('riego_guardar')));

      expect(find.text('Riego registrado.'), findsOneWidget);
      expect(textoDe(tester, 'riego_ultimo'), startsWith('hace un momento'));
      expect(textoDe(tester, 'riego_proximo'), startsWith('En 2 días'));
      // sp_registrar_riego atiende el riego_pendiente de ESTA planta.
      expect(app.plantas.alertasPendientes, 2);
      await esperarAvisos(tester);
    });

    testWidgets('la cantidad es opcional', (tester) async {
      await montarApp(tester, ruta: Rutas.detallePlanta('ejemplo-1'));

      await tocar(tester, find.byKey(const Key('riego_registrar')));
      await tocar(tester, find.byKey(const Key('riego_guardar')));

      expect(find.text('Riego registrado.'), findsOneWidget);
      await esperarAvisos(tester);
    });

    for (final (cantidad, error) in [
      ('0', 'Debe estar entre 1 y 20000 ml.'),
      ('20001', 'Debe estar entre 1 y 20000 ml.'),
      ('abc', 'Escribe solo números enteros (ml).'),
      ('2.5', 'Escribe solo números enteros (ml).'),
    ]) {
      testWidgets('cantidad inválida "$cantidad" muestra su error', (
        tester,
      ) async {
        final app = await montarApp(
          tester,
          ruta: Rutas.detallePlanta('ejemplo-1'),
        );

        await tocar(tester, find.byKey(const Key('riego_registrar')));
        await escribir(tester, 'riego_cantidad', cantidad);
        await tocar(tester, find.byKey(const Key('riego_guardar')));

        expect(find.text(error), findsOneWidget);
        // El diálogo sigue abierto y no se registró nada.
        expect(find.byKey(const Key('riego_guardar')), findsOneWidget);
        expect(app.plantas.alertasPendientes, 3);
      });
    }

    testWidgets('cancelar no registra nada', (tester) async {
      final app = await montarApp(
        tester,
        ruta: Rutas.detallePlanta('ejemplo-3'),
      );

      await tocar(tester, find.byKey(const Key('riego_registrar')));
      await escribir(tester, 'riego_cantidad', '300');
      await tocar(tester, find.byKey(const Key('riego_cancelar')));

      expect(find.byKey(const Key('riego_guardar')), findsNothing);
      expect(textoDe(tester, 'riego_ultimo'), 'Nunca se ha regado');
      expect(app.plantas.alertasPendientes, 3);
    });

    testWidgets('si falla al guardar, avisa y no cambia nada', (tester) async {
      final app = await montarApp(
        tester,
        ruta: Rutas.detallePlanta('ejemplo-3'),
        repositorio: RepositorioQueFallaAlGuardar(),
      );

      await tocar(tester, find.byKey(const Key('riego_registrar')));
      await tocar(tester, find.byKey(const Key('riego_guardar')));

      expect(find.text('Sin conexión con el servidor.'), findsOneWidget);
      expect(textoDe(tester, 'riego_ultimo'), 'Nunca se ha regado');
      expect(app.plantas.alertasPendientes, 3);
      await esperarAvisos(tester);
    });
  });

  group('Sin desbordes a 360, 800 y 1280 px', () {
    for (final (nombre, tamano) in [
      ('teléfono', telefono),
      ('tableta', tableta),
      ('escritorio', escritorio),
    ]) {
      testWidgets('$nombre: diálogo de riego', (tester) async {
        await montarApp(
          tester,
          ruta: Rutas.detallePlanta('ejemplo-1'),
          tamano: tamano,
        );
        await tocar(tester, find.byKey(const Key('riego_registrar')));
        expect(tester.takeException(), isNull);
      });
    }
  });
}
