import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../rutas/rutas.dart';
import '../sesion/sesion.dart';
import 'pantalla_vacia.dart';

/// Inicio de sesión. En C3 solo abre una sesión simulada; no hay formulario
/// ni llamada a la API todavía.
class PantallaLogin extends StatelessWidget {
  const PantallaLogin({super.key});

  @override
  Widget build(BuildContext context) {
    return PantallaVacia(
      titulo: 'Iniciar sesión',
      icono: Icons.lock_outline,
      descripcion: 'Aquí irá el formulario de inicio de sesión.',
      contenidoExtra: Column(
        children: [
          // No hace falta navegar a mano: al abrir la sesión, el router
          // escucha el cambio y manda a /inicio solo.
          FilledButton(
            onPressed: () => AlcanceSesion.de(context).iniciar(),
            child: const Text('Entrar (simulado)'),
          ),
          const SizedBox(height: 8),
          TextButton(
            onPressed: () => context.go(Rutas.registro),
            child: const Text('Crear cuenta'),
          ),
        ],
      ),
    );
  }
}
