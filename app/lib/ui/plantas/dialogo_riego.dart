import 'package:flutter/material.dart';
import 'package:plantas_app/dominio/riego.dart';
import 'package:plantas_app/ui/comunes/formato.dart';

/// Abre el formulario de riego. Devuelve el riego capturado, o `null` si se
/// canceló.
Future<NuevoRiego?> pedirRiego(BuildContext context) => showDialog<NuevoRiego>(
  context: context,
  builder: (_) => const DialogoRiego(),
);

/// Formulario de riego: cantidad de agua (opcional) y fecha (por defecto,
/// ahora).
///
/// Stateful porque guarda lo que se está capturando: la llave del formulario,
/// el texto de la cantidad y la fecha elegida.
class DialogoRiego extends StatefulWidget {
  const DialogoRiego({super.key});

  @override
  State<DialogoRiego> createState() => _DialogoRiegoState();
}

class _DialogoRiegoState extends State<DialogoRiego> {
  final _formKey = GlobalKey<FormState>();
  final _cantidad = TextEditingController();
  final _fechaTexto = TextEditingController();
  late DateTime _fecha;

  @override
  void initState() {
    super.initState();
    _fecha = DateTime.now();
    _fechaTexto.text = 'Hoy (${formatoFecha(_fecha)})';
  }

  @override
  void dispose() {
    _cantidad.dispose();
    _fechaTexto.dispose();
    super.dispose();
  }

  Future<void> _elegirFecha() async {
    final ahora = DateTime.now();
    final elegida = await showDatePicker(
      context: context,
      initialDate: _fecha,
      firstDate: ahora.subtract(const Duration(days: 365)),
      lastDate: ahora,
    );
    if (elegida == null || !mounted) return;
    final esHoy = diasParaRiego(elegida, ahora) == 0;
    setState(() {
      // Hoy: la hora actual. Otro día: mediodía, para que no quede "en el
      // futuro" por la hora ni cambie de día por la zona horaria.
      _fecha = esHoy
          ? ahora
          : DateTime(elegida.year, elegida.month, elegida.day, 12);
      _fechaTexto.text = esHoy
          ? 'Hoy (${formatoFecha(_fecha)})'
          : formatoFecha(_fecha);
    });
  }

  void _guardar() {
    if (!_formKey.currentState!.validate()) return;
    final texto = _cantidad.text.trim();
    Navigator.pop(
      context,
      NuevoRiego(
        fecha: _fecha,
        cantidadMl: texto.isEmpty ? null : int.parse(texto),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Registrar riego'),
      // SingleChildScrollView: con el teclado abierto en un teléfono, el
      // diálogo se desplaza en lugar de desbordar.
      content: SingleChildScrollView(
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteraction,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              TextFormField(
                key: const Key('riego_cantidad'),
                controller: _cantidad,
                keyboardType: TextInputType.number,
                validator: validarCantidadMl,
                decoration: const InputDecoration(
                  labelText: 'Cantidad de agua (opcional)',
                  suffixText: 'ml',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const Key('riego_fecha'),
                controller: _fechaTexto,
                readOnly: true,
                onTap: _elegirFecha,
                validator: (_) => validarFechaRiego(_fecha, DateTime.now()),
                decoration: const InputDecoration(
                  labelText: 'Fecha',
                  suffixIcon: Icon(Icons.calendar_today_outlined),
                  border: OutlineInputBorder(),
                ),
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          key: const Key('riego_cancelar'),
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancelar'),
        ),
        FilledButton(
          key: const Key('riego_guardar'),
          onPressed: _guardar,
          child: const Text('Guardar'),
        ),
      ],
    );
  }
}
