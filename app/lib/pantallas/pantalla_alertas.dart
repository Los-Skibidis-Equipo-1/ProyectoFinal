import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../plantas/repositorio.dart';
import '../plantas/widgets/tarjeta_alerta.dart';
import '../rutas/rutas.dart';

enum FiltroAlertas { pendientes, atendidas, todas }

/// Alertas y recordatorios de todas las plantas.
///
/// - Filtros: pendientes (por defecto), atendidas o todas.
/// - Tocar una alerta abre el detalle de su planta.
/// - El botón de la derecha la marca como atendida.
///
/// Adaptativo: la lista ocupa todo el ancho en teléfono y en pantallas anchas
/// se centra con un máximo de 900 px (renglones muy largos cansan la vista).
class PantallaAlertas extends StatefulWidget {
  const PantallaAlertas({super.key});

  @override
  State<PantallaAlertas> createState() => _PantallaAlertasState();
}

class _PantallaAlertasState extends State<PantallaAlertas> {
  FiltroAlertas _filtro = FiltroAlertas.pendientes;

  @override
  Widget build(BuildContext context) {
    final repositorio = AlcancePlantas.de(context);
    final ahora = DateTime.now();
    final alertas = repositorio.alertas.where(
      (a) => switch (_filtro) {
        FiltroAlertas.pendientes => !a.atendida,
        FiltroAlertas.atendidas => a.atendida,
        FiltroAlertas.todas => true,
      },
    ).toList();

    final vacio = switch (_filtro) {
      FiltroAlertas.pendientes => 'No tienes alertas pendientes. ¡Tus plantas '
          'están al día!',
      FiltroAlertas.atendidas => 'Todavía no has atendido ninguna alerta.',
      FiltroAlertas.todas => 'Todavía no hay alertas.',
    };

    return Scaffold(
      appBar: AppBar(title: const Text('Alertas')),
      body: Align(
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
                          final planta = repositorio.buscar(alerta.plantaId);
                          return TarjetaAlerta(
                            alerta: alerta,
                            apodoPlanta: planta?.apodo ?? 'Planta eliminada',
                            ahora: ahora,
                            onAbrir: planta == null
                                ? () {}
                                : () => context.go(
                                    Rutas.detallePlanta(planta.id),
                                  ),
                            onAtender: () =>
                                repositorio.atenderAlerta(alerta.id),
                          );
                        },
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
