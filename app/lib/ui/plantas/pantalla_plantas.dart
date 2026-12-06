import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:plantas_app/ui/comunes/vista_carga.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/plantas/tarjeta_planta.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Ancho a partir del cual la lista se vuelve cuadrícula.
const double anchoCuadricula = 600;

/// Lista de plantas. Se adapta al espacio disponible:
/// - menos de 600 px: una columna (teléfono);
/// - 600 px o más: cuadrícula con tarjetas de máximo 420 px de ancho
///   (tableta: 2 columnas; escritorio: 3 o más).
///
/// Stateless: la lista vive en el [ControladorPlantas]; esta pantalla solo la
/// dibuja.
class PantallaPlantas extends StatelessWidget {
  const PantallaPlantas({super.key});

  @override
  Widget build(BuildContext context) {
    final controlador = AlcancePlantas.de(context);
    final plantas = controlador.plantas;
    final ahora = DateTime.now();

    Widget tarjeta(int i) => TarjetaPlanta(
      planta: plantas[i],
      especie: controlador.especie(plantas[i].especieId),
      ahora: ahora,
      onTap: () => context.go(Rutas.detallePlanta(plantas[i].id)),
    );

    // El relleno de abajo deja espacio para el botón flotante.
    const relleno = EdgeInsets.fromLTRB(16, 16, 16, 96);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Mis plantas'),
        actions: [
          IconButton(
            key: const Key('plantas_escanear'),
            tooltip: 'Escanear etiqueta QR',
            icon: const Icon(Icons.qr_code_scanner),
            onPressed: () => context.go(Rutas.escanear),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        key: const Key('plantas_agregar'),
        onPressed: () => context.go(Rutas.nuevaPlanta),
        icon: const Icon(Icons.add),
        label: const Text('Agregar planta'),
      ),
      body: VistaCarga(
        cargando: controlador.cargando,
        cargado: controlador.cargado,
        error: controlador.error,
        onReintentar: controlador.cargar,
        child: plantas.isEmpty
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
                    gridDelegate:
                        const SliverGridDelegateWithMaxCrossAxisExtent(
                          maxCrossAxisExtent: 420,
                          mainAxisExtent: 96,
                          crossAxisSpacing: 12,
                          mainAxisSpacing: 12,
                        ),
                    itemBuilder: (_, i) => tarjeta(i),
                  );
                },
              ),
      ),
    );
  }
}
