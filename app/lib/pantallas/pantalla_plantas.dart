import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../rutas/rutas.dart';
import 'pantalla_vacia.dart';

/// Lista de plantas (vacía en C3). El botón demuestra la navegación a una
/// pantalla hija con parámetro en la ruta.
class PantallaPlantas extends StatelessWidget {
  const PantallaPlantas({super.key});

  @override
  Widget build(BuildContext context) {
    return PantallaVacia(
      titulo: 'Mis plantas',
      icono: Icons.local_florist_outlined,
      descripcion: 'Aquí irá la lista de tus plantas.',
      contenidoExtra: OutlinedButton(
        onPressed: () => context.go(Rutas.detallePlanta('demo')),
        child: const Text('Ver planta de ejemplo'),
      ),
    );
  }
}
