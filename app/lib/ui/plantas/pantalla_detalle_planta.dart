import 'package:flutter/material.dart';

import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/catalogos.dart';
import 'package:plantas_app/ui/comunes/vista_carga.dart';
import 'package:plantas_app/ui/escaner/dialogo_etiqueta.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/plantas/panel_humedad.dart';
import 'package:plantas_app/ui/plantas/tarjeta_riego.dart';

/// Ancho a partir del cual el detalle se muestra en dos columnas.
const double anchoDosColumnas = 800;

/// Detalle de una planta: datos, riego y sección de humedad.
///
/// - Menos de 800 px: una columna (datos arriba, humedad abajo).
/// - 800 px o más: dos columnas, con ancho máximo de 1100 px para que en un
///   monitor grande no quede estirado.
class PantallaDetallePlanta extends StatelessWidget {
  const PantallaDetallePlanta({super.key, required this.id});

  final String id;

  @override
  Widget build(BuildContext context) {
    final controlador = AlcancePlantas.de(context);
    final planta = controlador.buscar(id);

    // Si los datos aún no llegan, no se sabe si la planta existe.
    if (!controlador.cargado) {
      return Scaffold(
        appBar: AppBar(),
        body: VistaCarga(
          cargando: controlador.cargando,
          cargado: false,
          error: controlador.error,
          onReintentar: controlador.cargar,
          child: const SizedBox.shrink(),
        ),
      );
    }

    if (planta == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Planta no encontrada')),
        body: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'No encontramos esa planta.',
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }

    final especie = controlador.especie(planta.especieId);
    final ahora = DateTime.now();
    final datos = _TarjetaDatos(planta: planta, especie: especie);
    final riego = TarjetaRiego(planta: planta, especie: especie, ahora: ahora);
    final humedad = PanelHumedad(
      planta: planta,
      especie: especie,
      ahora: ahora,
    );

    return Scaffold(
      appBar: AppBar(
        title: Text(planta.apodo, maxLines: 1, overflow: TextOverflow.ellipsis),
        actions: [
          IconButton(
            key: const Key('detalle_etiqueta'),
            tooltip: 'Ver etiqueta QR',
            icon: const Icon(Icons.qr_code),
            onPressed: () => mostrarEtiqueta(
              context,
              plantaId: planta.id,
              apodo: planta.apodo,
            ),
          ),
        ],
      ),
      body: LayoutBuilder(
        builder: (context, restricciones) {
          final ancho = restricciones.maxWidth >= anchoDosColumnas;
          return SingleChildScrollView(
            padding: const EdgeInsets.all(16),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1100),
                child: ancho
                    ? Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                datos,
                                const SizedBox(height: 16),
                                riego,
                              ],
                            ),
                          ),
                          const SizedBox(width: 16),
                          Expanded(child: humedad),
                        ],
                      )
                    : Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          datos,
                          const SizedBox(height: 16),
                          riego,
                          const SizedBox(height: 16),
                          humedad,
                        ],
                      ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _TarjetaDatos extends StatelessWidget {
  const _TarjetaDatos({required this.planta, required this.especie});

  final Planta planta;
  final Especie? especie;

  @override
  Widget build(BuildContext context) {
    final fecha = planta.fechaAdquisicion;
    final ubicacion = planta.ubicacion;
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
              child: Text(
                'Datos',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
            _Dato(
              icono: Icons.eco_outlined,
              etiqueta: 'Especie',
              valor: especie?.nombreComun ?? 'Especie desconocida',
            ),
            _Dato(
              icono: Icons.home_work_outlined,
              etiqueta: 'Tipo de espacio',
              valor: etiquetaEspacio(planta.tipoEspacio),
            ),
            _Dato(
              icono: Icons.place_outlined,
              etiqueta: 'Ubicación',
              valor: (ubicacion == null || ubicacion.isEmpty)
                  ? 'Sin descripción'
                  : ubicacion,
            ),
            _Dato(
              icono: Icons.event_outlined,
              etiqueta: 'Fecha de adquisición',
              valor: fecha == null ? 'Sin fecha' : formatoFecha(fecha),
            ),
          ],
        ),
      ),
    );
  }
}

class _Dato extends StatelessWidget {
  const _Dato({
    required this.icono,
    required this.etiqueta,
    required this.valor,
  });

  final IconData icono;
  final String etiqueta;
  final String valor;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      leading: Icon(icono),
      title: Text(etiqueta),
      subtitle: Text(valor),
    );
  }
}
