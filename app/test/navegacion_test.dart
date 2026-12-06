import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

const telefono = Size(400, 800);
const escritorio = Size(1280, 800);

/// Monta la app con un tamaño de pantalla dado y una sesión dada.
Future<void> montar(
  WidgetTester tester, {
  required Size tamano,
  required bool conSesion,
}) async {
  tester.view.physicalSize = tamano;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final sesion = ControladorSesion(RepositorioSesionMemoria());
  if (conSesion) {
    await sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: 'clave-segura-123',
    );
  }
  addTearDown(sesion.dispose);

  await tester.pumpWidget(AppPlantas(sesion: sesion));
  await tester.pumpAndSettle();
}

/// Llena el inicio de sesión con datos válidos y pica "Entrar" (desde C4 el
/// formulario se valida, así que ya no basta con picar el botón).
Future<void> entrar(WidgetTester tester) async {
  await tester.enterText(
    find.byKey(const Key('login_correo')),
    'chris@ejemplo.com',
  );
  await tester.enterText(
    find.byKey(const Key('login_password')),
    'clave-segura-123',
  );
  await tester.tap(find.byKey(const Key('login_entrar')));
  await tester.pumpAndSettle();
}

void main() {
  group('Rutas protegidas', () {
    testWidgets('sin sesión manda al inicio de sesión', (tester) async {
      await montar(tester, tamano: telefono, conSesion: false);

      expect(find.byKey(const Key('login_entrar')), findsOneWidget);
      expect(find.byType(NavigationBar), findsNothing);
    });

    testWidgets('al entrar llega a Inicio', (tester) async {
      await montar(tester, tamano: telefono, conSesion: false);

      await entrar(tester);

      expect(find.text('Aquí irá el resumen de tus plantas.'), findsOneWidget);
      expect(find.byType(NavigationBar), findsOneWidget);
    });

    testWidgets('al cerrar sesión regresa al inicio de sesión', (tester) async {
      await montar(tester, tamano: telefono, conSesion: true);

      await tester.tap(find.byIcon(Icons.person_outline));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('perfil_cerrar_sesion')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const Key('confirmar_cerrar_sesion')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('login_entrar')), findsOneWidget);
    });
  });

  group('Navegación adaptativa', () {
    testWidgets('teléfono: barra inferior', (tester) async {
      await montar(tester, tamano: telefono, conSesion: true);

      expect(find.byType(NavigationBar), findsOneWidget);
      expect(find.byType(NavigationRail), findsNothing);
    });

    testWidgets('pantalla ancha: barra lateral', (tester) async {
      await montar(tester, tamano: escritorio, conSesion: true);

      expect(find.byType(NavigationRail), findsOneWidget);
      expect(find.byType(NavigationBar), findsNothing);
    });

    testWidgets('se navega entre las cuatro secciones', (tester) async {
      await montar(tester, tamano: telefono, conSesion: true);

      await tester.tap(find.byIcon(Icons.local_florist_outlined));
      await tester.pumpAndSettle();
      expect(find.text('Mis plantas'), findsOneWidget);

      await tester.tap(find.byIcon(Icons.notifications_outlined));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('filtro_pendientes')), findsOneWidget);

      await tester.tap(find.byIcon(Icons.person_outline));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('perfil_cerrar_sesion')), findsOneWidget);
    });

    testWidgets('abre el detalle de una planta y regresa', (tester) async {
      await montar(tester, tamano: telefono, conSesion: true);

      await tester.tap(find.byIcon(Icons.local_florist_outlined));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Pothos de la sala'));
      await tester.pumpAndSettle();

      expect(find.text('Datos'), findsOneWidget);
      expect(find.byType(BackButton), findsOneWidget);

      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(find.text('Mis plantas'), findsOneWidget);
    });
  });
}
