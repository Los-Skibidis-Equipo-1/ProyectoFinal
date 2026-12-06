import 'package:flutter/material.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

/// Por qué no se pudo usar la cámara.
enum ProblemaCamara {
  /// El usuario negó el permiso (en Android o en el navegador).
  permisoDenegado,

  /// El dispositivo o el navegador no tienen cámara o no la soportan.
  noDisponible,

  /// Cualquier otro error al abrir la cámara.
  otro,
}

/// Firma del widget que escanea. La pantalla recibe uno de estos para que las
/// pruebas puedan usar un escáner falso (la cámara real no existe en una
/// prueba).
typedef ConstructorEscaner = Widget Function({
  required ValueChanged<String> alDetectar,
  required ValueChanged<ProblemaCamara> alFallar,
});

/// Escáner real con la cámara (`mobile_scanner`). Solo lee códigos QR.
///
/// El permiso lo pide `mobile_scanner` al abrir la cámara. Si se niega, NO
/// lanza una excepción a la app: llega a `errorBuilder`, y aquí se convierte
/// en un [ProblemaCamara] para que la pantalla cambie a escribir el código.
class EscanerCamara extends StatefulWidget {
  const EscanerCamara({
    super.key,
    required this.alDetectar,
    required this.alFallar,
  });

  final ValueChanged<String> alDetectar;
  final ValueChanged<ProblemaCamara> alFallar;

  @override
  State<EscanerCamara> createState() => _EscanerCamaraState();
}

class _EscanerCamaraState extends State<EscanerCamara> {
  final _controlador = MobileScannerController(
    formats: const [BarcodeFormat.qrCode],
  );
  bool _falloAvisado = false;

  @override
  void dispose() {
    _controlador.dispose();
    super.dispose();
  }

  void _avisarFallo(MobileScannerException error) {
    if (_falloAvisado) return;
    _falloAvisado = true;
    final problema = switch (error.errorCode) {
      MobileScannerErrorCode.permissionDenied => ProblemaCamara.permisoDenegado,
      MobileScannerErrorCode.unsupported => ProblemaCamara.noDisponible,
      _ => ProblemaCamara.otro,
    };
    // errorBuilder corre mientras se dibuja: no se puede cambiar el estado de
    // la pantalla en ese momento, así que se avisa justo después.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) widget.alFallar(problema);
    });
  }

  @override
  Widget build(BuildContext context) {
    return MobileScanner(
      controller: _controlador,
      onDetect: (captura) {
        for (final codigo in captura.barcodes) {
          final texto = codigo.rawValue;
          if (texto != null) {
            widget.alDetectar(texto);
            return;
          }
        }
      },
      errorBuilder: (context, error) {
        _avisarFallo(error);
        return const SizedBox.shrink();
      },
    );
  }
}
