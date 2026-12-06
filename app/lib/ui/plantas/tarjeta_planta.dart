import 'package:flutter/material.dart';

import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/catalogos.dart';

/// Tarjeta de una planta en la lista. Se usa igual en la lista del teléfono y
/// en la cuadrícula de pantallas anchas.
class TarjetaPlanta extends StatelessWidget {
  const TarjetaPlanta({
    super.key,
    required this.planta,
    required this.especie,
    required this.ahora,
    required this.onTap,
  });

  final Planta planta;
  final Especie? especie;
  final DateTime ahora;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final nombreEspecie = especie?.nombreComun ?? 'Especie desconocida';
    return Card(
      clipBehavior: Clip.antiAlias,
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        leading: const CircleAvatar(child: Icon(Icons.eco)),
        // maxLines + ellipsis: un apodo largo se corta con "..." en lugar de
        // desbordar la tarjeta.
        title: Text(planta.apodo, maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text(
          '$nombreEspecie · ${etiquetaEspacio(planta.tipoEspacio)}',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        trailing: IconoSensor(estado: planta.estadoSensor(ahora)),
        onTap: onTap,
      ),
    );
  }
}

/// Ícono pequeño con el estado del sensor. Tiene texto para lectores de
/// pantalla y tooltip al pasar el mouse.
class IconoSensor extends StatelessWidget {
  const IconoSensor({super.key, required this.estado});

  final EstadoSensor estado;

  @override
  Widget build(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    final (icono, color, texto) = switch (estado) {
      EstadoSensor.conDatos => (
        Icons.water_drop,
        colores.primary,
        'Sensor con datos',
      ),
      EstadoSensor.sinLecturasRecientes => (
        Icons.warning_amber,
        colores.error,
        'El sensor no responde',
      ),
      EstadoSensor.sinSensor => (
        Icons.sensors_off,
        colores.outline,
        'Sin sensor',
      ),
    };
    return Tooltip(
      message: texto,
      child: Icon(icono, color: color, semanticLabel: texto),
    );
  }
}
