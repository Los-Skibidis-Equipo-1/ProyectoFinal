// Pruebas de la LISTA de plantas (C8).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/app_de_prueba.dart';

void main() {
  group('Contenido', () {
    testWidgets('muestra cada planta con su especie y su espacio', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.plantas);

      expect(find.text('Pothos de la sala'), findsOneWidget);
      expect(find.text('Pothos · Casa'), findsOneWidget);
      expect(find.text('Monstera del estudio'), findsOneWidget);
      expect(find.text('Monstera · Departamento'), findsOneWidget);
      expect(find.text('Albahaca del patio'), findsOneWidget);
      expect(find.text('Albahaca · Patio'), findsOneWidget);
    });

    testWidgets('cada tarjeta indica el estado de su sensor', (tester) async {
      await montarApp(tester, ruta: Rutas.plantas);

      // Uno por planta: con datos, sin lecturas recientes y sin sensor.
      expect(find.byTooltip('Sensor con datos'), findsOneWidget);
      expect(find.byTooltip('El sensor no responde'), findsOneWidget);
      expect(find.byTooltip('Sin sensor'), findsOneWidget);
    });

    testWidgets('sin plantas muestra un mensaje y el botón de agregar', (
      tester,
    ) async {
      await montarApp(
        tester,
        ruta: Rutas.plantas,
        repositorio: RepositorioPlantasMemoria(conEjemplos: false),
      );

      expect(find.textContaining('Todavía no tienes plantas'), findsOneWidget);
      expect(find.byKey(const Key('plantas_agregar')), findsOneWidget);
      expect(find.byType(Card), findsNothing);
    });
  });

  group('Navegación', () {
    testWidgets('tocar una planta abre su detalle', (tester) async {
      await montarApp(tester, ruta: Rutas.plantas);

      await tocar(tester, find.text('Monstera del estudio'));

      expect(find.text('Datos'), findsOneWidget);
      expect(find.text('Monstera'), findsOneWidget); // especie en el detalle
    });

    testWidgets('el botón de agregar abre el formulario', (tester) async {
      await montarApp(tester, ruta: Rutas.plantas);

      await tocar(tester, find.byKey(const Key('plantas_agregar')));

      expect(find.byKey(const Key('planta_apodo')), findsOneWidget);
    });
  });

  group('Diseño adaptativo', () {
    testWidgets('teléfono: una columna (ListView)', (tester) async {
      await montarApp(tester, ruta: Rutas.plantas, tamano: telefono);
      expect(find.byType(ListView), findsOneWidget);
      expect(find.byType(GridView), findsNothing);
    });

    testWidgets('tableta: cuadrícula de 2 columnas', (tester) async {
      await montarApp(tester, ruta: Rutas.plantas, tamano: tableta);
      expect(find.byType(GridView), findsOneWidget);

      // Las dos primeras tarjetas quedan lado a lado (misma altura).
      final primera = tester.getTopLeft(find.text('Pothos de la sala'));
      final segunda = tester.getTopLeft(find.text('Monstera del estudio'));
      expect(primera.dy, segunda.dy);
      expect(segunda.dx, greaterThan(primera.dx));
    });

    testWidgets('escritorio: cuadrícula con las tres en un renglón', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.plantas, tamano: escritorio);

      final alturas = {
        for (final apodo in [
          'Pothos de la sala',
          'Monstera del estudio',
          'Albahaca del patio',
        ])
          tester.getTopLeft(find.text(apodo)).dy,
      };
      expect(alturas, hasLength(1));
    });
  });
}
