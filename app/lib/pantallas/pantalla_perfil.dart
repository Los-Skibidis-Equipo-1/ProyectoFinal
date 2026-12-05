import 'package:flutter/material.dart';

import '../sesion/sesion.dart';
import 'pantalla_vacia.dart';

/// Perfil y ajustes (vacía en C3). Tiene el botón para cerrar sesión.
class PantallaPerfil extends StatelessWidget {
  const PantallaPerfil({super.key});

  @override
  Widget build(BuildContext context) {
    return PantallaVacia(
      titulo: 'Perfil',
      icono: Icons.person_outline,
      descripcion: 'Aquí irán tus datos y los ajustes de la app.',
      // Al cerrar sesión, el router manda a /login solo.
      contenidoExtra: FilledButton.tonal(
        onPressed: () => AlcanceSesion.de(context).cerrar(),
        child: const Text('Cerrar sesión'),
      ),
    );
  }
}
