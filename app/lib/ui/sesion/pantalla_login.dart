import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/ui/comunes/campo_password.dart';
import 'package:plantas_app/ui/comunes/marco_formulario.dart';
import 'package:plantas_app/dominio/validaciones.dart';
import 'package:plantas_app/ui/rutas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Inicio de sesión (la Vista en MVVM).
///
/// La pantalla solo valida el formulario y le pide la acción al
/// [ControladorSesion]; no sabe si del otro lado hay memoria o la API.
///
/// Stateful porque guarda cosas que solo le importan a esta pantalla: la llave
/// del formulario, los controladores de texto y el mensaje de error.
class PantallaLogin extends StatefulWidget {
  const PantallaLogin({super.key});

  @override
  State<PantallaLogin> createState() => _PantallaLoginState();
}

class _PantallaLoginState extends State<PantallaLogin> {
  final _formKey = GlobalKey<FormState>();
  final _correo = TextEditingController();
  final _password = TextEditingController();
  String? _error;

  @override
  void dispose() {
    _correo.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _entrar() async {
    // validate() ejecuta el validator de cada campo y muestra sus errores.
    // Si alguno falla, devuelve false y no se hace nada más.
    if (!_formKey.currentState!.validate()) return;
    final sesion = AlcanceSesion.de(context);
    setState(() => _error = null);

    final resultado = await sesion.iniciarSesion(
      correo: _correo.text.trim(),
      password: _password.text,
    );

    // Después de un await la pantalla pudo cerrarse. Si salió bien, el router
    // ya mandó a /inicio y esta pantalla no existe; no hay nada que hacer.
    if (!mounted) return;
    switch (resultado) {
      case Exito():
        break;
      case Fallo(:final mensaje):
        setState(() => _error = mensaje);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ocupado = AlcanceSesion.de(context).ocupado;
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
              if (_error != null) ...[
                const SizedBox(height: 16),
                Text(
                  _error!,
                  key: const Key('login_error'),
                  style: TextStyle(color: Theme.of(context).colorScheme.error),
                ),
              ],
              const SizedBox(height: 24),
              FilledButton(
                key: const Key('login_entrar'),
                // Mientras se espera la respuesta, el botón se desactiva para
                // no mandar la solicitud dos veces.
                onPressed: ocupado ? null : _entrar,
                child: ocupado
                    ? const SizedBox.square(
                        dimension: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Entrar'),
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
