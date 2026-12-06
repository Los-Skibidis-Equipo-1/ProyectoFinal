/// Conversión entre el JSON de la API y las entidades del dominio.
///
/// Los nombres de los campos son los de `docs/openapi.json`. Si un campo
/// obligatorio falta o trae otro tipo, se lanza `ErrorDatos`: es mejor un
/// mensaje claro que una pantalla con datos a medias.
library;

import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/dominio/usuario.dart';

const _invalida = ErrorDatos('El servidor respondió algo inesperado.');

Map<String, Object?> comoMapa(Object? json) {
  if (json is Map<String, Object?>) return json;
  throw _invalida;
}

List<Object?> comoLista(Object? json) {
  if (json is List<Object?>) return json;
  throw _invalida;
}

T _requerido<T>(Map<String, Object?> json, String campo) {
  final valor = json[campo];
  if (valor is T) return valor;
  throw _invalida;
}

DateTime? _fecha(Object? valor) =>
    valor is String ? DateTime.tryParse(valor)?.toLocal() : null;

double? _numero(Object? valor) => valor is num ? valor.toDouble() : null;

/// `PlantaSalida` → [Planta]. [proximoRiego] y [ultimoRiego] vienen de otras
/// rutas (`/proximo-riego` y `/cuidados`) porque `PlantaSalida` no los trae.
Planta plantaDesdeJson(
  Map<String, Object?> json, {
  DateTime? proximoRiego,
  DateTime? ultimoRiego,
}) => Planta(
  id: _requerido<String>(json, 'planta_id'),
  especieId: _requerido<int>(json, 'especie_id'),
  apodo: _requerido<String>(json, 'apodo'),
  tipoEspacio: _requerido<String>(json, 'tipo_espacio'),
  ubicacion: json['ubicacion_descripcion'] as String?,
  fechaAdquisicion: _fecha(json['fecha_adquisicion']),
  tieneSensorHumedad: json['tiene_sensor_humedad'] == true,
  humedadActual: _numero(json['humedad_actual']),
  fechaUltimaLectura: _fecha(json['fecha_ultima_lectura']),
  fechaUltimoRiego: ultimoRiego,
  proximoRiegoServidor: proximoRiego,
);

/// `EspecieSalida` → [Especie]. Devuelve `null` si no trae `especie_id`
/// (la API lo marca como opcional). Todavía no trae el rango de humedad.
Especie? especieDesdeJson(Map<String, Object?> json) {
  final id = json['especie_id'];
  if (id is! int) return null;
  return Especie(
    id: id,
    nombreComun: _requerido<String>(json, 'nombre_comun'),
    frecuenciaRiegoDias: _requerido<int>(json, 'frecuencia_riego_dias'),
    humedadIdealMin: _numero(json['humedad_ideal_min']),
    humedadIdealMax: _numero(json['humedad_ideal_max']),
  );
}

/// `AlertaSalida` → [Alerta]. En la base el estado es `'pendiente'` o
/// `'atendida'` (`ck_alerta_estado`).
Alerta alertaDesdeJson(Map<String, Object?> json) => Alerta(
  id: _requerido<String>(json, 'alerta_id'),
  plantaId: _requerido<String>(json, 'planta_id'),
  tipo: _requerido<String>(json, 'tipo'),
  mensaje: json['mensaje'] as String?,
  fecha: _fecha(json['fecha_generada']) ?? (throw _invalida),
  atendida: json['estado'] == 'atendida',
);

/// `UsuarioSalida` → [Usuario].
Usuario usuarioDesdeJson(Map<String, Object?> json) => Usuario(
  correo: _requerido<String>(json, 'correo'),
  nombre: json['nombre'] as String?,
);

/// `CuidadoCreado` → [Riego].
Riego riegoDesdeJson(Map<String, Object?> json, {int? cantidadMl}) => Riego(
  id: _requerido<String>(json, 'cuidado_id'),
  plantaId: _requerido<String>(json, 'planta_id'),
  fecha: _fecha(json['fecha_hora']) ?? (throw _invalida),
  cantidadMl: cantidadMl,
);

/// Fecha del riego más reciente en una lista de `CuidadoSalida`, o `null`.
DateTime? ultimoRiegoDe(List<Object?> cuidados) {
  DateTime? ultimo;
  for (final c in cuidados) {
    if (c is! Map<String, Object?> || c['tipo'] != 'riego') continue;
    final fecha = _fecha(c['fecha_hora']);
    if (fecha != null && (ultimo == null || fecha.isAfter(ultimo))) {
      ultimo = fecha;
    }
  }
  return ultimo;
}

String _soloFecha(DateTime f) =>
    '${f.year.toString().padLeft(4, '0')}-'
    '${f.month.toString().padLeft(2, '0')}-'
    '${f.day.toString().padLeft(2, '0')}';

/// [NuevaPlanta] → `PlantaEntrada`.
Map<String, Object?> plantaAJson(NuevaPlanta p) => {
  'especie_id': p.especieId,
  'apodo': p.apodo,
  'tipo_espacio': p.tipoEspacio,
  'ubicacion_descripcion': p.ubicacion,
  'fecha_adquisicion': p.fechaAdquisicion == null
      ? null
      : _soloFecha(p.fechaAdquisicion!),
};

/// [NuevoRiego] → `CuidadoEntrada` de tipo riego. La fecha va en UTC con
/// zona (`Z`) para que el servidor no la interprete con otra zona horaria.
Map<String, Object?> riegoAJson(NuevoRiego r) => {
  'tipo': 'riego',
  'cantidad_ml': r.cantidadMl,
  'fecha_hora': r.fecha.toUtc().toIso8601String(),
};

/// [NuevoUsuario] → `RegistroEntrada`.
Map<String, Object?> registroAJson(NuevoUsuario u) => {
  'nombre': u.nombre,
  'apellidos': u.apellidos,
  'correo': u.correo,
  'password': u.password,
  'estado_id': u.estadoId,
};
