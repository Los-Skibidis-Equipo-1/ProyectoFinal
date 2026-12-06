import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/datos/repositorio_sesion.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/dominio/usuario.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Repositorio falso que siempre falla, como si no hubiera red.
///
/// Existe gracias a la interfaz: el controlador no sabe ni le importa qué
/// implementación recibe. Esta es la prueba de que el acceso a datos quedó
/// detrás de una interfaz.
class RepositorioPlantasSinRed implements RepositorioPlantas {
  static const _error = ErrorDatos('Sin conexión con el servidor.');

  @override
  Future<List<Planta>> listarPlantas() => Future.error(_error);
  @override
  Future<List<Especie>> listarEspecies() => Future.error(_error);
  @override
  Future<List<Alerta>> listarAlertas() => Future.error(_error);
  @override
  Future<Planta> agregarPlanta(NuevaPlanta datos) => Future.error(_error);
  @override
  Future<void> atenderAlerta(String alertaId) => Future.error(_error);
  @override
  Future<Riego> registrarRiego(String plantaId, NuevoRiego datos) =>
      Future.error(_error);
}

class RepositorioSesionSinRed implements RepositorioSesion {
  static const _error = ErrorDatos('Sin conexión con el servidor.');

  @override
  Future<Usuario> iniciarSesion({
    required String correo,
    required String password,
  }) => Future.error(_error);
  @override
  Future<void> registrar(NuevoUsuario datos) => Future.error(_error);
  @override
  Future<void> cerrarSesion() => Future.error(_error);
  @override
  Future<Usuario?> restaurarSesion() async => null;
}

/// Inicia sesión bien, pero falla al cerrarla (se cayó la red a la mitad).
class RepositorioSesionCierreFalla extends RepositorioSesionMemoria {
  @override
  Future<void> cerrarSesion() =>
      Future.error(const ErrorDatos('Sin conexión con el servidor.'));
}

void main() {
  group('ControladorPlantas', () {
    test('cargar trae plantas, especies y alertas y avisa', () async {
      final c = ControladorPlantas(RepositorioPlantasMemoria());
      var avisos = 0;
      c.addListener(() => avisos++);

      expect(c.cargado, isFalse);
      await c.cargar();

      expect(c.cargado, isTrue);
      expect(c.cargando, isFalse);
      expect(c.error, isNull);
      expect(c.plantas, hasLength(3));
      expect(c.especies, isNotEmpty);
      expect(c.alertasPendientes, 3);
      expect(avisos, 2); // al empezar a cargar y al terminar
    });

    test('agregar devuelve Exito y la planta aparece en la lista', () async {
      final c = ControladorPlantas(RepositorioPlantasMemoria());
      await c.cargar();

      final resultado = await c.agregar(
        const NuevaPlanta(especieId: 4, apodo: 'Sábila', tipoEspacio: 'casa'),
      );

      expect(resultado, isA<Exito<Planta>>());
      expect(c.plantas.map((p) => p.apodo), contains('Sábila'));
    });

    test('atender una alerta baja las pendientes', () async {
      final c = ControladorPlantas(RepositorioPlantasMemoria());
      await c.cargar();

      final resultado = await c.atenderAlerta('alerta-1');

      expect(resultado, isA<Exito<void>>());
      expect(c.alertasPendientes, 2);
      expect(c.alertasDe(FiltroAlertas.atendidas), hasLength(2));
    });

    test('sin red: la carga guarda el error y no truena', () async {
      final c = ControladorPlantas(RepositorioPlantasSinRed());

      await c.cargar();

      expect(c.cargado, isFalse);
      expect(c.error, 'Sin conexión con el servidor.');
    });

    test('sin red: agregar y atender devuelven Fallo', () async {
      final c = ControladorPlantas(RepositorioPlantasSinRed());

      final agregar = await c.agregar(
        const NuevaPlanta(especieId: 1, apodo: 'X', tipoEspacio: 'casa'),
      );
      final atender = await c.atenderAlerta('alerta-1');

      expect(agregar, isA<Fallo<Planta>>());
      expect((agregar as Fallo).mensaje, 'Sin conexión con el servidor.');
      expect(atender, isA<Fallo<void>>());
    });

    test('no avisa después de desecharse', () async {
      final c = ControladorPlantas(RepositorioPlantasMemoria());
      final carga = c.cargar();
      c.dispose();
      // Si avisara después de dispose, Flutter lanzaría un error aquí.
      await carga;
    });
  });

  group('ControladorSesion', () {
    test('iniciar y cerrar sesión', () async {
      final c = ControladorSesion(RepositorioSesionMemoria());

      final resultado = await c.iniciarSesion(
        correo: 'Chris@Ejemplo.com',
        password: 'clave-segura-123',
      );

      expect(resultado, isA<Exito<Usuario>>());
      expect(c.activa, isTrue);
      expect(c.correo, 'chris@ejemplo.com');
      expect(c.ocupado, isFalse);

      await c.cerrarSesion();
      expect(c.activa, isFalse);
      expect(c.correo, isNull);
    });

    test(
      'sin red: iniciar sesión devuelve Fallo y no abre la sesión',
      () async {
        final c = ControladorSesion(RepositorioSesionSinRed());

        final resultado = await c.iniciarSesion(
          correo: 'a@b.com',
          password: 'x',
        );

        expect(resultado, isA<Fallo<Usuario>>());
        expect(c.activa, isFalse);
        expect(c.ocupado, isFalse);
      },
    );

    test(
      'si falla el servidor al cerrar, la sesión local se borra igual',
      () async {
        final c = ControladorSesion(RepositorioSesionCierreFalla());
        await c.iniciarSesion(correo: 'a@b.com', password: 'x');
        expect(c.activa, isTrue);

        await c.cerrarSesion();

        expect(c.activa, isFalse);
      },
    );
  });
}
