import 'package:flutter/material.dart';

import 'pantalla_vacia.dart';

/// Alertas y recordatorios (vacía en C3).
class PantallaAlertas extends StatelessWidget {
  const PantallaAlertas({super.key});

  @override
  Widget build(BuildContext context) {
    return const PantallaVacia(
      titulo: 'Alertas',
      icono: Icons.notifications_outlined,
      descripcion: 'Aquí aparecerán las alertas y recordatorios de riego.',
    );
  }
}
