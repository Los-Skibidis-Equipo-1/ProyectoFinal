import 'package:flutter/material.dart';

import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/catalogos.dart';
import 'package:plantas_app/ui/plantas/estado_planta.dart';
import 'package:plantas_app/ui/tema.dart';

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
    final estado = estadoDePlanta(planta, especie, ahora);
    final colores = ColoresEstado.de(context).paraNivel(estado.nivel);
    final necesitaAlgo = estado.nivel != NivelEstado.optimo;

    return Card(
      clipBehavior: Clip.antiAlias,
      // Una planta que necesita algo lleva el borde de su color, para que
      // resalte en la lista sin tener que abrirla.
      shape: necesitaAlgo
          ? RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
              side: BorderSide(color: colores.color, width: 2),
            )
          : null,
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        leading: Tooltip(
          message: estado.motivo,
          child: CircleAvatar(
            backgroundColor: colores.fondo,
            child: Icon(
              switch (estado.nivel) {
                NivelEstado.optimo => Icons.eco,
                NivelEstado.atencion => Icons.schedule,
                NivelEstado.critico => Icons.priority_high,
              },
              color: colores.texto,
              semanticLabel: estado.motivo,
            ),
          ),
        ),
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
    final estados = ColoresEstado.de(context);
    final (icono, color, texto) = switch (estado) {
      EstadoSensor.conDatos => (
        Icons.water_drop,
        estados.optimo,
        'Sensor con datos',
      ),
      EstadoSensor.sinLecturasRecientes => (
        Icons.warning_amber,
        estados.atencion,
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
