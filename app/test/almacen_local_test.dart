// Pruebas del almacenamiento local (C14): formato guardado, almacenes y la
// lógica de "mostrar lo guardado si no hay conexión" del controlador.
import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/local/almacen_memoria.dart';
import 'package:plantas_app/datos/local/almacen_preferencias.dart';
import 'package:plantas_app/datos/local/almacen_sesion.dart';
import 'package:plantas_app/datos/local/serializacion_local.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/usuario.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Repositorio en memoria al que se le puede "quitar la red".
class RepositorioConFallas extends RepositorioPlantasMemoria {
  ErrorDatos? falla;

  @override
  Future<List<Planta>> listarPlantas() {
    final f = falla;
    return f == null ? super.listarPlantas() : Future.error(f);
  }
}

const sinRed = ErrorDatos('Sin conexión.', temporal: true);
const servidorCaido = ErrorDatos(
  'El servidor tuvo un problema.',
  temporal: true,
);
const sesionVencida = ErrorDatos('Tu sesión expiró.');

Instantanea ejemplo({String usuario = 'chris@ejemplo.com'}) => Instantanea(
  usuario: usuario,
  guardadoEn: DateTime(2026, 12, 5, 20, 15),
  plantas: [
    Planta(
      id: 'p1',
      especieId: 1,
      apodo: 'Pothos guardado',
      tipoEspacio: 'casa',
      ubicacion: 'Sala',
      fechaAdquisicion: DateTime(2025, 3, 14),
      tieneSensorHumedad: true,
      humedadActual: 48.5,
      fechaUltimaLectura: DateTime(2026, 12, 5, 20),
      fechaRegistro: DateTime(2025, 3, 14, 9),
      fechaUltimoRiego: DateTime(2026, 12, 1, 9),
      proximoRiegoServidor: DateTime(2026, 12, 8, 9),
    ),
  ],
  especies: const [
    Especie(id: 1, nombreComun: 'Pothos', frecuenciaRiegoDias: 7),
  ],
  alertas: [
    Alerta(
      id: 'a1',
      plantaId: 'p1',
      tipo: TiposAlerta.riegoPendiente,
      fecha: DateTime(2026, 12, 5, 10),
      mensaje: 'Le toca riego.',
    ),
  ],
);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('Formato guardado (JSON propio de la app)', () {
    test('ida y vuelta sin perder datos', () {
      final original = ejemplo();
      final leida = instantaneaDesdeTexto(instantaneaATexto(original))!;

      expect(leida.usuario, original.usuario);
      expect(leida.guardadoEn, original.guardadoEn);
      final p = leida.plantas.single;
      final o = original.plantas.single;
      expect(p.id, o.id);
      expect(p.apodo, o.apodo);
      expect(p.ubicacion, o.ubicacion);
      expect(p.fechaAdquisicion, o.fechaAdquisicion);
      expect(p.tieneSensorHumedad, isTrue);
      expect(p.humedadActual, 48.5);
      expect(p.fechaUltimaLectura, o.fechaUltimaLectura);
      expect(p.fechaRegistro, o.fechaRegistro);
      expect(p.fechaUltimoRiego, o.fechaUltimoRiego);
      expect(p.proximoRiegoServidor, o.proximoRiegoServidor);
      expect(leida.especies.single.frecuenciaRiegoDias, 7);
      expect(leida.especies.single.tieneRangoHumedad, isFalse);
      expect(leida.alertas.single.mensaje, 'Le toca riego.');
    });

    test('dañado, vacío o de otra versión: se ignora (null)', () {
      expect(instantaneaDesdeTexto(null), isNull);
      expect(instantaneaDesdeTexto(''), isNull);
      expect(instantaneaDesdeTexto('{esto no es json'), isNull);
      expect(instantaneaDesdeTexto('{"version": 1}'), isNull);
      final otraVersion = instantaneaATexto(ejemplo())
          .replaceFirst('"version":$versionCache', '"version":999');
      expect(instantaneaDesdeTexto(otraVersion), isNull);
    });
  });

  group('AlmacenPreferencias (web y escritorio)', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('guarda, lee y borra', () async {
      final almacen = AlmacenPreferencias();
      expect(await almacen.leer(), isNull);

      await almacen.guardar(ejemplo());
      expect((await almacen.leer())!.plantas.single.apodo, 'Pothos guardado');

      await almacen.borrar();
      expect(await almacen.leer(), isNull);
    });

    test('lo dañado en el dispositivo se ignora', () async {
      SharedPreferences.setMockInitialValues({
        AlmacenPreferencias.clave: '{roto',
      });
      expect(await AlmacenPreferencias().leer(), isNull);
    });
  });

  group('AlmacenSesionPreferencias', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('guarda token y usuario, nunca la contraseña', () async {
      final almacen = AlmacenSesionPreferencias();
      await almacen.guardar(
        const SesionGuardada(
          token: 'jwt-de-prueba',
          usuario: Usuario(correo: 'chris@ejemplo.com', nombre: 'Chris'),
        ),
      );

      final leida = (await almacen.leer())!;
      expect(leida.token, 'jwt-de-prueba');
      expect(leida.usuario.correo, 'chris@ejemplo.com');

      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getKeys(), {
        AlmacenSesionPreferencias.claveToken,
        AlmacenSesionPreferencias.claveUsuario,
      });

      await almacen.borrar();
      expect(await almacen.leer(), isNull);
      expect(prefs.getKeys(), isEmpty);
    });
  });

  group('ControladorPlantas con datos guardados', () {
    late RepositorioConFallas repo;
    late AlmacenMemoria almacen;
    String? usuario = 'chris@ejemplo.com';

    ControladorPlantas crear() => ControladorPlantas(
      repo,
      almacen: almacen,
      usuarioActual: () => usuario,
    );

    setUp(() {
      repo = RepositorioConFallas();
      almacen = AlmacenMemoria();
      usuario = 'chris@ejemplo.com';
    });

    test('con red: muestra lo de la API y lo guarda', () async {
      final c = crear();
      await c.cargar();

      expect(c.mostrandoGuardados, isFalse);
      final guardada = (await almacen.leer())!;
      expect(guardada.usuario, 'chris@ejemplo.com');
      expect(guardada.plantas, hasLength(3));
    });

    test('sin red: muestra lo guardado y avisa', () async {
      await crear().cargar(); // primera vez, con red

      repo.falla = sinRed;
      final c = crear(); // "se reabre la app" sin red
      await c.cargar();

      expect(c.cargado, isTrue);
      expect(c.plantas, hasLength(3));
      expect(c.mostrandoGuardados, isTrue);
      expect(c.guardadoEn, isNotNull);
      expect(c.error, isNull);
    });

    test('servidor caído (5xx) también usa lo guardado', () async {
      await crear().cargar();
      repo.falla = servidorCaido;
      final c = crear();
      await c.cargar();
      expect(c.mostrandoGuardados, isTrue);
    });

    test('sin red y sin nada guardado: muestra el error', () async {
      repo.falla = sinRed;
      final c = crear();
      await c.cargar();

      expect(c.cargado, isFalse);
      expect(c.error, 'Sin conexión.');
    });

    test('un error que no es temporal (401) NO usa lo guardado', () async {
      await crear().cargar();
      repo.falla = sesionVencida;
      final c = crear();
      await c.cargar();

      expect(c.mostrandoGuardados, isFalse);
      expect(c.cargado, isFalse);
      expect(c.error, 'Tu sesión expiró.');
    });

    test('nunca muestra lo guardado de otra persona', () async {
      await crear().cargar(); // guardado de chris
      usuario = 'otra@ejemplo.com';
      repo.falla = sinRed;
      final c = crear();
      await c.cargar();

      expect(c.cargado, isFalse);
      expect(c.plantas, isEmpty);
    });

    test('al volver la red, deja de mostrar lo guardado', () async {
      await crear().cargar();
      repo.falla = sinRed;
      final c = crear();
      await c.cargar();
      expect(c.mostrandoGuardados, isTrue);

      repo.falla = null;
      await c.cargar();
      expect(c.mostrandoGuardados, isFalse);
      expect(c.guardadoEn, isNull);
    });

    test('limpiar (cerrar sesión) borra lo guardado', () async {
      final c = crear();
      await c.cargar();
      c.limpiar();
      await Future<void>.delayed(Duration.zero);
      expect(await almacen.leer(), isNull);
    });
  });
}
