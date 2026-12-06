// API falsa para las pruebas: responde como la API de Andrea (mismas rutas y
// mismo JSON que docs/openapi.json) pero sin red, dentro de la prueba.
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const urlPrueba = 'https://api.prueba/api';
const tokenPrueba = 'token-de-prueba';
const passwordPrueba = 'clave-segura-123';

http.Response respuestaJson(Object? cuerpo, [int codigo = 200]) =>
    http.Response.bytes(
      utf8.encode(jsonEncode(cuerpo)),
      codigo,
      headers: {'content-type': 'application/json'},
    );

class ApiFalsa {
  /// Todas las solicitudes que llegaron, para revisarlas en la prueba.
  final solicitudes = <http.Request>[];

  /// Si es `true`, cada solicitud falla como si no hubiera internet.
  bool sinRed = false;

  late final MockClient cliente = MockClient(_responder);

  final plantas = <Map<String, Object?>>[
    {
      'planta_id': '11111111-1111-1111-1111-111111111111',
      'especie_id': 1,
      'apodo': 'Pothos de la API',
      'tipo_espacio': 'casa',
      'estatus': 'activa',
      'ubicacion_descripcion': 'Junto a la ventana',
      'fecha_adquisicion': '2025-03-14',
      'tiene_sensor_humedad': true,
      'humedad_actual': 48.5,
      'fecha_ultima_lectura': DateTime.now().toUtc().toIso8601String(),
    },
    {
      'planta_id': '33333333-3333-3333-3333-333333333333',
      'especie_id': 3,
      'apodo': 'Albahaca de la API',
      'tipo_espacio': 'patio',
      'estatus': 'activa',
      'ubicacion_descripcion': null,
      'fecha_adquisicion': null,
      'tiene_sensor_humedad': false,
      'humedad_actual': null,
      'fecha_ultima_lectura': null,
    },
  ];

  final especies = <Map<String, Object?>>[
    {
      'especie_id': 1,
      'nombre_comun': 'Pothos',
      'nombre_cientifico': 'Epipremnum aureum',
      'frecuencia_riego_dias': 7,
      'luz': 'indirecta',
      'fuente': 'prueba',
    },
    {
      'especie_id': 3,
      'nombre_comun': 'Albahaca',
      'nombre_cientifico': 'Ocimum basilicum',
      'frecuencia_riego_dias': 2,
      'luz': 'directa',
      'fuente': 'prueba',
    },
  ];

  final alertas = <Map<String, Object?>>[
    {
      'alerta_id': 'aaaaaaaa-0000-0000-0000-000000000001',
      'planta_id': '33333333-3333-3333-3333-333333333333',
      'tipo': 'riego_pendiente',
      'mensaje': 'Le toca riego a la Albahaca.',
      'fecha_generada': '2026-12-05T10:00:00Z',
      'estado': 'pendiente',
      'fecha_atendida': null,
    },
  ];

  /// Cuidados por planta (para `GET /plantas/{id}/cuidados`).
  final cuidados = <String, List<Map<String, Object?>>>{
    '11111111-1111-1111-1111-111111111111': [
      {'tipo': 'poda', 'fecha_hora': '2026-12-04T10:00:00Z'},
      {'tipo': 'riego', 'fecha_hora': '2026-11-28T09:00:00Z'},
      {'tipo': 'riego', 'fecha_hora': '2026-12-01T09:00:00Z'},
    ],
  };

  Future<http.Response> _responder(http.Request r) async {
    solicitudes.add(r);
    if (sinRed) throw http.ClientException('Failed host lookup: api.prueba');

    final ruta = r.url.path.replaceFirst('/api', '');
    final metodo = r.method;

    // Rutas públicas.
    if (metodo == 'POST' && ruta == '/sesion') {
      final datos = jsonDecode(r.body) as Map<String, Object?>;
      if (datos['password'] != passwordPrueba) {
        return respuestaJson({
          'detalle': 'Correo o contraseña incorrectos.',
        }, 401);
      }
      return respuestaJson({
        'token': tokenPrueba,
        'tipo': 'bearer',
        'usuario': {
          'usuario_id': '99999999-9999-9999-9999-999999999999',
          'region_id': 2,
          'nombre': 'Chris',
          'apellidos': 'Jáuregui Rangel',
          'correo': datos['correo'],
          'estado_id': 1,
          'rol': 'usuario',
        },
      });
    }
    if (metodo == 'POST' && ruta == '/registro') {
      return respuestaJson({
        'detalle': 'Ya existe una cuenta con ese correo.',
      }, 409);
    }

    // Todo lo demás pide token.
    if (r.headers['Authorization'] != 'Bearer $tokenPrueba') {
      return respuestaJson({'detalle': 'Falta el token.'}, 401);
    }

    final partes = ruta.split('/'); // ['', 'plantas', '<id>', 'cuidados']
    if (metodo == 'GET' && ruta == '/plantas') return respuestaJson(plantas);
    if (metodo == 'GET' && ruta == '/especies') return respuestaJson(especies);
    if (metodo == 'GET' && ruta == '/alertas') return respuestaJson(alertas);

    if (partes.length == 4 && partes[1] == 'plantas') {
      final id = partes[2];
      if (metodo == 'GET' && partes[3] == 'proximo-riego') {
        return respuestaJson({
          'planta_id': id,
          // Fijo para la prueba: "atrasado" en cualquier fecha actual.
          'proximo_riego': '2026-01-01T00:00:00Z',
        });
      }
      if (metodo == 'GET' && partes[3] == 'cuidados') {
        return respuestaJson(cuidados[id] ?? []);
      }
      if (metodo == 'POST' && partes[3] == 'cuidados') {
        final datos = jsonDecode(r.body) as Map<String, Object?>;
        (cuidados[id] ??= []).add({
          'tipo': datos['tipo'],
          'fecha_hora': datos['fecha_hora'],
        });
        // Como sp_registrar_riego: atiende el riego pendiente de esa planta.
        for (final a in alertas) {
          if (a['planta_id'] == id && a['tipo'] == 'riego_pendiente') {
            a['estado'] = 'atendida';
          }
        }
        return respuestaJson({
          'cuidado_id': 'cccccccc-0000-0000-0000-000000000001',
          'planta_id': id,
          'tipo': 'riego',
          'fecha_hora': datos['fecha_hora'],
        }, 201);
      }
    }

    if (metodo == 'POST' && ruta == '/plantas') {
      final datos = jsonDecode(r.body) as Map<String, Object?>;
      final nueva = {
        ...datos,
        'planta_id': '44444444-4444-4444-4444-444444444444',
        'estatus': 'activa',
        'tiene_sensor_humedad': false,
        'humedad_actual': null,
        'fecha_ultima_lectura': null,
      };
      plantas.add(nueva);
      return respuestaJson(nueva, 201);
    }

    if (metodo == 'POST' &&
        partes.length == 4 &&
        partes[1] == 'alertas' &&
        partes[3] == 'atender') {
      for (final a in alertas) {
        if (a['alerta_id'] == partes[2]) a['estado'] = 'atendida';
      }
      return http.Response('', 204);
    }

    return respuestaJson({'detalle': 'No existe.'}, 404);
  }
}
