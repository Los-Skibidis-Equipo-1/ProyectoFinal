import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/ui/tema.dart';

/// Cómo está una planta en general, para pintarla en la lista: el peor de sus
/// estados (riego y humedad), con una frase corta que lo explica.
///
/// - Crítico: riego atrasado, o humedad fuera del rango ideal.
/// - Atención: riego hoy, o el sensor no manda lecturas recientes.
/// - Óptimo: todo lo demás.
///
/// Es solo presentación: usa las mismas reglas del dominio que el detalle
/// (`proximoRiego`, `diasParaRiego`, `Especie.hidratacion`).
({NivelEstado nivel, String motivo}) estadoDePlanta(
  Planta planta,
  Especie? especie,
  DateTime ahora,
) {
  final proximo =
      planta.proximoRiegoServidor ??
      (especie == null
          ? null
          : proximoRiego(
              ultimoRiego: planta.fechaUltimoRiego,
              fechaRegistro: planta.fechaRegistro,
              frecuenciaDias: especie.frecuenciaRiegoDias,
              ahora: ahora,
            ));
  final dias = proximo == null ? null : diasParaRiego(proximo, ahora);

  final sensor = planta.estadoSensor(ahora);
  final humedad = planta.humedadActual;
  final hidratacion = sensor == EstadoSensor.conDatos && humedad != null
      ? especie?.hidratacion(humedad)
      : null;

  if (dias != null && dias < 0) {
    return (nivel: NivelEstado.critico, motivo: 'Riego atrasado');
  }
  if (hidratacion == Hidratacion.seca) {
    return (nivel: NivelEstado.critico, motivo: 'Humedad baja');
  }
  if (hidratacion == Hidratacion.encharcada) {
    return (nivel: NivelEstado.critico, motivo: 'Humedad alta');
  }
  if (dias == 0) {
    return (nivel: NivelEstado.atencion, motivo: 'Riego hoy');
  }
  if (sensor == EstadoSensor.sinLecturasRecientes) {
    return (
      nivel: NivelEstado.atencion,
      motivo: 'Revisar el sensor: sin lecturas recientes',
    );
  }
  return (nivel: NivelEstado.optimo, motivo: 'En buen estado');
}
