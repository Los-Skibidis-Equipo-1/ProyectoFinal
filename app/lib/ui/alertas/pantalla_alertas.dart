import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/ui/alertas/tarjeta_alerta.dart';
import 'package:plantas_app/ui/comunes/vista_carga.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Alertas y recordatorios de todas las plantas (la Vista en MVVM).
///
/// - Filtros: pendientes (por defecto), atendidas o todas. La regla de qué
///   alerta entra en cada filtro está en el dominio (`FiltroAlertas.incluye`).
/// - Tocar una alerta abre el detalle de su planta.
/// - El botón de la derecha la marca como atendida (lo hace el controlador).
///
/// Adaptativo: ancho completo en teléfono; centrada con máximo 900 px en
/// pantallas anchas.
///
/// Stateful solo por el filtro elegido: es estado de esta pantalla, a nadie
/// más le importa, así que no va en el controlador.
class PantallaAlertas extends StatefulWidget {
  const PantallaAlertas({super.key});

  @override
  State<PantallaAlertas> createState() => _PantallaAlertasState();
}

class _PantallaAlertasState extends State<PantallaAlertas> {
  FiltroAlertas _filtro = FiltroAlertas.pendientes;

  Future<void> _atender(ControladorPlantas plantas, String alertaId) async {
    final resultado = await plantas.atenderAlerta(alertaId);
    if (!mounted) return;
    if (resultado case Fallo(:final mensaje)) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(mensaje)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final plantas = AlcancePlantas.de(context);
    final ahora = DateTime.now();
    final alertas = plantas.alertasDe(_filtro);

    final vacio = switch (_filtro) {
      FiltroAlertas.pendientes =>
        'No tienes alertas pendientes. ¡Tus plantas están al día!',
      FiltroAlertas.atendidas => 'Todavía no has atendido ninguna alerta.',
      FiltroAlertas.todas => 'Todavía no hay alertas.',
    };

    return Scaffold(
      appBar: AppBar(title: const Text('Alertas')),
      body: VistaCarga(
        cargando: plantas.cargando,
        cargado: plantas.cargado,
        error: plantas.error,
        onReintentar: plantas.cargar,
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 900),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
                  // Wrap y no Row: si no caben los tres filtros, pasan al
                  // siguiente renglón en lugar de desbordar.
                  child: Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      for (final (filtro, texto) in const [
                        (FiltroAlertas.pendientes, 'Pendientes'),
                        (FiltroAlertas.atendidas, 'Atendidas'),
                        (FiltroAlertas.todas, 'Todas'),
                      ])
                        ChoiceChip(
                          key: Key('filtro_${filtro.name}'),
                          label: Text(texto),
                          selected: _filtro == filtro,
                          onSelected: (_) => setState(() => _filtro = filtro),
                        ),
                    ],
                  ),
                ),
                Expanded(
                  child: alertas.isEmpty
                      ? Center(
                          child: Padding(
                            padding: const EdgeInsets.all(24),
                            child: Text(vacio, textAlign: TextAlign.center),
                          ),
                        )
                      : ListView.separated(
                          padding: const EdgeInsets.fromLTRB(16, 4, 16, 16),
                          itemCount: alertas.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 8),
                          itemBuilder: (context, i) {
                            final alerta = alertas[i];
                            final planta = plantas.buscar(alerta.plantaId);
                            return TarjetaAlerta(
                              alerta: alerta,
                              apodoPlanta: planta?.apodo ?? 'Planta eliminada',
                              ahora: ahora,
                              onAbrir: planta == null
                                  ? () {}
                                  : () => context.go(
                                      Rutas.detallePlanta(planta.id),
                                    ),
                              onAtender: () => _atender(plantas, alerta.id),
                            );
                          },
                        ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
