// Apoyo compartido por las pruebas de pantallas. No termina en `_test`, así
// que `flutter test` no lo corre solo: lo importan las pruebas.
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/app.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Tamaños de pantalla de los criterios de diseño adaptativo.
const telefono = Size(360, 800);
const tableta = Size(800, 1000);
const escritorio = Size(1280, 800);

/// Lo que devuelve [montarApp], para revisar el estado desde la prueba.
typedef AppMontada = ({ControladorSesion sesion, ControladorPlantas plantas});

/// Abre la app con sesión iniciada en [ruta], con el tamaño [tamano].
///
/// [repositorio] permite usar uno falso (que falla, vacío...). Por defecto es
/// el repositorio en memoria con los datos de ejemplo.
Future<AppMontada> montarApp(
  WidgetTester tester, {
  required String ruta,
  Size tamano = telefono,
  RepositorioPlantas? repositorio,
}) async {
  tester.view.physicalSize = tamano;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);

  final sesion = ControladorSesion(RepositorioSesionMemoria());
  await sesion.iniciarSesion(
    correo: 'chris@ejemplo.com',
    password: 'clave-segura-123',
  );
  final plantas = ControladorPlantas(
    repositorio ?? RepositorioPlantasMemoria(),
  );
  await plantas.cargar();
  addTearDown(sesion.dispose);
  addTearDown(plantas.dispose);

  await tester.pumpWidget(
    AppPlantas(sesion: sesion, plantas: plantas, ubicacionInicial: ruta),
  );
  await tester.pumpAndSettle();
  return (sesion: sesion, plantas: plantas);
}

/// Hace visible el widget, lo toca y espera a que terminen las animaciones.
Future<void> tocar(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// Escribe en el campo con la llave [clave].
Future<void> escribir(WidgetTester tester, String clave, String texto) async {
  final campo = find.byKey(Key(clave));
  await tester.ensureVisible(campo);
  await tester.enterText(campo, texto);
  await tester.pumpAndSettle();
}

/// Elige [opcion] en el menú desplegable con la llave [clave].
Future<void> elegir(WidgetTester tester, String clave, String opcion) async {
  await tocar(tester, find.byKey(Key(clave)));
  await tocar(tester, find.text(opcion).last);
}

/// Deja que desaparezcan los avisos (SnackBar) antes de terminar la prueba.
Future<void> esperarAvisos(WidgetTester tester) async {
  await tester.pump(const Duration(seconds: 5));
  await tester.pumpAndSettle();
}

/// Repositorio en memoria que lee bien, pero falla al GUARDAR (plantas y
/// riegos), como si la red se cayera justo al enviar.
class RepositorioQueFallaAlGuardar extends RepositorioPlantasMemoria {
  static const error = ErrorDatos('Sin conexión con el servidor.');

  @override
  Future<Planta> agregarPlanta(NuevaPlanta datos) => Future.error(error);

  @override
  Future<Riego> registrarRiego(String plantaId, NuevoRiego datos) =>
      Future.error(error);
}
