import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:plantas_app/ui/comunes/marco_formulario.dart';
import 'package:plantas_app/dominio/validaciones.dart';
import 'package:plantas_app/ui/comunes/formato.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/catalogos.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Formulario de alta de planta. Pide los campos de `PlantaEntrada` de la API.
///
/// No pide nada del sensor: los sensores se registran aparte, así que la
/// planta nueva empieza sin sensor y se puede usar completa.
///
/// Stateful porque guarda lo que se está capturando (controladores de texto,
/// especie, tipo de espacio, fecha) y si se está guardando.
class PantallaNuevaPlanta extends StatefulWidget {
  const PantallaNuevaPlanta({super.key});

  @override
  State<PantallaNuevaPlanta> createState() => _PantallaNuevaPlantaState();
}

class _PantallaNuevaPlantaState extends State<PantallaNuevaPlanta> {
  final _formKey = GlobalKey<FormState>();
  final _apodo = TextEditingController();
  final _ubicacion = TextEditingController();
  final _fechaTexto = TextEditingController();
  int? _especieId;
  String? _tipoEspacio;
  DateTime? _fecha;

  /// Mientras se guarda, el botón se desactiva para no guardar dos veces.
  bool _guardando = false;

  @override
  void dispose() {
    _apodo.dispose();
    _ubicacion.dispose();
    _fechaTexto.dispose();
    super.dispose();
  }

  Future<void> _elegirFecha() async {
    final hoy = DateTime.now();
    final elegida = await showDatePicker(
      context: context,
      initialDate: _fecha ?? hoy,
      firstDate: DateTime(1950),
      lastDate: hoy, // el calendario no deja elegir fechas futuras
    );
    // Después de un await la pantalla pudo cerrarse: hay que revisarlo.
    if (elegida == null || !mounted) return;
    setState(() {
      _fecha = elegida;
      _fechaTexto.text = formatoFecha(elegida);
    });
  }

  Future<void> _guardar() async {
    if (!_formKey.currentState!.validate()) return;
    final ubicacion = _ubicacion.text.trim();
    setState(() => _guardando = true);

    final resultado = await AlcancePlantas.de(context).agregar(
      NuevaPlanta(
        especieId: _especieId!,
        apodo: _apodo.text.trim(),
        tipoEspacio: _tipoEspacio!,
        ubicacion: ubicacion.isEmpty ? null : ubicacion,
        fechaAdquisicion: _fecha,
      ),
    );

    if (!mounted) return;
    setState(() => _guardando = false);
    switch (resultado) {
      case Exito(valor: final planta):
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Se agregó "${planta.apodo}".')));
        context.go(Rutas.detallePlanta(planta.id));
      case Fallo(:final mensaje):
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(mensaje)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final especies = AlcancePlantas.de(context).especies;
    const espacio = SizedBox(height: 16);

    return MarcoFormulario(
      titulo: 'Agregar planta',
      child: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextFormField(
              key: const Key('planta_apodo'),
              controller: _apodo,
              textCapitalization: TextCapitalization.sentences,
              textInputAction: TextInputAction.next,
              validator: validarApodo,
              decoration: const InputDecoration(
                labelText: 'Apodo',
                hintText: 'Por ejemplo: Pothos de la sala',
                border: OutlineInputBorder(),
              ),
            ),
            espacio,
            DropdownButtonFormField<int>(
              key: const Key('planta_especie'),
              isExpanded: true,
              validator: (_) => validarEspecie(_especieId),
              onChanged: (valor) => setState(() => _especieId = valor),
              decoration: const InputDecoration(
                labelText: 'Especie',
                border: OutlineInputBorder(),
              ),
              items: [
                for (final especie in especies)
                  DropdownMenuItem(
                    value: especie.id,
                    child: Text(especie.nombreComun),
                  ),
              ],
            ),
            espacio,
            DropdownButtonFormField<String>(
              key: const Key('planta_espacio'),
              isExpanded: true,
              validator: (_) => validarTipoEspacio(_tipoEspacio),
              onChanged: (valor) => setState(() => _tipoEspacio = valor),
              decoration: const InputDecoration(
                labelText: 'Tipo de espacio',
                border: OutlineInputBorder(),
              ),
              items: [
                for (final (valor, etiqueta) in tiposEspacio)
                  DropdownMenuItem(value: valor, child: Text(etiqueta)),
              ],
            ),
            espacio,
            TextFormField(
              key: const Key('planta_ubicacion'),
              controller: _ubicacion,
              textCapitalization: TextCapitalization.sentences,
              validator: validarUbicacion,
              maxLines: 2,
              decoration: const InputDecoration(
                labelText: 'Ubicación (opcional)',
                hintText: 'Por ejemplo: repisa junto a la ventana',
                border: OutlineInputBorder(),
              ),
            ),
            espacio,
            TextFormField(
              key: const Key('planta_fecha'),
              controller: _fechaTexto,
              readOnly: true,
              onTap: _elegirFecha,
              validator: (_) => validarFechaAdquisicion(_fecha, DateTime.now()),
              decoration: const InputDecoration(
                labelText: 'Fecha de adquisición (opcional)',
                suffixIcon: Icon(Icons.calendar_today_outlined),
                border: OutlineInputBorder(),
              ),
            ),
            espacio,
            Text(
              'La planta empieza sin sensor de humedad y puedes usarla '
              'completa. Los sensores se registran aparte.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 24),
            FilledButton(
              key: const Key('planta_guardar'),
              onPressed: _guardando ? null : _guardar,
              child: _guardando
                  ? const SizedBox.square(
                      dimension: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Guardar planta'),
            ),
          ],
        ),
      ),
    );
  }
}
