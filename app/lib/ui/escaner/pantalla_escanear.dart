import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:plantas_app/dominio/etiqueta.dart';
import 'package:plantas_app/ui/escaner/escaner_camara.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Escáner que usa la app. Las pruebas lo cambian por uno falso y lo
/// regresan al terminar; la app nunca lo cambia.
ConstructorEscaner constructorEscaner = ({
  required alDetectar,
  required alFallar,
}) => EscanerCamara(alDetectar: alDetectar, alFallar: alFallar);

/// `true` donde hay escáner con cámara: Android, iOS y web. En escritorio
/// (Windows, Linux, macOS) se usa el comportamiento alternativo: escribir el
/// código de la etiqueta.
bool camaraSoportada() =>
    kIsWeb ||
    defaultTargetPlatform == TargetPlatform.android ||
    defaultTargetPlatform == TargetPlatform.iOS;

/// Escanear la etiqueta QR de una planta para abrir su detalle.
///
/// Nunca se queda "rota": si no hay cámara, si se niega el permiso o si la
/// cámara falla, cambia a escribir el código a mano y explica por qué.
///
/// Stateful: recuerda si hubo un problema con la cámara, si el usuario eligió
/// escribir el código y el último error.
class PantallaEscanear extends StatefulWidget {
  const PantallaEscanear({super.key});

  @override
  State<PantallaEscanear> createState() => _PantallaEscanearState();
}

class _PantallaEscanearState extends State<PantallaEscanear> {
  late final bool _conCamara = camaraSoportada();
  ProblemaCamara? _problema;
  bool _manual = false;
  String? _error;
  bool _abriendo = false;

  /// Al volver a intentar con la cámara se crea un escáner nuevo.
  int _intento = 0;

  bool get _usandoCamara => _conCamara && _problema == null && !_manual;

  void _usarCodigo(String texto, {required bool manual}) {
    if (_abriendo) return; // la cámara puede leer el mismo QR varias veces
    final id = plantaIdDeEtiqueta(texto, permitirSoloId: manual);
    if (id == null) {
      setState(() => _error = 'Ese código no es una etiqueta de planta.');
      return;
    }
    if (AlcancePlantas.de(context).buscar(id) == null) {
      setState(() => _error = 'No encontramos esa planta entre las tuyas.');
      return;
    }
    _abriendo = true;
    context.go(Rutas.detallePlanta(id));
  }

  String get _motivo {
    if (!_conCamara) {
      return 'En escritorio no se usa la cámara. Escribe el código que '
          'aparece debajo del QR de la etiqueta.';
    }
    return switch (_problema) {
      ProblemaCamara.permisoDenegado =>
        kIsWeb
            ? 'No diste permiso para usar la cámara. Puedes escribir el '
                  'código, o permitir la cámara desde el candado de la barra '
                  'de direcciones y volver a intentar.'
            : 'No diste permiso para usar la cámara. Puedes escribir el '
                  'código, o darlo en Ajustes > Apps > plantas_app > '
                  'Permisos > Cámara y volver a intentar.',
      ProblemaCamara.noDisponible =>
        'Este dispositivo no tiene una cámara disponible. Escribe el código '
            'de la etiqueta.',
      ProblemaCamara.otro =>
        'No se pudo abrir la cámara. Escribe el código de la etiqueta.',
      null => 'Escribe el código que aparece debajo del QR de la etiqueta.',
    };
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Escanear etiqueta')),
      body: SafeArea(
        child: _usandoCamara ? _vistaCamara(context) : _vistaManual(context),
      ),
    );
  }

  Widget _vistaCamara(BuildContext context) {
    final colores = Theme.of(context).colorScheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: Stack(
            fit: StackFit.expand,
            children: [
              KeyedSubtree(
                key: ValueKey(_intento),
                child: constructorEscaner(
                  alDetectar: (texto) => _usarCodigo(texto, manual: false),
                  alFallar: (problema) => setState(() => _problema = problema),
                ),
              ),
              // Recuadro guía para apuntar al QR.
              IgnorePointer(
                child: Center(
                  child: Container(
                    width: 220,
                    height: 220,
                    decoration: BoxDecoration(
                      border: Border.all(color: colores.primary, width: 3),
                      borderRadius: BorderRadius.circular(16),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              Text(
                _error ?? 'Apunta la cámara al QR de la etiqueta.',
                key: const Key('escanear_mensaje'),
                textAlign: TextAlign.center,
                style: _error == null ? null : TextStyle(color: colores.error),
              ),
              const SizedBox(height: 8),
              TextButton.icon(
                key: const Key('escanear_manual'),
                onPressed: () => setState(() {
                  _manual = true;
                  _error = null;
                }),
                icon: const Icon(Icons.keyboard),
                label: const Text('Escribir el código'),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _vistaManual(BuildContext context) {
    final permisoNegado = _problema == ProblemaCamara.permisoDenegado;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 480),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Icon(
                permisoNegado ? Icons.no_photography_outlined : Icons.qr_code_2,
                size: 56,
                color: Theme.of(context).colorScheme.primary,
              ),
              const SizedBox(height: 12),
              Text(
                _motivo,
                key: const Key('escanear_motivo'),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 20),
              _EntradaManual(
                error: _error,
                alEnviar: (texto) => _usarCodigo(texto, manual: true),
              ),
              if (_conCamara) ...[
                const SizedBox(height: 8),
                TextButton.icon(
                  key: const Key('escanear_camara'),
                  onPressed: () => setState(() {
                    _problema = null;
                    _manual = false;
                    _error = null;
                    _intento++;
                  }),
                  icon: const Icon(Icons.qr_code_scanner),
                  label: Text(
                    permisoNegado
                        ? 'Ya di el permiso: usar la cámara'
                        : 'Usar la cámara',
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Campo para escribir el código de la etiqueta.
///
/// Stateful por la llave del formulario y el controlador de texto.
class _EntradaManual extends StatefulWidget {
  const _EntradaManual({required this.error, required this.alEnviar});

  final String? error;
  final ValueChanged<String> alEnviar;

  @override
  State<_EntradaManual> createState() => _EntradaManualState();
}

class _EntradaManualState extends State<_EntradaManual> {
  final _formKey = GlobalKey<FormState>();
  final _codigo = TextEditingController();

  @override
  void dispose() {
    _codigo.dispose();
    super.dispose();
  }

  void _enviar() {
    if (!_formKey.currentState!.validate()) return;
    widget.alEnviar(_codigo.text);
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextFormField(
            key: const Key('escanear_codigo'),
            controller: _codigo,
            autocorrect: false,
            maxLength: largoMaximoEtiqueta,
            validator: validarCodigoEtiqueta,
            onFieldSubmitted: (_) => _enviar(),
            decoration: InputDecoration(
              labelText: 'Código de la etiqueta',
              hintText: '${prefijoEtiqueta}1234abcd-...',
              border: const OutlineInputBorder(),
              // Errores que no son de formato (planta que no es tuya).
              errorText: widget.error,
            ),
          ),
          const SizedBox(height: 12),
          FilledButton(
            key: const Key('escanear_buscar'),
            onPressed: _enviar,
            child: const Text('Abrir planta'),
          ),
        ],
      ),
    );
  }
}
