import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../formularios/campo_password.dart';
import '../formularios/marco_formulario.dart';
import '../formularios/validadores.dart';
import '../rutas/rutas.dart';
import '../sesion/sesion.dart';

/// Inicio de sesión con validación.
///
/// En C4 se valida el formulario y, si es válido, se abre la sesión simulada.
/// El envío a la API (`POST /sesion`) llega con la integración.
class PantallaLogin extends StatefulWidget {
  const PantallaLogin({super.key});

  @override
  State<PantallaLogin> createState() => _PantallaLoginState();
}

class _PantallaLoginState extends State<PantallaLogin> {
  final _formKey = GlobalKey<FormState>();
  final _correo = TextEditingController();
  final _password = TextEditingController();

  @override
  void dispose() {
    _correo.dispose();
    _password.dispose();
    super.dispose();
  }

  void _entrar() {
    // validate() ejecuta el validator de cada campo y muestra sus errores.
    // Si alguno falla, devuelve false y no se hace nada más.
    if (!_formKey.currentState!.validate()) return;
    AlcanceSesion.de(context).iniciar(correo: _correo.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    return MarcoFormulario(
      titulo: 'Iniciar sesión',
      child: Form(
        key: _formKey,
        // Después de que el usuario toca un campo, su error se actualiza
        // mientras escribe.
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: AutofillGroup(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                key: const Key('login_correo'),
                controller: _correo,
                keyboardType: TextInputType.emailAddress,
                autocorrect: false,
                autofillHints: const [AutofillHints.email],
                textInputAction: TextInputAction.next,
                validator: validarCorreo,
                decoration: const InputDecoration(
                  labelText: 'Correo',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 16),
              CampoPassword(
                key: const Key('login_password'),
                controller: _password,
                etiqueta: 'Contraseña',
                validator: validarPasswordSesion,
                textInputAction: TextInputAction.done,
                onFieldSubmitted: (_) => _entrar(),
                autofillHints: const [AutofillHints.password],
              ),
              const SizedBox(height: 24),
              FilledButton(
                key: const Key('login_entrar'),
                onPressed: _entrar,
                child: const Text('Entrar'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () => context.go(Rutas.registro),
                child: const Text('Crear cuenta'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
