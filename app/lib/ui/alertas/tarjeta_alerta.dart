import 'package:flutter/material.dart';

import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/ui/alertas/presentacion_alerta.dart';
import 'package:plantas_app/ui/tema.dart';

/// Tarjeta de una alerta. No lee nada del sensor de la planta: solo el tipo
/// de alerta y el apodo. Así funciona igual con o sin sensor.
class TarjetaAlerta extends StatelessWidget {
  const TarjetaAlerta({
    super.key,
    required this.alerta,
    required this.apodoPlanta,
    required this.ahora,
    required this.onAbrir,
    required this.onAtender,
  });

  final Alerta alerta;
  final String apodoPlanta;
  final DateTime ahora;
  final VoidCallback onAbrir;
  final VoidCallback onAtender;

  @override
  Widget build(BuildContext context) {
    final info = presentacionAlerta(alerta.tipo);
    final colores = Theme.of(context).colorScheme;
    final nivel = ColoresEstado.de(context).paraNivel(info.nivel);
    final mensaje = alerta.mensaje ?? info.descripcion;

    return Card(
      clipBehavior: Clip.antiAlias,
      // Pendiente: borde del color de su nivel. Atendida: tarjeta normal.
      shape: alerta.atendida
          ? null
          : RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(16),
              side: BorderSide(color: nivel.color, width: 2),
            ),
      child: ListTile(
        isThreeLine: true,
        leading: CircleAvatar(
          backgroundColor: alerta.atendida
              ? colores.surfaceContainerHighest
              : nivel.fondo,
          child: Icon(
            info.icono,
            color: alerta.atendida ? colores.onSurfaceVariant : nivel.texto,
          ),
        ),
        title: Text(
          '${info.titulo} · $apodoPlanta',
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        subtitle: Text(
          '$mensaje\n${haceCuanto(alerta.fecha, ahora)}',
          maxLines: 3,
          overflow: TextOverflow.ellipsis,
        ),
        // Un ícono y no un botón con texto: cabe en un teléfono de 360 px.
        trailing: alerta.atendida
            ? Icon(
                Icons.check_circle,
                color: ColoresEstado.de(context).optimo,
                semanticLabel: 'Atendida',
              )
            : IconButton(
                key: Key('atender_${alerta.id}'),
                icon: const Icon(Icons.check_circle_outline),
                tooltip: 'Marcar como atendida',
                onPressed: onAtender,
              ),
        onTap: onAbrir,
      ),
    );
  }
}
