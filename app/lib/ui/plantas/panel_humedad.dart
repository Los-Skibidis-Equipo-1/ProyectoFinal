import 'package:flutter/material.dart';

import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/ui/tema.dart';

/// Sección de humedad del detalle: indicador de hidratación, gráfica y
/// alertas de humedad.
///
/// Acuerdo de sensores opcionales (2026-11-27): si la planta no tiene sensor,
/// estas funciones se **deshabilitan sin ocultarse**, con un mensaje claro.
/// Si el sensor no manda lecturas recientes, se avisa que no responde.
class PanelHumedad extends StatefulWidget {
  const PanelHumedad({
    super.key,
    required this.planta,
    required this.especie,
    required this.ahora,
  });

  final Planta planta;
  final Especie? especie;
  final DateTime ahora;

  @override
  State<PanelHumedad> createState() => _PanelHumedadState();
}

class _PanelHumedadState extends State<PanelHumedad> {
  bool _alertas = true;

  @override
  Widget build(BuildContext context) {
    final estado = widget.planta.estadoSensor(widget.ahora);
    final tema = Theme.of(context);
    final conDatos = estado == EstadoSensor.conDatos;
    final sinSensor = estado == EstadoSensor.sinSensor;

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('Humedad', style: tema.textTheme.titleMedium),
            const SizedBox(height: 12),
            _Aviso(estado: estado, planta: widget.planta, ahora: widget.ahora),
            const SizedBox(height: 12),
            // Indicador de hidratación: activo solo con datos recientes.
            _IndicadorHidratacion(
              habilitado: conDatos,
              humedad: widget.planta.humedadActual,
              especie: widget.especie,
            ),
            const SizedBox(height: 12),
            // Gráfica: se muestra el espacio, deshabilitado si no hay datos.
            _EspacioGrafica(habilitado: conDatos),
            const SizedBox(height: 4),
            // Alertas de humedad: solo existen si hay sensor.
            SwitchListTile(
              key: const Key('detalle_alertas_humedad'),
              contentPadding: EdgeInsets.zero,
              title: const Text('Alertas de humedad'),
              subtitle: Text(
                sinSensor
                    ? 'No disponible: la planta no tiene sensor.'
                    : 'Avisar si la humedad sale del rango ideal.',
              ),
              value: !sinSensor && _alertas,
              // onChanged null = deshabilitado (se ve gris, no se oculta).
              onChanged: sinSensor
                  ? null
                  : (valor) => setState(() => _alertas = valor),
            ),
          ],
        ),
      ),
    );
  }
}

/// Mensaje según el estado del sensor.
class _Aviso extends StatelessWidget {
  const _Aviso({
    required this.estado,
    required this.planta,
    required this.ahora,
  });

  final EstadoSensor estado;
  final Planta planta;
  final DateTime ahora;

  @override
  Widget build(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    final estados = ColoresEstado.de(context);
    final ultima = planta.fechaUltimaLectura;

    final (icono, fondo, textoColor, texto) = switch (estado) {
      EstadoSensor.sinSensor => (
        Icons.sensors_off,
        colores.surfaceContainerHighest,
        colores.onSurfaceVariant,
        'Esta planta no tiene sensor de humedad. Puedes usar todo lo demás: '
            'riego, cuidados y recordatorios.',
      ),
      EstadoSensor.sinLecturasRecientes => (
        Icons.warning_amber,
        estados.atencionFondo,
        estados.atencionTexto,
        ultima == null
            ? 'El sensor no responde: todavía no ha enviado lecturas.'
            : 'El sensor no responde: la última lectura fue '
                  '${haceCuanto(ultima, ahora)}.',
      ),
      EstadoSensor.conDatos => (
        Icons.sensors,
        estados.optimoFondo,
        estados.optimoTexto,
        'Sensor activo. Última lectura ${haceCuanto(ultima!, ahora)}.',
      ),
    };

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: fondo,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icono, color: textoColor),
          const SizedBox(width: 12),
          // Expanded: el texto largo se acomoda en varias líneas en lugar de
          // desbordar a la derecha en un teléfono angosto.
          Expanded(
            child: Text(texto, style: TextStyle(color: textoColor)),
          ),
        ],
      ),
    );
  }
}

class _IndicadorHidratacion extends StatelessWidget {
  const _IndicadorHidratacion({
    required this.habilitado,
    required this.humedad,
    required this.especie,
  });

  final bool habilitado;
  final double? humedad;
  final Especie? especie;

  @override
  Widget build(BuildContext context) {
    final tema = Theme.of(context);
    final valor = humedad;
    final rango = especie;

    final estados = ColoresEstado.de(context);
    String texto;
    // Color de la barra: verde si está en el rango ideal, coral si está
    // seca o encharcada; sin rango conocido, el color normal del tema.
    Color? colorBarra;
    if (!habilitado || valor == null) {
      texto = 'Hidratación: sin dato';
    } else {
      // Sin especie o sin rango ideal (la API aún no lo manda): solo el %.
      final hidratacion = rango?.hidratacion(valor);
      if (rango == null || hidratacion == null) {
        texto = 'Humedad: ${valor.round()} %';
      } else {
        final estado = switch (hidratacion) {
          Hidratacion.seca => 'Seca',
          Hidratacion.ideal => 'Ideal',
          Hidratacion.encharcada => 'Encharcada',
        };
        colorBarra = hidratacion == Hidratacion.ideal
            ? estados.optimo
            : estados.critico;
        texto =
            'Humedad: ${valor.round()} % · $estado '
            '(ideal ${rango.humedadIdealMin!.round()}–'
            '${rango.humedadIdealMax!.round()} %)';
      }
    }

    // Opacity: deshabilitado se ve tenue, pero sigue ahí.
    return Opacity(
      opacity: habilitado ? 1 : 0.38,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(texto, style: tema.textTheme.bodyLarge),
          const SizedBox(height: 8),
          LinearProgressIndicator(
            value: habilitado && valor != null ? valor / 100 : 0,
            color: colorBarra,
            minHeight: 8,
            borderRadius: BorderRadius.circular(4),
          ),
        ],
      ),
    );
  }
}

class _EspacioGrafica extends StatelessWidget {
  const _EspacioGrafica({required this.habilitado});

  final bool habilitado;

  @override
  Widget build(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    return Opacity(
      opacity: habilitado ? 1 : 0.38,
      child: Container(
        height: 120,
        alignment: Alignment.center,
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          border: Border.all(color: colores.outlineVariant),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.show_chart),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                habilitado
                    ? 'Gráfica de humedad (llega con la integración a la API)'
                    : 'Gráfica de humedad no disponible',
                textAlign: TextAlign.center,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
