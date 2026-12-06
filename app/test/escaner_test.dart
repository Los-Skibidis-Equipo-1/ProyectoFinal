// Pruebas de C15: escanear etiquetas QR con permisos y comportamiento
// alternativo. Criterio de la issue: "negar el permiso no rompe la app".
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/dominio/etiqueta.dart';
import 'package:plantas_app/ui/escaner/escaner_camara.dart';
import 'package:plantas_app/ui/escaner/pantalla_escanear.dart';
import 'package:plantas_app/ui/rutas.dart';

import 'apoyo/app_de_prueba.dart';

/// Escáner falso: en vez de abrir la cámara, en cuanto aparece simula que
/// leyó [detecta] o que falló con [falla].
class EscanerFalso extends StatefulWidget {
  const EscanerFalso({
    super.key,
    required this.alDetectar,
    required this.alFallar,
    this.detecta,
    this.falla,
  });

  final ValueChanged<String> alDetectar;
  final ValueChanged<ProblemaCamara> alFallar;
  final String? detecta;
  final ProblemaCamara? falla;

  @override
  State<EscanerFalso> createState() => _EscanerFalsoState();
}

class _EscanerFalsoState extends State<EscanerFalso> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final falla = widget.falla;
      final detecta = widget.detecta;
      if (falla != null) {
        widget.alFallar(falla);
      } else if (detecta != null) {
        widget.alDetectar(detecta);
      }
    });
  }

  @override
  Widget build(BuildContext context) =>
      const ColoredBox(key: Key('camara_falsa'), color: Colors.black);
}

/// Cambia el escáner de la app por uno falso solo durante esta prueba.
void usarEscanerFalso({String? detecta, ProblemaCamara? falla}) {
  final original = constructorEscaner;
  addTearDown(() => constructorEscaner = original);
  constructorEscaner = ({required alDetectar, required alFallar}) =>
      EscanerFalso(
        alDetectar: alDetectar,
        alFallar: alFallar,
        detecta: detecta,
        falla: falla,
      );
}

String textoDe(WidgetTester tester, String clave) =>
    tester.widget<Text>(find.byKey(Key(clave))).data!;

