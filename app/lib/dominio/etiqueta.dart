/// Etiquetas QR de las plantas (capa de dominio, Dart puro).
///
/// El QR de una planta contiene `skibidis-planta:<planta_id>`. Lo que se lee
/// de un QR es ENTRADA NO CONFIABLE (cualquiera puede imprimir un QR), así
/// que se valida estrictamente:
/// - solo se acepta este formato; un QR con una URL u otro texto se rechaza
///   y la app NUNCA abre direcciones que vengan en un QR;
/// - el id solo puede tener letras, números y guiones (como un UUID);
/// - hay un largo máximo, para no procesar textos enormes.
///
/// Que el formato sea válido no basta: la pantalla además revisa que la
/// planta sea del usuario antes de abrirla.
library;

const prefijoEtiqueta = 'skibidis-planta:';

/// Largo máximo del contenido de un QR que se acepta.
const largoMaximoEtiqueta = 120;

final _formatoId = RegExp(r'^[0-9A-Za-z-]{1,64}$');

/// Texto que va dentro del QR de una planta.
String codigoDeEtiqueta(String plantaId) => '$prefijoEtiqueta$plantaId';

/// Id de la planta a partir del texto de una etiqueta, o `null` si no es una
/// etiqueta válida.
///
/// Con [permitirSoloId] (al escribir a mano) también se acepta el id sin el
/// prefijo, para no obligar a escribirlo.
String? plantaIdDeEtiqueta(String? texto, {bool permitirSoloId = false}) {
  final t = texto?.trim() ?? '';
  if (t.isEmpty || t.length > largoMaximoEtiqueta) return null;
  final String id;
  if (t.startsWith(prefijoEtiqueta)) {
    id = t.substring(prefijoEtiqueta.length);
  } else if (permitirSoloId) {
    id = t;
  } else {
    return null;
  }
  return _formatoId.hasMatch(id) ? id : null;
}

/// Validación del campo "código de la etiqueta" (entrada manual).
String? validarCodigoEtiqueta(String? texto) {
  if ((texto ?? '').trim().isEmpty) return 'Escribe el código de la etiqueta.';
  if (plantaIdDeEtiqueta(texto, permitirSoloId: true) == null) {
    return 'Ese código no es una etiqueta de planta.';
  }
  return null;
}
