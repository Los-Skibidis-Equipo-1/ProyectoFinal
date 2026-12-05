import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../rutas/rutas.dart';
import 'pantalla_vacia.dart';

/// Registro de cuenta nueva (vacía en C3).
class PantallaRegistro extends StatelessWidget {
  const PantallaRegistro({super.key});

  @override
  Widget build(BuildContext context) {
    return PantallaVacia(
      titulo: 'Crear cuenta',
      icono: Icons.person_add_alt_1_outlined,
      descripcion: 'Aquí irá el formulario de registro.',
      contenidoExtra: TextButton(
        onPressed: () => context.go(Rutas.login),
        child: const Text('Ya tengo cuenta'),
      ),
    );
  }
}
