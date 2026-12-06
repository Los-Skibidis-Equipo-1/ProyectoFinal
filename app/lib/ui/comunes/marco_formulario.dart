import 'package:flutter/material.dart';

/// Marco común de las pantallas de formulario: barra superior, contenido
/// centrado con desplazamiento y ancho máximo de 420 px.
///
/// En teléfono ocupa todo el ancho; en Windows o en un navegador ancho el
/// formulario no se estira de lado a lado (sería incómodo de leer).
class MarcoFormulario extends StatelessWidget {
  const MarcoFormulario({super.key, required this.titulo, required this.child});

  final String titulo;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(titulo)),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: child,
            ),
          ),
        ),
      ),
    );
  }
}
