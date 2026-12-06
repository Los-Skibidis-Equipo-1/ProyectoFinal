/// Conversión de la instantánea a JSON y de vuelta, para guardarla en el
/// dispositivo. Es un formato PROPIO de la app (no el de la API): guarda
/// también lo que la app calcula o junta de varias rutas (último riego,
/// próximo riego del servidor, fecha de registro).
library;

import 'dart:convert';

import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';

/// Si cambia el formato, se sube este número: lo guardado con otra versión se
/// ignora (se vuelve a pedir a la API) en lugar de leerse mal.
const versionCache = 1;

String? _fecha(DateTime? f) => f?.toUtc().toIso8601String();
DateTime? _leerFecha(Object? v) =>
    v is String ? DateTime.tryParse(v)?.toLocal() : null;
double? _numero(Object? v) => v is num ? v.toDouble() : null;

Map<String, Object?> _planta(Planta p) => {
  'id': p.id,
  'especie_id': p.especieId,
  'apodo': p.apodo,
  'tipo_espacio': p.tipoEspacio,
  'ubicacion': p.ubicacion,
  'fecha_adquisicion': _fecha(p.fechaAdquisicion),
  'tiene_sensor_humedad': p.tieneSensorHumedad,
  'humedad_actual': p.humedadActual,
  'fecha_ultima_lectura': _fecha(p.fechaUltimaLectura),
  'fecha_registro': _fecha(p.fechaRegistro),
  'fecha_ultimo_riego': _fecha(p.fechaUltimoRiego),
  'proximo_riego_servidor': _fecha(p.proximoRiegoServidor),
};

Planta _leerPlanta(Map<String, Object?> j) => Planta(
  id: j['id']! as String,
  especieId: j['especie_id']! as int,
  apodo: j['apodo']! as String,
  tipoEspacio: j['tipo_espacio']! as String,
  ubicacion: j['ubicacion'] as String?,
  fechaAdquisicion: _leerFecha(j['fecha_adquisicion']),
  tieneSensorHumedad: j['tiene_sensor_humedad'] == true,
  humedadActual: _numero(j['humedad_actual']),
  fechaUltimaLectura: _leerFecha(j['fecha_ultima_lectura']),
  fechaRegistro: _leerFecha(j['fecha_registro']),
  fechaUltimoRiego: _leerFecha(j['fecha_ultimo_riego']),
  proximoRiegoServidor: _leerFecha(j['proximo_riego_servidor']),
);

Map<String, Object?> _especie(Especie e) => {
  'id': e.id,
  'nombre_comun': e.nombreComun,
  'frecuencia_riego_dias': e.frecuenciaRiegoDias,
  'humedad_ideal_min': e.humedadIdealMin,
  'humedad_ideal_max': e.humedadIdealMax,
};

Especie _leerEspecie(Map<String, Object?> j) => Especie(
  id: j['id']! as int,
  nombreComun: j['nombre_comun']! as String,
  frecuenciaRiegoDias: j['frecuencia_riego_dias']! as int,
  humedadIdealMin: _numero(j['humedad_ideal_min']),
  humedadIdealMax: _numero(j['humedad_ideal_max']),
);

Map<String, Object?> _alerta(Alerta a) => {
  'id': a.id,
  'planta_id': a.plantaId,
  'tipo': a.tipo,
  'fecha': _fecha(a.fecha),
  'mensaje': a.mensaje,
  'atendida': a.atendida,
};

Alerta _leerAlerta(Map<String, Object?> j) => Alerta(
  id: j['id']! as String,
  plantaId: j['planta_id']! as String,
  tipo: j['tipo']! as String,
  fecha: _leerFecha(j['fecha'])!,
  mensaje: j['mensaje'] as String?,
  atendida: j['atendida'] == true,
);

/// Instantánea → texto JSON para guardar.
String instantaneaATexto(Instantanea i) => jsonEncode({
  'version': versionCache,
  'usuario': i.usuario,
  'guardado_en': _fecha(i.guardadoEn),
  'plantas': i.plantas.map(_planta).toList(),
  'especies': i.especies.map(_especie).toList(),
  'alertas': i.alertas.map(_alerta).toList(),
});

/// Texto JSON guardado → instantánea, o `null` si está dañado o es de otra
/// versión.
Instantanea? instantaneaDesdeTexto(String? texto) {
  if (texto == null || texto.isEmpty) return null;
  try {
    final j = jsonDecode(texto) as Map<String, Object?>;
    if (j['version'] != versionCache) return null;
    List<Map<String, Object?>> lista(String clave) =>
        (j[clave]! as List<Object?>).cast<Map<String, Object?>>();
    return Instantanea(
      usuario: j['usuario']! as String,
      guardadoEn: _leerFecha(j['guardado_en'])!,
      plantas: lista('plantas').map(_leerPlanta).toList(),
      especies: lista('especies').map(_leerEspecie).toList(),
      alertas: lista('alertas').map(_leerAlerta).toList(),
    );
  } on Object {
    // JSON dañado, campo faltante o de otro tipo: la caché no sirve.
    return null;
  }
}
