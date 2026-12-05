import 'package:flutter/material.dart';

/// Cómo se muestra cada tipo de alerta.
class InfoAlerta {
  const InfoAlerta({
    required this.titulo,
    required this.icono,
    required this.descripcion,
    this.requiereSensor = false,
  });

  final String titulo;
  final IconData icono;

  /// Texto que se muestra si la alerta no trae su propio mensaje.
  final String descripcion;

  /// `true` si este tipo solo puede existir en plantas con sensor (acuerdo
  /// de sensores opcionales del 2026-11-27).
  final bool requiereSensor;
}

/// Tipos que conoce la app. Las claves son exactamente los valores del
/// `CHECK ck_alerta_tipo` de la tabla `alerta` (`db/01_esquema.sql`).
const _tipos = <String, InfoAlerta>{
  'humedad_baja': InfoAlerta(
    titulo: 'Humedad baja',
    icono: Icons.water_drop_outlined,
    descripcion: 'La humedad está por debajo del rango ideal.',
    requiereSensor: true,
  ),
  'humedad_alta': InfoAlerta(
    titulo: 'Humedad alta',
    icono: Icons.waves,
    descripcion: 'La humedad está por encima del rango ideal.',
    requiereSensor: true,
  ),
  // La genera la API con las lecturas del sensor de tipo 'ambiente' (no el
  // de humedad): también necesita sensor, pero otro.
  'temperatura': InfoAlerta(
    titulo: 'Temperatura fuera de rango',
    icono: Icons.thermostat,
    descripcion: 'La temperatura está fuera de lo que tolera la especie.',
    requiereSensor: true,
  ),
  // Funciona en todas las plantas: se calcula con el último riego y la
  // frecuencia de la especie, no con la humedad.
  'riego_pendiente': InfoAlerta(
    titulo: 'Riego pendiente',
    icono: Icons.alarm,
    descripcion: 'Ya le toca riego según la frecuencia de su especie.',
  ),
};

/// Información de un tipo. Si la API manda un tipo que la app no conoce, se
/// muestra con un ícono genérico en lugar de fallar.
InfoAlerta infoAlerta(String tipo) =>
    _tipos[tipo] ??
    InfoAlerta(
      titulo: tipo.replaceAll('_', ' '),
      icono: Icons.notifications_outlined,
      descripcion: 'Revisa tu planta.',
    );
