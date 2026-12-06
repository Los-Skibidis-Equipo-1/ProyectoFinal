// La app completa contra la API falsa (C13). Criterio de la issue: "la app
// lista plantas desde la API y avisa si no hay red".
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/repositorio_plantas_api.dart';
import 'package:plantas_app/datos/api/repositorio_sesion_api.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/api_falsa.dart';
import 'apoyo/app_de_prueba.dart';

typedef AppConApi = ({
  ApiFalsa api,
  ControladorSesion sesion,
  ControladorPlantas plantas,
});

/// Arma la app con los repositorios de la API, como en `app.dart` cuando hay
/// `API_URL`, pero con el cliente HTTP falso.
Future<AppConApi> montarConApi(
  WidgetTester tester, {
  required String ruta,
  bool iniciarSesion = true,
}) async {
  tester.view.physicalSize = telefono;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final api = ApiFalsa();
  final cliente = ClienteApi(urlBase: urlPrueba, cliente: api.cliente);
  final sesion = ControladorSesion(RepositorioSesionApi(cliente));
  final plantas = ControladorPlantas(RepositorioPlantasApi(cliente));
  addTearDown(sesion.dispose);
  addTearDown(plantas.dispose);

  if (iniciarSesion) {
    await sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );
  }

  await tester.pumpWidget(
    AppPlantas(sesion: sesion, plantas: plantas, ubicacionInicial: ruta),
  );
  await tester.pumpAndSettle();
  return (api: api, sesion: sesion, plantas: plantas);
}

void main() {
  testWidgets('al iniciar sesión carga y lista las plantas de la API', (
    tester,
  ) async {
    final app = await montarConApi(
      tester,
      ruta: Rutas.plantas,
      iniciarSesion: false,
    );
    // Sin sesión no se pidió nada a /plantas (la API pide token).
    expect(app.api.solicitudes, isEmpty);

    await escribir(tester, 'login_correo', 'chris@ejemplo.com');
    await escribir(tester, 'login_password', passwordPrueba);
    await tocar(tester, find.byKey(const Key('login_entrar')));
    await tocar(tester, find.byIcon(Icons.local_florist_outlined));

    expect(find.text('Pothos de la API'), findsOneWidget);
    expect(find.text('Albahaca de la API'), findsOneWidget);
    // Cada solicitud protegida llevó el token.
    final protegidas = app.api.solicitudes.where(
      (r) => r.url.path != '/api/sesion',
    );
    expect(protegidas, isNotEmpty);
    expect(
      protegidas.every(
        (r) => r.headers['Authorization'] == 'Bearer $tokenPrueba',
      ),
      isTrue,
    );
  });

  testWidgets('sin red: avisa, y "Reintentar" carga cuando vuelve', (
    tester,
  ) async {
    // La sesión se abre con red y luego se "cae" la red, antes de cargar.
    tester.view.physicalSize = telefono;
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    final api = ApiFalsa();
    final cliente = ClienteApi(urlBase: urlPrueba, cliente: api.cliente);
    final sesion = ControladorSesion(RepositorioSesionApi(cliente));
    final plantas = ControladorPlantas(RepositorioPlantasApi(cliente));
    addTearDown(sesion.dispose);
    addTearDown(plantas.dispose);
    await sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );
    api.sinRed = true;

    await tester.pumpWidget(
      AppPlantas(
        sesion: sesion,
        plantas: plantas,
        ubicacionInicial: Rutas.plantas,
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text(ClienteApi.sinConexion), findsOneWidget);
    expect(find.byKey(const Key('reintentar_carga')), findsOneWidget);
    expect(find.text('Pothos de la API'), findsNothing);

    api.sinRed = false;
    await tocar(tester, find.byKey(const Key('reintentar_carga')));

    expect(find.text('Pothos de la API'), findsOneWidget);
  });

  testWidgets('sin red al iniciar sesión: avisa en el formulario', (
    tester,
  ) async {
    final app = await montarConApi(
      tester,
      ruta: Rutas.login,
      iniciarSesion: false,
    );
    app.api.sinRed = true;

    await escribir(tester, 'login_correo', 'chris@ejemplo.com');
    await escribir(tester, 'login_password', passwordPrueba);
    await tocar(tester, find.byKey(const Key('login_entrar')));

    expect(find.text(ClienteApi.sinConexion), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
  });

  testWidgets('el próximo riego del servidor manda sobre el cálculo local', (
    tester,
  ) async {
    await montarConApi(
      tester,
      ruta: Rutas.detallePlanta('11111111-1111-1111-1111-111111111111'),
    );

    // La API falsa dice que tocaba el 01/01/2026: atrasado.
    final proximo = tester
        .widget<Text>(find.byKey(const Key('riego_proximo')))
        .data!;
    expect(proximo, startsWith('Atrasado'));
    // EspecieSalida no trae rango: solo se muestra el %.
    expect(find.text('Humedad: 49 %'), findsOneWidget);
  });

  testWidgets('al cerrar sesión se borran los datos cargados', (tester) async {
    final app = await montarConApi(tester, ruta: Rutas.perfil);
    expect(app.plantas.plantas, isNotEmpty);

    await tocar(tester, find.byKey(const Key('perfil_cerrar_sesion')));
    await tocar(tester, find.byKey(const Key('confirmar_cerrar_sesion')));

    expect(app.plantas.plantas, isEmpty);
    expect(app.plantas.cargado, isFalse);
  });
}
