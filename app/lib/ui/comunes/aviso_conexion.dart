import 'package:flutter/material.dart';
import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';

/// Franja de aviso que se ve en todas las secciones cuando:
/// - se están mostrando datos guardados porque la API no respondió, o
/// - ya había datos, pero la última recarga falló (por ejemplo, 401).
///
/// Si todo está bien, no ocupa espacio.
class AvisoConexion extends StatelessWidget {
  const AvisoConexion({super.key});

  @override
  Widget build(BuildContext context) {
    final plantas = AlcancePlantas.de(context);
    final guardadoEn = plantas.guardadoEn;

    final String? texto;
    if (plantas.mostrandoGuardados && guardadoEn != null) {
      texto =
          'Sin conexión. Mostrando datos guardados el '
          '${formatoFechaHora(guardadoEn)}.';
    } else if (plantas.cargado && plantas.error != null) {
      texto = plantas.error;
    } else {
      texto = null;
    }
    if (texto == null) return const SizedBox.shrink();

    final colores = Theme.of(context).colorScheme;
    return Material(
      key: const Key('aviso_conexion'),
      color: colores.tertiaryContainer,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 4, 8, 4),
        child: Row(
          children: [
            Icon(Icons.cloud_off, color: colores.onTertiaryContainer),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                texto,
                style: TextStyle(color: colores.onTertiaryContainer),
              ),
            ),
            TextButton(
              key: const Key('aviso_reintentar'),
              onPressed: plantas.cargando ? null : plantas.cargar,
              child: const Text('Reintentar'),
            ),
          ],
        ),
      ),
    );
  }
}
