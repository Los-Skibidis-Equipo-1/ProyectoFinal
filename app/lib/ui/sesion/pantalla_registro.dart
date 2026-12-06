import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/usuario.dart';
import 'package:plantas_app/ui/comunes/campo_password.dart';
import 'package:plantas_app/dominio/catalogos.dart';
import 'package:plantas_app/ui/comunes/marco_formulario.dart';
import 'package:plantas_app/dominio/validaciones.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Registro de cuenta con validación. Pide los mismos campos que
/// `RegistroEntrada` de la API: nombre, apellidos, correo, estado y contraseña.
///
/// La pantalla valida y le pide el registro al [ControladorSesion]. Hoy lo
/// guarda la implementación en memoria; con la API será `POST /registro`.
class PantallaRegistro extends StatefulWidget {
  const PantallaRegistro({super.key});

  @override
  State<PantallaRegistro> createState() => _PantallaRegistroState();
}

class _PantallaRegistroState extends State<PantallaRegistro> {
  final _formKey = GlobalKey<FormState>();
  final _nombre = TextEditingController();
  final _apellidos = TextEditingController();
  final _correo = TextEditingController();
  final _password = TextEditingController();
  final _confirmacion = TextEditingController();
  int? _estadoId;

  @override
  void dispose() {
    _nombre.dispose();
    _apellidos.dispose();
    _correo.dispose();
    _password.dispose();
    _confirmacion.dispose();
    super.dispose();
  }

  Future<void> _crearCuenta() async {
    if (!_formKey.currentState!.validate()) return;
    final sesion = AlcanceSesion.de(context);

    final resultado = await sesion.registrar(
      NuevoUsuario(
        nombre: _nombre.text.trim(),
        apellidos: _apellidos.text.trim(),
        correo: _correo.text.trim(),
        password: _password.text,
        estadoId: _estadoId!,
      ),
    );

    if (!mounted) return;
    final aviso = switch (resultado) {
      Exito() => 'Cuenta creada. Ya puedes iniciar sesión.',
      Fallo(:final mensaje) => mensaje,
    };
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(aviso)));
    if (resultado is Exito) context.go(Rutas.login);
  }

  @override
  Widget build(BuildContext context) {
    final ocupado = AlcanceSesion.de(context).ocupado;
    const espacio = SizedBox(height: 16);
    return MarcoFormulario(
      titulo: 'Crear cuenta',
      child: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: AutofillGroup(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                key: const Key('registro_nombre'),
                controller: _nombre,
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.givenName],
                textInputAction: TextInputAction.next,
                validator: validarNombre,
                decoration: const InputDecoration(
                  labelText: 'Nombre',
                  border: OutlineInputBorder(),
                ),
              ),
              espacio,
              TextFormField(
                key: const Key('registro_apellidos'),
                controller: _apellidos,
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.familyName],
                textInputAction: TextInputAction.next,
                validator: validarApellidos,
                decoration: const InputDecoration(
                  labelText: 'Apellidos',
                  border: OutlineInputBorder(),
                ),
              ),
              espacio,
              TextFormField(
                key: const Key('registro_correo'),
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
              espacio,
              DropdownButtonFormField<int>(
                key: const Key('registro_estado'),
                isExpanded: true,
                validator: (_) => validarEstado(_estadoId),
                onChanged: (valor) => setState(() => _estadoId = valor),
                decoration: const InputDecoration(
                  labelText: 'Estado donde vives',
                  helperText: 'Define en qué región se guardan tus datos.',
                  border: OutlineInputBorder(),
                ),
                items: [
                  for (final (id, nombre) in estadosMexico)
                    DropdownMenuItem(value: id, child: Text(nombre)),
                ],
              ),
              espacio,
              CampoPassword(
                key: const Key('registro_password'),
                controller: _password,
                etiqueta: 'Contraseña',
                validator: validarPasswordNueva,
                textInputAction: TextInputAction.next,
                autofillHints: const [AutofillHints.newPassword],
              ),
              espacio,
              CampoPassword(
                key: const Key('registro_confirmacion'),
                controller: _confirmacion,
                etiqueta: 'Repite la contraseña',
                validator: (valor) =>
                    validarConfirmacion(valor, _password.text),
                textInputAction: TextInputAction.done,
                onFieldSubmitted: (_) => _crearCuenta(),
              ),
              const SizedBox(height: 24),
              FilledButton(
                key: const Key('registro_crear'),
                onPressed: ocupado ? null : _crearCuenta,
                child: const Text('Crear cuenta'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () => context.go(Rutas.login),
                child: const Text('Ya tengo cuenta'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
