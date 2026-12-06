import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Monta la app sin sesión (empieza en el inicio de sesión) en una pantalla
/// de teléfono alta para que quepa el formulario de registro.
Future<void> montarSinSesion(WidgetTester tester) async {
  tester.view.physicalSize = const Size(420, 1400);
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final sesion = ControladorSesion(RepositorioSesionMemoria());
  addTearDown(sesion.dispose);

  await tester.pumpWidget(AppPlantas(sesion: sesion));
  await tester.pumpAndSettle();
}

/// Asegura que el widget esté visible y lo toca.
Future<void> tocar(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<void> escribir(WidgetTester tester, String clave, String texto) async {
  final campo = find.byKey(Key(clave));
  await tester.ensureVisible(campo);
  await tester.enterText(campo, texto);
  await tester.pumpAndSettle();
}

void main() {
  group('Inicio de sesión', () {
    testWidgets('vacío muestra los errores y no entra', (tester) async {
      await montarSinSesion(tester);

      await tocar(tester, find.byKey(const Key('login_entrar')));

      expect(find.text('Escribe tu correo.'), findsOneWidget);
      expect(find.text('Escribe tu contraseña.'), findsOneWidget);
      expect(find.byType(NavigationBar), findsNothing);
    });

    testWidgets('correo inválido muestra su error', (tester) async {
      await montarSinSesion(tester);

      await escribir(tester, 'login_correo', 'chris@');
      await escribir(tester, 'login_password', 'lo-que-sea');
      await tocar(tester, find.byKey(const Key('login_entrar')));

      expect(
        find.text('Escribe un correo válido, como nombre@ejemplo.com.'),
        findsOneWidget,
      );
      expect(find.byType(NavigationBar), findsNothing);
    });

    testWidgets('datos válidos entran a la app', (tester) async {
      await montarSinSesion(tester);

      await escribir(tester, 'login_correo', 'chris@ejemplo.com');
      await escribir(tester, 'login_password', 'clave-segura-123');
      await tocar(tester, find.byKey(const Key('login_entrar')));

      expect(find.byType(NavigationBar), findsOneWidget);
    });
  });

  group('Registro', () {
    Future<void> irARegistro(WidgetTester tester) async {
      await montarSinSesion(tester);
      await tocar(tester, find.text('Crear cuenta'));
    }

    testWidgets('vacío muestra un error por cada campo', (tester) async {
      await irARegistro(tester);

      await tocar(tester, find.byKey(const Key('registro_crear')));

      expect(find.text('Escribe tu nombre.'), findsOneWidget);
      expect(find.text('Escribe tus apellidos.'), findsOneWidget);
      expect(find.text('Escribe tu correo.'), findsOneWidget);
      expect(find.text('Elige tu estado.'), findsOneWidget);
      expect(find.text('Escribe una contraseña.'), findsOneWidget);
      expect(find.text('Repite la contraseña.'), findsOneWidget);
    });

    testWidgets('contraseña corta y que no coincide', (tester) async {
      await irARegistro(tester);

      await escribir(tester, 'registro_password', '123');
      await escribir(tester, 'registro_confirmacion', '1234');
      await tocar(tester, find.byKey(const Key('registro_crear')));

      expect(find.text('Debe tener al menos 8 caracteres.'), findsOneWidget);
      expect(find.text('Las contraseñas no coinciden.'), findsOneWidget);
    });

    testWidgets('datos válidos regresan al inicio de sesión', (tester) async {
      await irARegistro(tester);

      await escribir(tester, 'registro_nombre', 'Chris');
      await escribir(tester, 'registro_apellidos', 'Jáuregui Rangel');
      await escribir(tester, 'registro_correo', 'chris@ejemplo.com');
      await tocar(tester, find.byKey(const Key('registro_estado')));
      await tocar(tester, find.text('Aguascalientes').last);
      await escribir(tester, 'registro_password', 'clave-segura-123');
      await escribir(tester, 'registro_confirmacion', 'clave-segura-123');
      await tocar(tester, find.byKey(const Key('registro_crear')));

      expect(
        find.text('Cuenta creada. Ya puedes iniciar sesión.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('login_entrar')), findsOneWidget);

      // Deja que el aviso termine antes de cerrar la prueba.
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
    });
  });

  group('Errores que vienen de los datos', () {
    Future<void> registrar(WidgetTester tester, String password) async {
      await tocar(tester, find.text('Crear cuenta'));
      await escribir(tester, 'registro_nombre', 'Chris');
      await escribir(tester, 'registro_apellidos', 'Jáuregui Rangel');
      await escribir(tester, 'registro_correo', 'chris@ejemplo.com');
      await tocar(tester, find.byKey(const Key('registro_estado')));
      await tocar(tester, find.text('Aguascalientes').last);
      await escribir(tester, 'registro_password', password);
      await escribir(tester, 'registro_confirmacion', password);
      await tocar(tester, find.byKey(const Key('registro_crear')));
    }

    testWidgets('registrar un correo repetido muestra el error', (
      tester,
    ) async {
      await montarSinSesion(tester);
      await registrar(tester, 'clave-segura-123');
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();

      await registrar(tester, 'otra-clave-456');

      expect(find.text('Ya existe una cuenta con ese correo.'), findsOneWidget);
      // Se queda en el registro.
      expect(find.byKey(const Key('registro_crear')), findsOneWidget);
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
    });

    testWidgets('contraseña incorrecta de una cuenta registrada', (
      tester,
    ) async {
      await montarSinSesion(tester);
      await registrar(tester, 'clave-segura-123');
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();

      await escribir(tester, 'login_correo', 'chris@ejemplo.com');
      await escribir(tester, 'login_password', 'equivocada');
      await tocar(tester, find.byKey(const Key('login_entrar')));

      expect(find.byKey(const Key('login_error')), findsOneWidget);
      expect(find.text('Correo o contraseña incorrectos.'), findsOneWidget);
      expect(find.byType(NavigationBar), findsNothing);
    });
  });
}
