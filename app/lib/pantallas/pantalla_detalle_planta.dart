import 'package:flutter/material.dart';

import 'pantalla_vacia.dart';

/// Detalle de una planta (vacía en C3). Recibe el id desde la ruta
/// `/plantas/:id`. La flecha de regreso la pone el AppBar solo, porque esta
/// ruta es hija de `/plantas`.
class PantallaDetallePlanta extends StatelessWidget {
  const PantallaDetallePlanta({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    return PantallaVacia(
      titulo: 'Planta $id',
      icono: Icons.eco_outlined,
      descripcion: 'Aquí irá el detalle, la humedad y los cuidados.',
    );
  }
}
