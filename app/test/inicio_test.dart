// Pruebas de la pantalla de Inicio (resumen del jardín).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/ui/inicio/pantalla_inicio.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/app_de_prueba.dart';

void main() {
  // Datos de ejemplo: Pothos con riego atrasado (crítica), Monstera con el
  // sensor sin lecturas recientes (atención) y Albahaca nunca regada desde
  // ayer (crítica). Hay 3 alertas pendientes y 1 atendida.

  testWidgets('saluda y resume cuántas plantas necesitan atención', (
    tester,
  ) async {
    await montarApp(tester, ruta: Rutas.inicio);

    expect(find.byKey(const Key('inicio_saludo')), findsOneWidget);
    expect(find.text('3 plantas necesitan atención'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(const Key('inicio_criticas')),
        matching: find.text('2'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const Key('inicio_atencion')),
        matching: find.text('1'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const Key('inicio_bien')),
        matching: find.text('0'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('lista las plantas urgentes con su motivo', (tester) async {
    await montarApp(tester, ruta: Rutas.inicio);

    expect(find.byKey(const Key('inicio_urgente_ejemplo-1')), findsOneWidget);
    expect(find.byKey(const Key('inicio_urgente_ejemplo-2')), findsOneWidget);
    expect(find.byKey(const Key('inicio_urgente_ejemplo-3')), findsOneWidget);
    expect(find.text('Riego atrasado'), findsNWidgets(2));
  });

  testWidgets('tocar una planta urgente abre su detalle', (tester) async {
    await montarApp(tester, ruta: Rutas.inicio);

    await tocar(tester, find.byKey(const Key('inicio_urgente_ejemplo-1')));

    expect(find.text('Datos'), findsOneWidget);
  });

  testWidgets('muestra las alertas pendientes y lleva a Alertas', (
    tester,
  ) async {
    await montarApp(tester, ruta: Rutas.inicio);

    expect(find.text('3 alertas pendientes'), findsOneWidget);
    await tocar(tester, find.byKey(const Key('inicio_alertas')));

    expect(find.text('Pendientes'), findsOneWidget);
  });

  testWidgets('sin plantas invita a agregar la primera', (tester) async {
    await montarApp(
      tester,
      ruta: Rutas.inicio,
      repositorio: RepositorioPlantasMemoria(conEjemplos: false),
    );

    expect(find.byKey(const Key('inicio_sin_plantas')), findsOneWidget);
    expect(find.byKey(const Key('inicio_agregar')), findsOneWidget);
  });

  testWidgets('en escritorio también cabe todo', (tester) async {
    await montarApp(tester, ruta: Rutas.inicio, tamano: escritorio);

    expect(find.text('3 plantas necesitan atención'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test('fecha larga en español', () {
    expect(fechaLarga(DateTime(2026, 12, 6)), 'domingo 6 de diciembre');
    expect(fechaLarga(DateTime(2026, 1, 1)), 'jueves 1 de enero');
  });
}
