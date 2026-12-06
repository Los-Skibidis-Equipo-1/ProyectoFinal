import 'package:flutter/material.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/plantas/dialogo_riego.dart';
import 'package:plantas_app/ui/tema.dart';

/// Sección de riego del detalle: último riego, próximo riego y el botón para
/// registrar uno. Funciona igual con o sin sensor.
///
/// Stateful solo para saber si se está guardando (y desactivar el botón).
class TarjetaRiego extends StatefulWidget {
  const TarjetaRiego({
    super.key,
    required this.planta,
    required this.especie,
    required this.ahora,
  });

  final Planta planta;
  final Especie? especie;
  final DateTime ahora;

  @override
  State<TarjetaRiego> createState() => _TarjetaRiegoState();
}

class _TarjetaRiegoState extends State<TarjetaRiego> {
  bool _guardando = false;

  Future<void> _registrar() async {
    final controlador = AlcancePlantas.de(context);
    final datos = await pedirRiego(context);
    if (datos == null || !mounted) return; // canceló

    setState(() => _guardando = true);
    final resultado = await controlador.registrarRiego(widget.planta.id, datos);
    if (!mounted) return;
    setState(() => _guardando = false);

    final aviso = switch (resultado) {
      Exito() => 'Riego registrado.',
      Fallo(:final mensaje) => mensaje,
    };
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(aviso)));
  }

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final planta = widget.planta;
    final especie = widget.especie;
    final ultimo = planta.fechaUltimoRiego;

    final textoUltimo = ultimo == null
        ? 'Nunca se ha regado'
        : '${haceCuanto(ultimo, widget.ahora)} (${formatoFecha(ultimo)})';

    // Si el servidor ya lo calculó (fn_proximo_riego), se usa ese; si no, se
    // calcula aquí con la misma regla. Sin ninguno de los dos, no hay dato.
    final proximo =
        planta.proximoRiegoServidor ??
        (especie == null
            ? null
            : proximoRiego(
                ultimoRiego: ultimo,
                fechaRegistro: planta.fechaRegistro,
                frecuenciaDias: especie.frecuenciaRiegoDias,
                ahora: widget.ahora,
              ));

    String textoProximo;
    Color? colorProximo;
    if (proximo == null) {
      textoProximo = 'Sin dato';
    } else {
      final dias = diasParaRiego(proximo, widget.ahora);
      if (dias < 0) {
        textoProximo = dias == -1 ? 'Atrasado 1 día' : 'Atrasado ${-dias} días';
        colorProximo = ColoresEstado.de(context).critico;
      } else if (dias == 0) {
        textoProximo = 'Hoy';
        colorProximo = ColoresEstado.de(context).atencion;
      } else {
        textoProximo =
            '${dias == 1 ? 'Mañana' : 'En $dias días'} '
            '(${formatoFecha(proximo)})';
      }
    }

    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
              child: Text('Riego', style: tema.textTheme.titleMedium),
            ),
            ListTile(
              leading: const Icon(Icons.water_drop_outlined),
              title: const Text('Último riego'),
              subtitle: Text(textoUltimo, key: const Key('riego_ultimo')),
            ),
            ListTile(
              leading: Icon(Icons.event_repeat, color: colorProximo),
              title: const Text('Próximo riego'),
              subtitle: Text(
                textoProximo,
                key: const Key('riego_proximo'),
                style: TextStyle(color: colorProximo),
              ),
            ),
            if (especie != null)
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                child: Text(
                  '${especie.nombreComun}: cada '
                  '${especie.frecuenciaRiegoDias} días.',
                  style: tema.textTheme.bodySmall,
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
              child: FilledButton.icon(
                key: const Key('riego_registrar'),
                onPressed: _guardando ? null : _registrar,
                icon: const Icon(Icons.opacity),
                label: const Text('Registrar riego'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
