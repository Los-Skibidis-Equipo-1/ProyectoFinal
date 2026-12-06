import 'package:flutter/material.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/ui/tema.dart';

/// Cómo se MUESTRA cada tipo de alerta (título, ícono y texto por defecto).
///
/// Es solo presentación. La regla de negocio (qué tipos requieren sensor)
/// vive en el dominio: `TiposAlerta.requiereSensor`.
class PresentacionAlerta {
  const PresentacionAlerta({
    required this.titulo,
    required this.icono,
    required this.descripcion,
    this.nivel = NivelEstado.atencion,
  });

  final String titulo;
  final IconData icono;

  /// Texto que se muestra si la alerta no trae su propio mensaje.
  final String descripcion;

  /// Qué tan urgente es (decide su color mientras está pendiente). La
  /// humedad fuera de rango daña la planta, así que es crítica; el riego que
  /// toca y la temperatura piden atención.
  final NivelEstado nivel;
}

const _presentaciones = <String, PresentacionAlerta>{
  TiposAlerta.humedadBaja: PresentacionAlerta(
    titulo: 'Humedad baja',
    icono: Icons.water_drop_outlined,
    descripcion: 'La humedad está por debajo del rango ideal.',
    nivel: NivelEstado.critico,
  ),
  TiposAlerta.humedadAlta: PresentacionAlerta(
    titulo: 'Humedad alta',
    icono: Icons.waves,
    descripcion: 'La humedad está por encima del rango ideal.',
    nivel: NivelEstado.critico,
  ),
  TiposAlerta.temperatura: PresentacionAlerta(
    titulo: 'Temperatura fuera de rango',
    icono: Icons.thermostat,
    descripcion: 'La temperatura está fuera de lo que tolera la especie.',
  ),
  TiposAlerta.riegoPendiente: PresentacionAlerta(
    titulo: 'Riego pendiente',
    icono: Icons.alarm,
    descripcion: 'Ya le toca riego según la frecuencia de su especie.',
  ),
};

/// Presentación de un tipo. Si la API manda un tipo que la app no conoce, se
/// muestra con un ícono genérico en lugar de fallar.
PresentacionAlerta presentacionAlerta(String tipo) =>
    _presentaciones[tipo] ??
    PresentacionAlerta(
      titulo: tipo.replaceAll('_', ' '),
      icono: Icons.notifications_outlined,
      descripcion: 'Revisa tu planta.',
    );
