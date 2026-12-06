import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../plantas/repositorio.dart';
import '../plantas/widgets/tarjeta_planta.dart';
import '../rutas/rutas.dart';

/// Ancho a partir del cual la lista se vuelve cuadrícula.
const double anchoCuadricula = 600;

/// Lista de plantas. Se adapta al espacio disponible:
/// - menos de 600 px: una columna (teléfono);
/// - 600 px o más: cuadrícula con tarjetas de máximo 420 px de ancho
///   (tableta: 2 columnas; escritorio: 3 o más).
class PantallaPlantas extends StatelessWidget {
  const PantallaPlantas({super.key});

  @override
  Widget build(BuildContext context) {
    final repositorio = AlcancePlantas.de(context);
    final plantas = repositorio.plantas;
    final ahora = DateTime.now();

    Widget tarjeta(int i) => TarjetaPlanta(
      planta: plantas[i],
      especie: repositorio.especie(plantas[i].especieId),
      ahora: ahora,
      onTap: () => context.go(Rutas.detallePlanta(plantas[i].id)),
    );

    // El relleno de abajo deja espacio para el botón flotante.
    const relleno = EdgeInsets.fromLTRB(16, 16, 16, 96);

    return Scaffold(
      appBar: AppBar(title: const Text('Mis plantas')),
      floatingActionButton: FloatingActionButton.extended(
        key: const Key('plantas_agregar'),
        onPressed: () => context.go(Rutas.nuevaPlanta),
        icon: const Icon(Icons.add),
        label: const Text('Agregar planta'),
      ),
      body: plantas.isEmpty
          ? const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'Todavía no tienes plantas. Agrega la primera con el botón '
                  '"Agregar planta".',
                  textAlign: TextAlign.center,
                ),
              ),
            )
          // LayoutBuilder mide el espacio real que le toca a la lista (sin la
          // barra lateral), no el ancho de toda la pantalla.
          : LayoutBuilder(
              builder: (context, restricciones) {
                if (restricciones.maxWidth < anchoCuadricula) {
                  return ListView.separated(
                    padding: relleno,
                    itemCount: plantas.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 8),
                    itemBuilder: (_, i) => tarjeta(i),
                  );
                }
                return GridView.builder(
                  padding: relleno,
                  itemCount: plantas.length,
                  gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                    maxCrossAxisExtent: 420,
                    mainAxisExtent: 96,
                    crossAxisSpacing: 12,
                    mainAxisSpacing: 12,
                  ),
                  itemBuilder: (_, i) => tarjeta(i),
                );
              },
            ),
    );
  }
}
