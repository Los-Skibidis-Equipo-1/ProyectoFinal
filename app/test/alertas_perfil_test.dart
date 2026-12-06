import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Los tres anchos que pide la issue C6.
const telefono = Size(360, 800);
const tableta = Size(800, 1000);
const escritorio = Size(1280, 800);

class Montaje {
  Montaje(this.sesion, this.plantas);
  final ControladorSesion sesion;
  final ControladorPlantas plantas;
}

Future<Montaje> montar(
  WidgetTester tester, {
  required Size tamano,
  required String ruta,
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
  return Montaje(sesion, plantas);
}

Future<void> tocar(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

void main() {
  group('Alertas', () {
    testWidgets('se ven las alertas pendientes de ejemplo', (tester) async {
      await montar(tester, tamano: telefono, ruta: Rutas.alertas);

      expect(find.text('Riego pendiente · Albahaca del patio'), findsOneWidget);
      expect(find.text('Humedad baja · Monstera del estudio'), findsOneWidget);
      expect(find.text('Riego pendiente · Pothos de la sala'), findsOneWidget);
      // La atendida no sale en "Pendientes".
      expect(find.text('Humedad alta · Pothos de la sala'), findsNothing);
    });

    testWidgets('planta sin sensor: solo riego, nunca humedad', (tester) async {
      await montar(tester, tamano: telefono, ruta: Rutas.alertas);
      await tocar(tester, find.byKey(const Key('filtro_todas')));

      expect(find.text('Riego pendiente · Albahaca del patio'), findsOneWidget);
      expect(find.textContaining('Humedad baja · Albahaca'), findsNothing);
      expect(find.textContaining('Humedad alta · Albahaca'), findsNothing);
    });

    testWidgets('filtros: atendidas y todas', (tester) async {
      await montar(tester, tamano: telefono, ruta: Rutas.alertas);

      await tocar(tester, find.byKey(const Key('filtro_atendidas')));
      expect(find.text('Humedad alta · Pothos de la sala'), findsOneWidget);
      expect(find.text('Riego pendiente · Albahaca del patio'), findsNothing);

      await tocar(tester, find.byKey(const Key('filtro_todas')));
      expect(find.byType(Card), findsNWidgets(4));
    });

    testWidgets(
      'atender una alerta la quita de pendientes y baja la insignia',
      (tester) async {
        final m = await montar(tester, tamano: telefono, ruta: Rutas.alertas);
        expect(find.text('3'), findsOneWidget); // insignia de la barra

        await tocar(tester, find.byKey(const Key('atender_alerta-1')));

        expect(m.plantas.alertasPendientes, 2);
        expect(find.text('Riego pendiente · Albahaca del patio'), findsNothing);
        expect(find.text('2'), findsOneWidget);
      },
    );

    testWidgets('tocar una alerta abre el detalle de su planta', (
      tester,
    ) async {
      await montar(tester, tamano: telefono, ruta: Rutas.alertas);

      await tocar(tester, find.text('Humedad baja · Monstera del estudio'));

      expect(find.text('Monstera del estudio'), findsOneWidget);
      expect(find.textContaining('El sensor no responde'), findsOneWidget);
    });

    testWidgets('sin pendientes muestra un mensaje', (tester) async {
      final m = await montar(tester, tamano: telefono, ruta: Rutas.alertas);
      for (final a in m.plantas.alertas) {
        await m.plantas.atenderAlerta(a.id);
      }
      await tester.pumpAndSettle();

      expect(
        find.textContaining('No tienes alertas pendientes'),
        findsOneWidget,
      );
    });
  });

  group('Perfil', () {
    testWidgets('muestra el correo y el resumen', (tester) async {
      await montar(tester, tamano: telefono, ruta: Rutas.perfil);

      expect(find.text('chris@ejemplo.com'), findsOneWidget);
      expect(find.text('Plantas registradas'), findsOneWidget);
      expect(find.text('Alertas pendientes'), findsOneWidget);
    });

    testWidgets('cancelar no cierra la sesión', (tester) async {
      final m = await montar(tester, tamano: telefono, ruta: Rutas.perfil);

      await tocar(tester, find.byKey(const Key('perfil_cerrar_sesion')));
      expect(find.text('¿Cerrar sesión?'), findsOneWidget);
      await tocar(tester, find.byKey(const Key('cancelar_cerrar_sesion')));

      expect(m.sesion.activa, isTrue);
      expect(find.byKey(const Key('perfil_cerrar_sesion')), findsOneWidget);
    });

    testWidgets('confirmar cierra la sesión y regresa al login', (
      tester,
    ) async {
      final m = await montar(tester, tamano: telefono, ruta: Rutas.perfil);

      await tocar(tester, find.byKey(const Key('perfil_cerrar_sesion')));
      await tocar(tester, find.byKey(const Key('confirmar_cerrar_sesion')));

      expect(m.sesion.activa, isFalse);
      expect(m.sesion.correo, isNull);
      expect(find.byKey(const Key('login_entrar')), findsOneWidget);

      // Ya sin sesión, las rutas protegidas mandan al login.
      expect(find.byType(NavigationBar), findsNothing);
    });
  });

  group('Sin desbordes a 360, 800 y 1280 px', () {
    for (final (nombre, tamano) in [
      ('teléfono', telefono),
      ('tableta', tableta),
      ('escritorio', escritorio),
    ]) {
      testWidgets('$nombre: alertas (todas)', (tester) async {
        await montar(tester, tamano: tamano, ruta: Rutas.alertas);
        await tocar(tester, find.byKey(const Key('filtro_todas')));
        expect(tester.takeException(), isNull);
      });

      testWidgets('$nombre: perfil', (tester) async {
        await montar(tester, tamano: tamano, ruta: Rutas.perfil);
        expect(tester.takeException(), isNull);
      });

      testWidgets('$nombre: diálogo de cierre', (tester) async {
        await montar(tester, tamano: tamano, ruta: Rutas.perfil);
        await tocar(tester, find.byKey(const Key('perfil_cerrar_sesion')));
        expect(tester.takeException(), isNull);
      });
    }
  });
}
