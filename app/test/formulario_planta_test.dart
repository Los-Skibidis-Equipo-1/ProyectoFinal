// Pruebas del FORMULARIO de alta de planta (C8).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/dominio/catalogos.dart';
import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/app_de_prueba.dart';

void main() {
  group('Validación', () {
    testWidgets('vacío: error en cada campo obligatorio', (tester) async {
      await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await tocar(tester, find.byKey(const Key('planta_guardar')));

      expect(find.text('Escribe un apodo para tu planta.'), findsOneWidget);
      expect(find.text('Elige la especie.'), findsOneWidget);
      expect(find.text('Elige dónde está la planta.'), findsOneWidget);
    });

    testWidgets('apodo de más de 80 caracteres', (tester) async {
      await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await escribir(tester, 'planta_apodo', 'a' * 81);

      expect(find.text('Máximo 80 caracteres.'), findsOneWidget);
    });

    testWidgets('ubicación de más de 200 caracteres', (tester) async {
      await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await escribir(tester, 'planta_ubicacion', 'b' * 201);

      expect(find.text('Máximo 200 caracteres.'), findsOneWidget);
    });

    testWidgets('con datos inválidos no guarda nada', (tester) async {
      final app = await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await escribir(tester, 'planta_apodo', 'Solo apodo');
      await tocar(tester, find.byKey(const Key('planta_guardar')));

      expect(app.plantas.plantas, hasLength(3));
      expect(find.byKey(const Key('planta_guardar')), findsOneWidget);
    });
  });

  group('Opciones', () {
    testWidgets('la especie ofrece todo el catálogo', (tester) async {
      final app = await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await tocar(tester, find.byKey(const Key('planta_especie')));

      for (final especie in app.plantas.especies) {
        expect(find.text(especie.nombreComun), findsWidgets);
      }
    });

    testWidgets('el tipo de espacio ofrece solo los valores de la base', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await tocar(tester, find.byKey(const Key('planta_espacio')));

      expect(tiposEspacio, hasLength(4)); // CHECK ck_planta_espacio
      for (final (_, etiqueta) in tiposEspacio) {
        expect(find.text(etiqueta), findsWidgets);
      }
    });

    testWidgets('la fecha se elige con el calendario', (tester) async {
      await montarApp(tester, ruta: Rutas.nuevaPlanta);

      await tocar(tester, find.byKey(const Key('planta_fecha')));
      await tocar(tester, find.text('OK'));

      expect(find.text(formatoFecha(DateTime.now())), findsOneWidget);
    });
  });

  group('Guardar', () {
    testWidgets('se agrega y se ve una planta de ejemplo', (tester) async {
      final app = await montarApp(tester, ruta: Rutas.plantas);

      await tocar(tester, find.byKey(const Key('plantas_agregar')));
      await escribir(tester, 'planta_apodo', 'Sábila de la cocina');
      await elegir(tester, 'planta_especie', 'Sábila');
      await elegir(tester, 'planta_espacio', 'Casa');
      await escribir(tester, 'planta_ubicacion', 'Junto al fregadero');
      await tocar(tester, find.byKey(const Key('planta_guardar')));

      // Se guardó y abrió su detalle, sin sensor y con su riego.
      expect(app.plantas.plantas, hasLength(4));
      expect(find.text('Sábila de la cocina'), findsOneWidget);
      expect(find.text('Junto al fregadero'), findsOneWidget);
      expect(
        find.textContaining('Esta planta no tiene sensor de humedad'),
        findsOneWidget,
      );
      expect(find.text('Nunca se ha regado'), findsOneWidget);
      // Nunca regada: le toca desde que se registró (fn_proximo_riego).
      expect(
        tester.widget<Text>(find.byKey(const Key('riego_proximo'))).data,
        'Hoy',
      );

      // Al regresar, aparece en la lista.
      await tocar(tester, find.byType(BackButton));
      expect(find.text('Sábila de la cocina'), findsOneWidget);
      await esperarAvisos(tester);
    });

    testWidgets('si falla al guardar, avisa y se queda en el formulario', (
      tester,
    ) async {
      final app = await montarApp(
        tester,
        ruta: Rutas.nuevaPlanta,
        repositorio: RepositorioQueFallaAlGuardar(),
      );

      await escribir(tester, 'planta_apodo', 'No se guarda');
      await elegir(tester, 'planta_especie', 'Pothos');
      await elegir(tester, 'planta_espacio', 'Oficina');
      await tocar(tester, find.byKey(const Key('planta_guardar')));

      expect(find.text('Sin conexión con el servidor.'), findsOneWidget);
      expect(find.byKey(const Key('planta_guardar')), findsOneWidget);
      expect(app.plantas.plantas, hasLength(3));
      await esperarAvisos(tester);
    });
  });
}