void main() {
  group('Etiqueta (dominio): el QR es entrada no confiable', () {
    test('código de una planta y de vuelta', () {
      expect(codigoDeEtiqueta('ejemplo-1'), 'skibidis-planta:ejemplo-1');
      expect(plantaIdDeEtiqueta('skibidis-planta:ejemplo-1'), 'ejemplo-1');
      expect(
        plantaIdDeEtiqueta(
          '  skibidis-planta:11111111-1111-1111-1111-111111111111 ',
        ),
        '11111111-1111-1111-1111-111111111111',
      );
    });

    test('rechaza URLs, otros formatos e inyecciones', () {
      for (final malo in [
        'https://malo.example/robar',
        'javascript:alert(1)',
        'skibidis-planta:',
        'skibidis-planta:../../admin',
        "skibidis-planta:1' OR '1'='1",
        'skibidis-planta:${'a' * 200}',
        'ejemplo-1', // sin prefijo, desde un QR
        '',
      ]) {
        expect(plantaIdDeEtiqueta(malo), isNull, reason: malo);
      }
    });

    test('a mano se acepta también solo el id', () {
      expect(
        plantaIdDeEtiqueta('ejemplo-1', permitirSoloId: true),
        'ejemplo-1',
      );
      expect(plantaIdDeEtiqueta('hola mundo', permitirSoloId: true), isNull);
      expect(validarCodigoEtiqueta(''), 'Escribe el código de la etiqueta.');
      expect(
        validarCodigoEtiqueta('hola mundo'),
        'Ese código no es una etiqueta de planta.',
      );
      expect(validarCodigoEtiqueta('ejemplo-1'), isNull);
    });
  });

  group('Permisos (Android y web)', () {
    testWidgets('negar el permiso NO rompe la app: cambia a escribir', (
      tester,
    ) async {
      usarEscanerFalso(falla: ProblemaCamara.permisoDenegado);
      await montarApp(tester, ruta: Rutas.escanear);

      // Explica qué pasó y cómo dar el permiso, y ofrece la alternativa.
      expect(textoDe(tester, 'escanear_motivo'), contains('No diste permiso'));
      expect(textoDe(tester, 'escanear_motivo'), contains('Ajustes'));
      expect(find.byKey(const Key('escanear_codigo')), findsOneWidget);
      expect(tester.takeException(), isNull);

      // Y la app sigue funcionando: el código a mano abre la planta.
      await escribir(tester, 'escanear_codigo', 'skibidis-planta:ejemplo-1');
      await tocar(tester, find.byKey(const Key('escanear_buscar')));
      expect(find.text('Pothos de la sala'), findsOneWidget);
      expect(find.text('Datos'), findsOneWidget);
      expect(find.byType(NavigationBar), findsOneWidget);
    });

    testWidgets('después de dar el permiso, se puede volver a la cámara', (
      tester,
    ) async {
      usarEscanerFalso(falla: ProblemaCamara.permisoDenegado);
      await montarApp(tester, ruta: Rutas.escanear);
      expect(find.byKey(const Key('escanear_codigo')), findsOneWidget);

      // El usuario da el permiso en Ajustes y regresa: ahora sí lee el QR.
      usarEscanerFalso(detecta: 'skibidis-planta:ejemplo-2');
      await tocar(tester, find.byKey(const Key('escanear_camara')));

      expect(find.text('Monstera del estudio'), findsOneWidget);
    });

    testWidgets('sin cámara disponible: avisa y ofrece escribir', (
      tester,
    ) async {
      usarEscanerFalso(falla: ProblemaCamara.noDisponible);
      await montarApp(tester, ruta: Rutas.escanear);

      expect(
        textoDe(tester, 'escanear_motivo'),
        contains('no tiene una cámara disponible'),
      );
      expect(find.byKey(const Key('escanear_codigo')), findsOneWidget);
    });
  });

  group('Lectura del QR', () {
    testWidgets('un QR válido abre su planta', (tester) async {
      usarEscanerFalso(detecta: 'skibidis-planta:ejemplo-2');
      await montarApp(tester, ruta: Rutas.escanear);

      expect(find.text('Monstera del estudio'), findsOneWidget);
    });

    testWidgets('un QR con una URL se rechaza y no se abre nada', (
      tester,
    ) async {
      usarEscanerFalso(detecta: 'https://malo.example/robar');
      await montarApp(tester, ruta: Rutas.escanear);

      expect(
        textoDe(tester, 'escanear_mensaje'),
        'Ese código no es una etiqueta de planta.',
      );
      expect(find.byKey(const Key('camara_falsa')), findsOneWidget);
    });

    testWidgets('el QR de una planta ajena no se abre', (tester) async {
      usarEscanerFalso(detecta: 'skibidis-planta:planta-de-otra-persona');
      await montarApp(tester, ruta: Rutas.escanear);

      expect(
        textoDe(tester, 'escanear_mensaje'),
        'No encontramos esa planta entre las tuyas.',
      );
    });

    testWidgets('a mano: un texto inválido muestra su error', (tester) async {
      usarEscanerFalso(); // la cámara "abre" y no lee nada
      await montarApp(tester, ruta: Rutas.escanear);

      await tocar(tester, find.byKey(const Key('escanear_manual')));
      await escribir(tester, 'escanear_codigo', 'hola mundo');
      await tocar(tester, find.byKey(const Key('escanear_buscar')));

      expect(
        find.text('Ese código no es una etiqueta de planta.'),
        findsOneWidget,
      );
      expect(find.byKey(const Key('escanear_codigo')), findsOneWidget);
    });
  });

  group('Escritorio: comportamiento alternativo', () {
    testWidgets('en Windows no se usa la cámara: se escribe el código', (
      tester,
    ) async {
      var seAbrioLaCamara = false;
      final original = constructorEscaner;
      addTearDown(() => constructorEscaner = original);
      constructorEscaner = ({required alDetectar, required alFallar}) {
        seAbrioLaCamara = true;
        return const SizedBox();
      };

      debugDefaultTargetPlatformOverride = TargetPlatform.windows;
      try {
        await montarApp(tester, ruta: Rutas.escanear);

        expect(seAbrioLaCamara, isFalse);
        expect(textoDe(tester, 'escanear_motivo'), contains('En escritorio'));
        expect(find.byKey(const Key('escanear_camara')), findsNothing);

        await escribir(tester, 'escanear_codigo', 'ejemplo-3');
        await tocar(tester, find.byKey(const Key('escanear_buscar')));
        expect(find.text('Albahaca del patio'), findsOneWidget);
      } finally {
        debugDefaultTargetPlatformOverride = null;
      }
    });
  });

  group('Etiqueta en el detalle y acceso desde la lista', () {
    testWidgets('el detalle muestra el QR y su código en texto', (
      tester,
    ) async {
      await montarApp(tester, ruta: Rutas.detallePlanta('ejemplo-1'));

      await tocar(tester, find.byKey(const Key('detalle_etiqueta')));

      expect(find.byKey(const Key('etiqueta_qr')), findsOneWidget);
      expect(find.text('skibidis-planta:ejemplo-1'), findsOneWidget);
    });

    testWidgets('el botón de la lista abre el escáner', (tester) async {
      usarEscanerFalso();
      await montarApp(tester, ruta: Rutas.plantas);

      await tocar(tester, find.byKey(const Key('plantas_escanear')));

      expect(find.byKey(const Key('camara_falsa')), findsOneWidget);
    });
  });

  group('Sin desbordes a 360, 800 y 1280 px', () {
    for (final (nombre, tamano) in [
      ('teléfono', telefono),
      ('tableta', tableta),
      ('escritorio', escritorio),
    ]) {
      testWidgets('$nombre: permiso negado', (tester) async {
        usarEscanerFalso(falla: ProblemaCamara.permisoDenegado);
        await montarApp(tester, ruta: Rutas.escanear, tamano: tamano);
        expect(tester.takeException(), isNull);
      });

      testWidgets('$nombre: etiqueta QR', (tester) async {
        await montarApp(
          tester,
          ruta: Rutas.detallePlanta('ejemplo-1'),
          tamano: tamano,
        );
        await tocar(tester, find.byKey(const Key('detalle_etiqueta')));
        expect(tester.takeException(), isNull);
      });
    }
  });
}
