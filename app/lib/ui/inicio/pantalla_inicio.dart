import 'package:flutter/material.dart';

import 'package:plantas_app/ui/comunes/pantalla_vacia.dart';

/// Resumen general (vacía en C3).
class PantallaInicio extends StatelessWidget {
  const PantallaInicio({super.key});

  @override
  Widget build(BuildContext context) {
    return const PantallaVacia(
      titulo: 'Inicio',
      icono: Icons.home_outlined,
      descripcion: 'Aquí irá el resumen de tus plantas.',
    );
  }
}
