import 'package:flutter/material.dart';

/// Campo de contraseña reutilizable con botón para mostrarla u ocultarla.
///
/// Es Stateful porque recuerda si la contraseña está visible (`_oculta`).
class CampoPassword extends StatefulWidget {
  const CampoPassword({
    super.key,
    required this.controller,
    required this.etiqueta,
    required this.validator,
    this.textInputAction,
    this.onFieldSubmitted,
    this.autofillHints,
  });

  final TextEditingController controller;
  final String etiqueta;
  final FormFieldValidator<String> validator;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onFieldSubmitted;
  final Iterable<String>? autofillHints;

  @override
  State<CampoPassword> createState() => _CampoPasswordState();
}

class _CampoPasswordState extends State<CampoPassword> {
  bool _oculta = true;

  @override
  Widget build(BuildContext context) {
    return TextFormField(
      controller: widget.controller,
      obscureText: _oculta,
      enableSuggestions: false,
      autocorrect: false,
      validator: widget.validator,
      textInputAction: widget.textInputAction,
      onFieldSubmitted: widget.onFieldSubmitted,
      autofillHints: widget.autofillHints,
      decoration: InputDecoration(
        labelText: widget.etiqueta,
        border: const OutlineInputBorder(),
        suffixIcon: IconButton(
          icon: Icon(_oculta ? Icons.visibility : Icons.visibility_off),
          tooltip: _oculta ? 'Mostrar contraseña' : 'Ocultar contraseña',
          onPressed: () => setState(() => _oculta = !_oculta),
        ),
      ),
    );
  }
}
