import 'package:flutter/material.dart';
import 'package:plantas_app/dominio/alerta.dart';

/// Cómo se MUESTRA cada tipo de alerta (título, ícono y texto por defecto).
///
/// Es solo presentación. La regla de negocio (qué tipos requieren sensor)
/// vive en el dominio: `TiposAlerta.requiereSensor`.
class PresentacionAlerta {
  const PresentacionAlerta({
    required this.titulo,
    required this.icono,
    required this.descripcion,
  });

  final String titulo;
  final IconData icono;

  /// Texto que se muestra si la alerta no trae su propio mensaje.
  final String descripcion;
}

const _presentaciones = <String, PresentacionAlerta>{
  TiposAlerta.humedadBaja: PresentacionAlerta(
    titulo: 'Humedad baja',
    icono: Icons.water_drop_outlined,
    descripcion: 'La humedad está por debajo del rango ideal.',
  ),
  TiposAlerta.humedadAlta: PresentacionAlerta(
    titulo: 'Humedad alta',
    icono: Icons.waves,
    descripcion: 'La humedad está por encima del rango ideal.',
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
