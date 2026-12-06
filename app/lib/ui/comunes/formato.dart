/// Formatos de texto para fechas, sin paquetes extra.
library;

String _dos(int n) => n.toString().padLeft(2, '0');

/// `14/03/2025`
String formatoFecha(DateTime fecha) =>
    '${_dos(fecha.day)}/${_dos(fecha.month)}/${fecha.year}';

/// `14/03/2025 08:05`
String formatoFechaHora(DateTime fecha) =>
    '${formatoFecha(fecha)} ${_dos(fecha.hour)}:${_dos(fecha.minute)}';

/// `hace 10 min`, `hace 3 h`, `hace 2 días`...
String haceCuanto(DateTime momento, DateTime ahora) {
  final pasado = ahora.difference(momento);
  if (pasado.inMinutes < 1) return 'hace un momento';
  if (pasado.inMinutes < 60) return 'hace ${pasado.inMinutes} min';
  if (pasado.inHours < 24) return 'hace ${pasado.inHours} h';
  final dias = pasado.inDays;
  return dias == 1 ? 'hace 1 día' : 'hace $dias días';
}
