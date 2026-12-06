// Criterio de C14: "la app muestra plantas sin conexión".
// Se usa la API falsa (sin red real) y almacenes en memoria que hacen las
// veces del dispositivo; se "reabre" la app creando todo de nuevo.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/repositorio_plantas_api.dart';
import 'package:plantas_app/datos/api/repositorio_sesion_api.dart';
import 'package:plantas_app/datos/local/almacen_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/api_falsa.dart';
import 'apoyo/app_de_prueba.dart';

/// "El dispositivo": lo que sobrevive entre una apertura y otra de la app.
class Dispositivo {
  final cache = AlmacenMemoria();
  final sesion = AlmacenSesionMemoria();
}

typedef Apertura = ({
  ClienteApi cliente,
  ControladorSesion sesion,
  ControladorPlantas plantas,
});

/// Crea todo como lo hace `app.dart` al abrir la app (cliente, repositorios,
/// controladores), usando [dispositivo] para lo guardado.
Apertura abrirApp(ApiFalsa api, Dispositivo dispositivo) {
  final cliente = ClienteApi(urlBase: urlPrueba, cliente: api.cliente);
  final sesion = ControladorSesion(
    RepositorioSesionApi(cliente, almacen: dispositivo.sesion),
  );
  final plantas = ControladorPlantas(
    RepositorioPlantasApi(cliente),
    almacen: dispositivo.cache,
    usuarioActual: () => sesion.correo,
  );
  return (cliente: cliente, sesion: sesion, plantas: plantas);
}

Future<void> mostrar(WidgetTester tester, Apertura app, String ruta) async {
  tester.view.physicalSize = telefono;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  addTearDown(app.sesion.dispose);
  addTearDown(app.plantas.dispose);
  await tester.pumpWidget(
    AppPlantas(
      sesion: app.sesion,
      plantas: app.plantas,
      ubicacionInicial: ruta,
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('reabrir la app SIN conexión muestra las plantas guardadas', (
    tester,
  ) async {
    final api = ApiFalsa();
    final dispositivo = Dispositivo();

    // 1) Primera vez, con red: inicia sesión y carga (y se guarda).
    final primera = abrirApp(api, dispositivo);
    await primera.sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );
    await primera.plantas.cargar();
    expect(primera.plantas.mostrandoGuardados, isFalse);

    // 2) Se cierra la app, se va la red y se vuelve a abrir.
    api.sinRed = true;
    final segunda = abrirApp(api, dispositivo);
    await segunda.sesion.restaurar(); // sesión del dispositivo, sin red
    expect(segunda.sesion.activa, isTrue);
    await mostrar(tester, segunda, Rutas.plantas);

    // Se ven las plantas, con el aviso de que son las guardadas.
    expect(find.text('Pothos de la API'), findsOneWidget);
    expect(find.text('Albahaca de la API'), findsOneWidget);
    expect(find.byKey(const Key('aviso_conexion')), findsOneWidget);
    expect(
      find.textContaining('Sin conexión. Mostrando datos guardados'),
      findsOneWidget,
    );

    // 3) Vuelve la red: "Reintentar" carga de la API y quita el aviso.
    api.sinRed = false;
    await tocar(tester, find.byKey(const Key('aviso_reintentar')));
    expect(find.byKey(const Key('aviso_conexion')), findsNothing);
    expect(find.text('Pothos de la API'), findsOneWidget);
  });

  testWidgets('la sesión restaurada usa el token guardado con la API', (
    tester,
  ) async {
    final api = ApiFalsa();
    final dispositivo = Dispositivo();
    final primera = abrirApp(api, dispositivo);
    await primera.sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );

    // Se reabre CON red: sin volver a escribir la contraseña.
    final segunda = abrirApp(api, dispositivo);
    await segunda.sesion.restaurar();
    expect(segunda.cliente.token, tokenPrueba);
    api.solicitudes.clear();
    await mostrar(tester, segunda, Rutas.plantas);

    expect(find.text('Pothos de la API'), findsOneWidget);
    expect(find.byKey(const Key('aviso_conexion')), findsNothing);
    expect(
      api.solicitudes.every(
        (r) => r.headers['Authorization'] == 'Bearer $tokenPrueba',
      ),
      isTrue,
    );
  });

  testWidgets('cerrar sesión borra la sesión y los datos del dispositivo', (
    tester,
  ) async {
    final api = ApiFalsa();
    final dispositivo = Dispositivo();
    final app = abrirApp(api, dispositivo);
    await app.sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );
    await mostrar(tester, app, Rutas.perfil);
    expect(await dispositivo.cache.leer(), isNotNull);

    await tocar(tester, find.byKey(const Key('perfil_cerrar_sesion')));
    await tocar(tester, find.byKey(const Key('confirmar_cerrar_sesion')));

    expect(await dispositivo.sesion.leer(), isNull);
    expect(await dispositivo.cache.leer(), isNull);

    // Al reabrir, ya no hay sesión: va al login.
    final otra = abrirApp(api, dispositivo);
    await otra.sesion.restaurar();
    expect(otra.sesion.activa, isFalse);
  });

  testWidgets('sin red y sin nada guardado: avisa con "Reintentar"', (
    tester,
  ) async {
    final api = ApiFalsa();
    final dispositivo = Dispositivo();
    final app = abrirApp(api, dispositivo);
    await app.sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );
    api.sinRed = true;
    await mostrar(tester, app, Rutas.plantas);

    expect(find.text(ClienteApi.sinConexion), findsOneWidget);
    expect(find.byKey(const Key('reintentar_carga')), findsOneWidget);
  });
}
