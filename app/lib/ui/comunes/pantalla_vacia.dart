import 'package:flutter/material.dart';

/// Pantalla de relleno reutilizable: título, ícono, texto y, si hace falta,
/// botones. Las issues siguientes cambian cada pantalla por su contenido real.
class PantallaVacia extends StatelessWidget {
  const PantallaVacia({
    super.key,
    required this.titulo,
    required this.icono,
    required this.descripcion,
    this.contenidoExtra,
  });

  final String titulo;
  final IconData icono;
  final String descripcion;

  /// Botones u otros widgets que van debajo del texto.
  final Widget? contenidoExtra;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(titulo)),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icono, size: 64, color: tema.colorScheme.primary),
              const SizedBox(height: 16),
              Text(
                descripcion,
                textAlign: TextAlign.center,
                style: tema.textTheme.bodyLarge,
              ),
              if (contenidoExtra != null) ...[
                const SizedBox(height: 24),
                contenidoExtra!,
              ],
            ],
          ),
        ),
      ),
    );
  }
}
