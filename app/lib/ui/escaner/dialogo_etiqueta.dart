import 'package:flutter/material.dart';
import 'package:plantas_app/dominio/etiqueta.dart';
import 'package:qr_flutter/qr_flutter.dart';

/// Muestra la etiqueta QR de una planta: para imprimirla y pegarla en la
/// maceta. Debajo va el código en texto, para quien no pueda escanear
/// (escritorio o sin permiso de cámara).
Future<void> mostrarEtiqueta(
  BuildContext context, {
  required String plantaId,
  required String apodo,
}) => showDialog<void>(
  context: context,
  builder: (contexto) {
    final codigo = codigoDeEtiqueta(plantaId);
    return AlertDialog(
      title: Text('Etiqueta de $apodo'),
      // Ancho fijo: AlertDialog pregunta el ancho de su contenido antes de
      // acomodarlo, y QrImageView no puede contestarlo (calcula su tamaño con
      // el espacio que le dan). Con un ancho fijo ya no hace falta preguntar.
      content: SizedBox(
        width: 280,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Fondo blanco siempre: un QR se lee mal sobre fondo oscuro.
              Container(
                color: Colors.white,
                padding: const EdgeInsets.all(8),
                child: SizedBox.square(
                  dimension: 200,
                  child: QrImageView(
                    key: const Key('etiqueta_qr'),
                    data: codigo,
                    backgroundColor: Colors.white,
                  ),
                ),
              ),
              const SizedBox(height: 12),
              SelectableText(
                codigo,
                key: const Key('etiqueta_codigo'),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 8),
              const Text(
                'Imprímela y pégala en la maceta: al escanearla se abre esta '
                'planta.',
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(contexto),
          child: const Text('Cerrar'),
        ),
      ],
    );
  },
);
