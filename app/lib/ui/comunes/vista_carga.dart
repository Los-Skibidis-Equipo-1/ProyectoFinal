import 'package:flutter/material.dart';

/// Muestra un indicador mientras carga, un mensaje con "Reintentar" si la
/// carga falló, o el contenido si ya hay datos.
///
/// Se usa en todas las pantallas que leen del [ControladorPlantas], así el
/// manejo de carga y error es igual en toda la app.
class VistaCarga extends StatelessWidget {
  const VistaCarga({
    super.key,
    required this.cargando,
    required this.cargado,
    required this.error,
    required this.onReintentar,
    required this.child,
  });

  final bool cargando;
  final bool cargado;
  final String? error;
  final VoidCallback onReintentar;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    // Si ya hay datos, se muestran aunque se esté recargando.
    if (cargado) return child;

    if (cargando) {
      return const Center(child: CircularProgressIndicator());
    }

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.cloud_off,
              size: 48,
              color: Theme.of(context).colorScheme.error,
            ),
            const SizedBox(height: 12),
            Text(
              error ?? 'No se pudieron cargar los datos.',
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 16),
            FilledButton.tonal(
              key: const Key('reintentar_carga'),
              onPressed: onReintentar,
              child: const Text('Reintentar'),
            ),
          ],
        ),
      ),
    );
  }
}
