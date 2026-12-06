import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Los tres anchos que pide la issue C5.
const telefono = Size(360, 800);
const tableta = Size(800, 1000);
const escritorio = Size(1280, 800);

/// Abre la app con sesión en [ruta]. Si algo se desborda, Flutter lanza un
/// error de "overflow" y la prueba falla: así se comprueba "sin desbordes".
Future<ControladorPlantas> montar(
  WidgetTester tester, {
  required Size tamano,
  String ruta = Rutas.plantas,
}) async {
  tester.view.physicalSize = tamano;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final sesion = ControladorSesion(RepositorioSesionMemoria());
  await sesion.iniciarSesion(
    correo: 'chris@ejemplo.com',
    password: 'clave-segura-123',
  );
  final plantas = ControladorPlantas(RepositorioPlantasMemoria());
  await plantas.cargar();
  addTearDown(sesion.dispose);
  addTearDown(plantas.dispose);

  await tester.pumpWidget(
    AppPlantas(sesion: sesion, plantas: plantas, ubicacionInicial: ruta),
  );
  await tester.pumpAndSettle();
  return plantas;
}

Future<void> tocar(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// Falla las primeras [fallas] veces que se le piden las plantas; después
/// responde como el repositorio en memoria. Sirve para probar "Reintentar".
class RepositorioInestable implements RepositorioPlantas {
  RepositorioInestable({this.fallas = 1});

  int fallas;
  final _real = RepositorioPlantasMemoria();

  @override
  Future<List<Planta>> listarPlantas() {
    if (fallas > 0) {
      fallas--;
      return Future.error(const ErrorDatos('Sin conexión con el servidor.'));
    }
    return _real.listarPlantas();
  }

  @override
  Future<List<Especie>> listarEspecies() => _real.listarEspecies();
  @override
  Future<List<Alerta>> listarAlertas() => _real.listarAlertas();
  @override
  Future<Planta> agregarPlanta(NuevaPlanta datos) => _real.agregarPlanta(datos);
  @override
  Future<void> atenderAlerta(String alertaId) => _real.atenderAlerta(alertaId);
}

void main() {
  group('Lista', () {
    testWidgets('muestra las plantas de ejemplo', (tester) async {
      await montar(tester, tamano: telefono);

      expect(find.text('Pothos de la sala'), findsOneWidget);
      expect(find.text('Monstera del estudio'), findsOneWidget);
      expect(find.text('Albahaca del patio'), findsOneWidget);
    });

    testWidgets('teléfono: lista', (tester) async {
      await montar(tester, tamano: telefono);
      expect(find.byType(ListView), findsOneWidget);
      expect(find.byType(GridView), findsNothing);
    });

    testWidgets('tableta: cuadrícula', (tester) async {
      await montar(tester, tamano: tableta);
      expect(find.byType(GridView), findsOneWidget);
    });
  });

  group('Alta', () {
    testWidgets('formulario vacío muestra los errores', (tester) async {
      await montar(tester, tamano: telefono, ruta: Rutas.nuevaPlanta);

      await tocar(tester, find.byKey(const Key('planta_guardar')));

      expect(find.text('Escribe un apodo para tu planta.'), findsOneWidget);
      expect(find.text('Elige la especie.'), findsOneWidget);
      expect(find.text('Elige dónde está la planta.'), findsOneWidget);
    });

    testWidgets('se agrega y se ve una planta de ejemplo', (tester) async {
      final plantas = await montar(tester, tamano: telefono);

      // Desde la lista, botón "Agregar planta".
      await tocar(tester, find.byKey(const Key('plantas_agregar')));
      expect(find.text('Agregar planta'), findsOneWidget);

      await tester.enterText(
        find.byKey(const Key('planta_apodo')),
        'Sábila de la cocina',
      );
      await tocar(tester, find.byKey(const Key('planta_especie')));
      await tocar(tester, find.text('Sábila').last);
      await tocar(tester, find.byKey(const Key('planta_espacio')));
      await tocar(tester, find.text('Casa').last);
      await tester.enterText(
        find.byKey(const Key('planta_ubicacion')),
        'Junto al fregadero',
      );
      await tocar(tester, find.byKey(const Key('planta_guardar')));

      // Se guardó y se abrió su detalle, en el estado "sin sensor".
      expect(plantas.plantas, hasLength(4));
      expect(find.text('Sábila de la cocina'), findsOneWidget);
      expect(find.text('Junto al fregadero'), findsOneWidget);
      expect(
        find.textContaining('Esta planta no tiene sensor de humedad'),
        findsOneWidget,
      );

      // Al regresar, aparece en la lista.
      await tocar(tester, find.byType(BackButton));
      expect(find.text('Sábila de la cocina'), findsOneWidget);

      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
    });
  });

  group('Detalle y sensores opcionales', () {
    Future<void> abrir(WidgetTester tester, String id) =>
        montar(tester, tamano: telefono, ruta: Rutas.detallePlanta(id));

    SwitchListTile alertas(WidgetTester tester) =>
        tester.widget(find.byKey(const Key('detalle_alertas_humedad')));

    testWidgets('con datos: indicador y alertas activas', (tester) async {
      await abrir(tester, 'ejemplo-1');

      expect(find.textContaining('Sensor activo'), findsOneWidget);
      expect(find.textContaining('Humedad: 48 % · Ideal'), findsOneWidget);
      expect(alertas(tester).onChanged, isNotNull);
    });

    testWidgets('sensor sin lecturas recientes: avisa que no responde', (
      tester,
    ) async {
      await abrir(tester, 'ejemplo-2');

      expect(find.textContaining('El sensor no responde'), findsOneWidget);
      expect(find.text('Hidratación: sin dato'), findsOneWidget);
    });

    testWidgets('sin sensor: deshabilitado, no oculto', (tester) async {
      await abrir(tester, 'ejemplo-3');

      expect(
        find.textContaining('Esta planta no tiene sensor de humedad'),
        findsOneWidget,
      );
      // Los controles siguen en pantalla...
      expect(find.text('Hidratación: sin dato'), findsOneWidget);
      expect(find.text('Gráfica de humedad no disponible'), findsOneWidget);
      expect(find.text('Alertas de humedad'), findsOneWidget);
      // ...pero las alertas están deshabilitadas.
      expect(alertas(tester).onChanged, isNull);
    });

    testWidgets('id que no existe', (tester) async {
      await abrir(tester, 'no-existe');
      expect(find.text('Planta no encontrada'), findsOneWidget);
    });
  });

  group('Sin desbordes a 360, 800 y 1280 px', () {
    for (final (nombre, tamano) in [
      ('teléfono', telefono),
      ('tableta', tableta),
      ('escritorio', escritorio),
    ]) {
      testWidgets('$nombre: lista', (tester) async {
        await montar(tester, tamano: tamano);
        expect(tester.takeException(), isNull);
      });

      testWidgets('$nombre: formulario de alta', (tester) async {
        await montar(tester, tamano: tamano, ruta: Rutas.nuevaPlanta);
        expect(tester.takeException(), isNull);
      });

      for (final id in ['ejemplo-1', 'ejemplo-2', 'ejemplo-3']) {
        testWidgets('$nombre: detalle $id', (tester) async {
          await montar(tester, tamano: tamano, ruta: Rutas.detallePlanta(id));
          expect(tester.takeException(), isNull);
        });
      }
    }
  });

  group('Sin red', () {
    testWidgets('muestra el error y "Reintentar" carga los datos', (
      tester,
    ) async {
      tester.view.physicalSize = telefono;
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.reset);

      final sesion = ControladorSesion(RepositorioSesionMemoria());
      await sesion.iniciarSesion(correo: 'a@b.com', password: 'x');
      final plantas = ControladorPlantas(RepositorioInestable());
      addTearDown(sesion.dispose);
      addTearDown(plantas.dispose);

      await tester.pumpWidget(
        AppPlantas(
          sesion: sesion,
          plantas: plantas,
          ubicacionInicial: Rutas.plantas,
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Sin conexión con el servidor.'), findsOneWidget);
      expect(find.text('Pothos de la sala'), findsNothing);

      await tester.tap(find.byKey(const Key('reintentar_carga')));
      await tester.pumpAndSettle();

      expect(find.text('Pothos de la sala'), findsOneWidget);
    });
  });
}
