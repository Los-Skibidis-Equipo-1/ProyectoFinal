import 'package:flutter_test/flutter_test.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/usuario.dart';

/// Pruebas de la capa de datos: las implementaciones en memoria cumplen lo
/// que promete su interfaz.
void main() {
  group('RepositorioPlantasMemoria', () {
    test('los ejemplos cubren los tres estados del sensor', () async {
      final plantas = await RepositorioPlantasMemoria().listarPlantas();
      final estados = plantas.map((p) => p.estadoSensor(DateTime.now()));
      expect(estados.toSet(), EstadoSensor.values.toSet());
    });

    test('agregar devuelve la planta con id y sin sensor', () async {
      final repo = RepositorioPlantasMemoria(conEjemplos: false);

      final planta = await repo.agregarPlanta(
        const NuevaPlanta(especieId: 4, apodo: 'Sábila', tipoEspacio: 'patio'),
      );

      expect(planta.id, isNotEmpty);
      expect(planta.tieneSensorHumedad, isFalse);
      expect(await repo.listarPlantas(), hasLength(1));
    });

    test('las alertas de ejemplo respetan los sensores opcionales', () async {
      final repo = RepositorioPlantasMemoria();
      final plantas = {for (final p in await repo.listarPlantas()) p.id: p};

      for (final alerta in await repo.listarAlertas()) {
        if (TiposAlerta.requiereSensor(alerta.tipo)) {
          expect(
            plantas[alerta.plantaId]!.tieneSensorHumedad,
            isTrue,
            reason: alerta.id,
          );
        }
      }
    });

    test('las alertas van de la más reciente a la más vieja', () async {
      final alertas = await RepositorioPlantasMemoria().listarAlertas();
      for (var i = 1; i < alertas.length; i++) {
        expect(alertas[i - 1].fecha.isAfter(alertas[i].fecha), isTrue);
      }
    });

    test('atender una alerta que no existe lanza ErrorDatos', () {
      expect(
        RepositorioPlantasMemoria().atenderAlerta('no-existe'),
        throwsA(isA<ErrorDatos>()),
      );
    });
  });

  group('RepositorioSesionMemoria', () {
    const cuenta = NuevoUsuario(
      nombre: 'Chris',
      apellidos: 'Jáuregui Rangel',
      correo: 'Chris@Ejemplo.com ',
      password: 'clave-segura-123',
      estadoId: 1,
    );

    test('normaliza el correo al iniciar sesión', () async {
      final usuario = await RepositorioSesionMemoria().iniciarSesion(
        correo: '  CHRIS@ejemplo.com',
        password: 'lo-que-sea',
      );
      expect(usuario.correo, 'chris@ejemplo.com');
    });

    test('registrar el mismo correo dos veces falla', () async {
      final repo = RepositorioSesionMemoria();
      await repo.registrar(cuenta);
      expect(repo.registrar(cuenta), throwsA(isA<ErrorDatos>()));
    });

    test('una cuenta registrada necesita su contraseña', () async {
      final repo = RepositorioSesionMemoria();
      await repo.registrar(cuenta);

      expect(
        repo.iniciarSesion(correo: 'chris@ejemplo.com', password: 'otra'),
        throwsA(isA<ErrorDatos>()),
      );
      final usuario = await repo.iniciarSesion(
        correo: 'chris@ejemplo.com',
        password: 'clave-segura-123',
      );
      expect(usuario.nombre, 'Chris');
    });
  });
}
