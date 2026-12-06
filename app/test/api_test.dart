// Pruebas de la conexión con la API (C13): cliente HTTP, JSON y errores.
// No se conectan a nada: usan MockClient con la API falsa de test/apoyo.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:plantas_app/config.dart';
import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/convertidores.dart';
import 'package:plantas_app/datos/api/repositorio_plantas_api.dart';
import 'package:plantas_app/datos/api/repositorio_sesion_api.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/dominio/usuario.dart';

import 'apoyo/api_falsa.dart';

/// Cliente que siempre responde [respuesta].
ClienteApi clienteQueResponde(
  http.Response respuesta, {
  String? token,
  void Function(http.Request)? alRecibir,
}) => ClienteApi(
  urlBase: urlPrueba,
  cliente: MockClient((r) async {
    alRecibir?.call(r);
    return respuesta;
  }),
)..token = token;

Matcher errorCon(String mensaje) =>
    throwsA(isA<ErrorDatos>().having((e) => e.mensaje, 'mensaje', mensaje));

void main() {
  test('sin configuración, la app usa el modo demo (memoria)', () {
    // Las pruebas y el CI corren sin --dart-define-from-file.
    expect(Config.apiUrl, isEmpty);
    expect(Config.usaApi, isFalse);
  });

  group('ClienteApi', () {
    test('manda JSON, el token y arma la URL sin doble /', () async {
      late http.Request recibida;
      final api = ClienteApi(
        urlBase: '$urlPrueba/',
        cliente: MockClient((r) async {
          recibida = r;
          return respuestaJson({'ok': true});
        }),
      )..token = 'abc';

      await api.post('/plantas', {'apodo': 'Sábila'});

      expect(recibida.url.toString(), '$urlPrueba/plantas');
      expect(recibida.headers['Authorization'], 'Bearer abc');
      expect(recibida.headers['Content-Type'], contains('application/json'));
      expect(jsonDecode(recibida.body), {'apodo': 'Sábila'});
    });

    test('sin token no manda Authorization', () async {
      late http.Request recibida;
      final api = clienteQueResponde(
        respuestaJson({}),
        alRecibir: (r) => recibida = r,
      );
      await api.get('/salud');
      expect(recibida.headers.containsKey('Authorization'), isFalse);
    });

    test('lee acentos aunque la respuesta no diga charset', () async {
      final api = clienteQueResponde(
        respuestaJson({'apodo': 'Albahaca jardín'}),
      );
      expect(await api.get('/x'), {'apodo': 'Albahaca jardín'});
    });

    test('sin red: mensaje de conexión', () {
      final api = ClienteApi(
        urlBase: urlPrueba,
        cliente: MockClient((_) async => throw http.ClientException('sin red')),
      );
      expect(api.get('/plantas'), errorCon(ClienteApi.sinConexion));
    });

    test('tiempo agotado: mensaje de espera', () {
      final api = ClienteApi(
        urlBase: urlPrueba,
        tiempoLimite: const Duration(milliseconds: 50),
        cliente: MockClient((_) async {
          await Future<void>.delayed(const Duration(milliseconds: 300));
          return respuestaJson([]);
        }),
      );
      expect(api.get('/plantas'), errorCon(ClienteApi.tiempoAgotado));
    });

    test('401 con token: la sesión expiró', () {
      final api = clienteQueResponde(
        respuestaJson({'detalle': 'Token inválido.'}, 401),
        token: 'viejo',
      );
      expect(api.get('/plantas'), errorCon(ClienteApi.sesionVencida));
    });

    test('401 sin token (login): usa el detalle de la API', () {
      final api = clienteQueResponde(
        respuestaJson({'detalle': 'Correo o contraseña incorrectos.'}, 401),
      );
      expect(
        api.post('/sesion', {}),
        errorCon('Correo o contraseña incorrectos.'),
      );
    });

    test('409 y 422: usa el detalle de la API', () {
      expect(
        clienteQueResponde(
          respuestaJson({
            'detalle': 'Ya existe una cuenta con ese correo.',
          }, 409),
        ).post('/registro', {}),
        errorCon('Ya existe una cuenta con ese correo.'),
      );
      expect(
        clienteQueResponde(
          respuestaJson({
            'detalle': 'Datos inválidos.',
            'errores': [
              {'campo': 'apodo', 'tipo': 'string_too_long'},
            ],
          }, 422),
        ).post('/plantas', {}),
        errorCon('Datos inválidos.'),
      );
    });

    test(
      '5xx: mensaje genérico del servidor (no muestra detalles internos)',
      () {
        final api = clienteQueResponde(
          respuestaJson({'detalle': 'psycopg.OperationalError: ...'}, 500),
        );
        expect(api.get('/plantas'), errorCon(ClienteApi.errorServidor));
      },
    );

    test('JSON inválido: respuesta inesperada', () {
      final api = clienteQueResponde(http.Response('<html>502</html>', 200));
      expect(api.get('/plantas'), errorCon(ClienteApi.respuestaInvalida));
    });

    test('error sin JSON: mensaje con el código', () {
      final api = clienteQueResponde(http.Response('Not Found', 404));
      expect(
        api.get('/x'),
        errorCon('No se pudo completar la operación (error 404).'),
      );
    });
  });

  group('Convertidores (JSON de la API ↔ dominio)', () {
    test('PlantaSalida → Planta', () {
      final api = ApiFalsa();
      final planta = plantaDesdeJson(
        api.plantas.first,
        ultimoRiego: DateTime.utc(2026, 12, 1),
      );
      expect(planta.id, '11111111-1111-1111-1111-111111111111');
      expect(planta.apodo, 'Pothos de la API');
      expect(planta.tipoEspacio, 'casa');
      expect(planta.ubicacion, 'Junto a la ventana');
      expect(planta.fechaAdquisicion, DateTime(2025, 3, 14));
      expect(planta.tieneSensorHumedad, isTrue);
      expect(planta.humedadActual, 48.5);
      expect(planta.fechaUltimoRiego, DateTime.utc(2026, 12, 1));
    });

    test('campos opcionales en null', () {
      final planta = plantaDesdeJson(ApiFalsa().plantas.last);
      expect(planta.ubicacion, isNull);
      expect(planta.tieneSensorHumedad, isFalse);
      expect(planta.humedadActual, isNull);
    });

    test('falta un campo obligatorio: ErrorDatos', () {
      expect(
        () => plantaDesdeJson({'planta_id': 'x', 'apodo': 'A'}),
        throwsA(isA<ErrorDatos>()),
      );
    });

    test('EspecieSalida sin rango de humedad y sin id', () {
      final especie = especieDesdeJson(ApiFalsa().especies.first)!;
      expect(especie.frecuenciaRiegoDias, 7);
      expect(especie.tieneRangoHumedad, isFalse);
      expect(especie.hidratacion(50), isNull);
      expect(
        especieDesdeJson({'especie_id': null, 'nombre_comun': 'X'}),
        isNull,
      );
    });

    test('AlertaSalida: estado pendiente o atendida', () {
      final alerta = alertaDesdeJson(ApiFalsa().alertas.first);
      expect(alerta.tipo, 'riego_pendiente');
      expect(alerta.atendida, isFalse);
      expect(
        alertaDesdeJson({...ApiFalsa().alertas.first, 'estado': 'atendida'})
            .atendida,
        isTrue,
      );
    });

    test('último riego: el más reciente de tipo riego', () {
      final ultimo = ultimoRiegoDe(
        ApiFalsa().cuidados['11111111-1111-1111-1111-111111111111']!,
      );
      // La poda del 4 no cuenta; el riego más nuevo es el del 1.
      expect(ultimo, DateTime.utc(2026, 12, 1, 9).toLocal());
      expect(ultimoRiegoDe([]), isNull);
    });

    test('NuevaPlanta → PlantaEntrada (fecha solo con día)', () {
      expect(
        plantaAJson(
          NuevaPlanta(
            especieId: 1,
            apodo: 'Sábila',
            tipoEspacio: 'oficina',
            fechaAdquisicion: DateTime(2025, 3, 4, 15, 30),
          ),
        ),
        {
          'especie_id': 1,
          'apodo': 'Sábila',
          'tipo_espacio': 'oficina',
          'ubicacion_descripcion': null,
          'fecha_adquisicion': '2025-03-04',
        },
      );
    });

    test('NuevoRiego → CuidadoEntrada (fecha en UTC con Z)', () {
      final json = riegoAJson(
        NuevoRiego(fecha: DateTime.utc(2026, 12, 5, 18), cantidadMl: 250),
      );
      expect(json['tipo'], 'riego');
      expect(json['cantidad_ml'], 250);
      expect(json['fecha_hora'], '2026-12-05T18:00:00.000Z');
    });
  });

  group('Repositorios de la API', () {
    late ApiFalsa falsa;
    late ClienteApi cliente;
    late RepositorioSesionApi sesion;
    late RepositorioPlantasApi plantas;

    setUp(() {
      falsa = ApiFalsa();
      cliente = ClienteApi(urlBase: urlPrueba, cliente: falsa.cliente);
      sesion = RepositorioSesionApi(cliente);
      plantas = RepositorioPlantasApi(cliente);
    });

    Future<void> entrar() => sesion.iniciarSesion(
      correo: 'chris@ejemplo.com',
      password: passwordPrueba,
    );

    test('iniciar sesión guarda el token y devuelve el usuario', () async {
      final usuario = await sesion.iniciarSesion(
        correo: 'chris@ejemplo.com',
        password: passwordPrueba,
      );
      expect(usuario.correo, 'chris@ejemplo.com');
      expect(usuario.nombre, 'Chris');
      expect(cliente.token, tokenPrueba);
    });

    test('contraseña incorrecta: mensaje de la API y sin token', () async {
      await expectLater(
        sesion.iniciarSesion(correo: 'chris@ejemplo.com', password: 'mala'),
        errorCon('Correo o contraseña incorrectos.'),
      );
      expect(cliente.token, isNull);
    });

    test('registro repetido: mensaje del 409', () {
      expect(
        sesion.registrar(
          const NuevoUsuario(
            nombre: 'Chris',
            apellidos: 'Jáuregui Rangel',
            correo: 'chris@ejemplo.com',
            password: passwordPrueba,
            estadoId: 1,
          ),
        ),
        errorCon('Ya existe una cuenta con ese correo.'),
      );
    });

    test('listar plantas trae próximo y último riego de cada una', () async {
      await entrar();

      final lista = await plantas.listarPlantas();

      expect(lista.map((p) => p.apodo), [
        'Pothos de la API',
        'Albahaca de la API',
      ]);
      final pothos = lista.first;
      expect(pothos.proximoRiegoServidor, DateTime.utc(2026).toLocal());
      expect(pothos.fechaUltimoRiego, DateTime.utc(2026, 12, 1, 9).toLocal());
      expect(lista.last.fechaUltimoRiego, isNull);
    });

    test('registrar riego manda CuidadoEntrada y atiende la alerta', () async {
      await entrar();
      const id = '33333333-3333-3333-3333-333333333333';

      final riego = await plantas.registrarRiego(
        id,
        NuevoRiego(fecha: DateTime.now(), cantidadMl: 300),
      );

      expect(riego.plantaId, id);
      final enviado = falsa.solicitudes.last;
      expect(enviado.url.path, '/api/plantas/$id/cuidados');
      expect(jsonDecode(enviado.body), containsPair('tipo', 'riego'));
      final alertas = await plantas.listarAlertas();
      expect(alertas.single.atendida, isTrue);
    });

    test('atender alerta usa POST /alertas/{id}/atender', () async {
      await entrar();
      await plantas.atenderAlerta('aaaaaaaa-0000-0000-0000-000000000001');
      expect(falsa.solicitudes.last.method, 'POST');
      expect(
        falsa.solicitudes.last.url.path,
        '/api/alertas/aaaaaaaa-0000-0000-0000-000000000001/atender',
      );
    });

    test('cerrar sesión olvida el token', () async {
      await entrar();
      await sesion.cerrarSesion();

      expect(cliente.token, isNull);
      await expectLater(plantas.listarPlantas(), errorCon('Falta el token.'));
    });

    test(
      'sin red en medio de la carga: ErrorDatos, no otra excepción',
      () async {
        await entrar();
        falsa.sinRed = true;
        await expectLater(
          plantas.listarPlantas(),
          errorCon(ClienteApi.sinConexion),
        );
      },
    );
  });
}
