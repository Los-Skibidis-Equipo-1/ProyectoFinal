import 'package:flutter/material.dart';

/// Tema visual de la app: paleta "jardín".
///
/// - Verdes de hoja y salvia, y terracota de maceta, para la marca y la
///   navegación: tranquilos, para que no compitan con los avisos.
/// - Colores de ESTADO (verde, ámbar y coral) que solo aparecen cuando una
///   planta necesita algo. Así, lo que pide atención resalta a la primera.
///
/// Los colores de estado viven en [ColoresEstado], una extensión del tema,
/// para que cada pantalla los pida por su significado ("atención") y no por su
/// valor (#FFB000). Si mañana cambia el ámbar, se cambia aquí y en ningún otro
/// lado.
abstract final class PaletaJardin {
  /// Verde hoja: color principal (botones, selección, enlaces).
  static const hoja = Color(0xFF2E7D4F);

  /// Verde salvia: color secundario (indicador de la barra de navegación).
  static const salvia = Color(0xFF6B8F71);

  /// Terracota, como una maceta de barro: acentos.
  static const terracota = Color(0xFFB8663B);

  /// Fondo claro, crema suave en lugar de blanco puro.
  static const crema = Color(0xFFF6F5EE);
}

/// Qué tan bien está algo de una planta.
enum NivelEstado {
  /// Todo bien: no hace falta hacer nada.
  optimo,

  /// Pronto hará falta algo, o falta un dato (por ejemplo, el sensor no
  /// responde o el riego toca hoy).
  atencion,

  /// Hay que actuar ya (riego atrasado, humedad fuera de rango).
  critico,
}

/// Los tres colores de un nivel: el color (íconos y barras), el fondo (avisos
/// y círculos) y el texto que va sobre ese fondo.
typedef ColoresNivel = ({Color color, Color fondo, Color texto});

/// Colores de estado de las plantas, como extensión del tema (claro y oscuro).
@immutable
class ColoresEstado extends ThemeExtension<ColoresEstado> {
  const ColoresEstado({
    required this.optimo,
    required this.optimoFondo,
    required this.optimoTexto,
    required this.atencion,
    required this.atencionFondo,
    required this.atencionTexto,
    required this.critico,
    required this.criticoFondo,
    required this.criticoTexto,
  });

  final Color optimo;
  final Color optimoFondo;
  final Color optimoTexto;
  final Color atencion;
  final Color atencionFondo;
  final Color atencionTexto;
  final Color critico;
  final Color criticoFondo;
  final Color criticoTexto;

  static const claro = ColoresEstado(
    optimo: Color(0xFF2E7D4F),
    optimoFondo: Color(0xFFD5F0DC),
    optimoTexto: Color(0xFF0B3B1F),
    atencion: Color(0xFFB36B00),
    atencionFondo: Color(0xFFFFE6B0),
    atencionTexto: Color(0xFF462A00),
    critico: Color(0xFFC62828),
    criticoFondo: Color(0xFFFFDAD5),
    criticoTexto: Color(0xFF5B0B0B),
  );

  static const oscuro = ColoresEstado(
    optimo: Color(0xFF7DD99A),
    optimoFondo: Color(0xFF1C4A2C),
    optimoTexto: Color(0xFFC9F2D4),
    atencion: Color(0xFFFFB955),
    atencionFondo: Color(0xFF573800),
    atencionTexto: Color(0xFFFFE2B3),
    critico: Color(0xFFFF8A80),
    criticoFondo: Color(0xFF6B1B1B),
    criticoTexto: Color(0xFFFFDAD5),
  );

  /// Los colores de estado del tema actual. Si el tema no los trae (por
  /// ejemplo, en una prueba que monta un widget con un `MaterialApp` simple),
  /// usa los de fábrica según el brillo, en lugar de fallar.
  static ColoresEstado de(BuildContext context) {
    final tema = Theme.of(context);
    return tema.extension<ColoresEstado>() ??
        (tema.brightness == Brightness.dark ? oscuro : claro);
  }

  /// Los tres colores de [nivel].
  ColoresNivel paraNivel(NivelEstado nivel) => switch (nivel) {
    NivelEstado.optimo => (
      color: optimo,
      fondo: optimoFondo,
      texto: optimoTexto,
    ),
    NivelEstado.atencion => (
      color: atencion,
      fondo: atencionFondo,
      texto: atencionTexto,
    ),
    NivelEstado.critico => (
      color: critico,
      fondo: criticoFondo,
      texto: criticoTexto,
    ),
  };

  @override
  ColoresEstado copyWith({
    Color? optimo,
    Color? optimoFondo,
    Color? optimoTexto,
    Color? atencion,
    Color? atencionFondo,
    Color? atencionTexto,
    Color? critico,
    Color? criticoFondo,
    Color? criticoTexto,
  }) {
    return ColoresEstado(
      optimo: optimo ?? this.optimo,
      optimoFondo: optimoFondo ?? this.optimoFondo,
      optimoTexto: optimoTexto ?? this.optimoTexto,
      atencion: atencion ?? this.atencion,
      atencionFondo: atencionFondo ?? this.atencionFondo,
      atencionTexto: atencionTexto ?? this.atencionTexto,
      critico: critico ?? this.critico,
      criticoFondo: criticoFondo ?? this.criticoFondo,
      criticoTexto: criticoTexto ?? this.criticoTexto,
    );
  }

  @override
  ColoresEstado lerp(ThemeExtension<ColoresEstado>? other, double t) {
    if (other is! ColoresEstado) return this;
    Color mezcla(Color a, Color b) => Color.lerp(a, b, t)!;
    return ColoresEstado(
      optimo: mezcla(optimo, other.optimo),
      optimoFondo: mezcla(optimoFondo, other.optimoFondo),
      optimoTexto: mezcla(optimoTexto, other.optimoTexto),
      atencion: mezcla(atencion, other.atencion),
      atencionFondo: mezcla(atencionFondo, other.atencionFondo),
      atencionTexto: mezcla(atencionTexto, other.atencionTexto),
      critico: mezcla(critico, other.critico),
      criticoFondo: mezcla(criticoFondo, other.criticoFondo),
      criticoTexto: mezcla(criticoTexto, other.criticoTexto),
    );
  }
}

/// Tema claro de la app.
ThemeData temaClaro() => _tema(Brightness.light);

/// Tema oscuro de la app.
ThemeData temaOscuro() => _tema(Brightness.dark);

ThemeData _tema(Brightness brillo) {
  final oscuro = brillo == Brightness.dark;
  final estado = oscuro ? ColoresEstado.oscuro : ColoresEstado.claro;

  var colores = ColorScheme.fromSeed(
    seedColor: PaletaJardin.hoja,
    brightness: brillo,
    // El rojo de error es el mismo coral de "crítico": un solo rojo en la app.
    error: estado.critico,
  );
  if (!oscuro) {
    // En claro se fijan los tonos exactos de la paleta. En oscuro se dejan
    // los que calcula Material a partir de la semilla, que ya cuidan el
    // contraste sobre fondo oscuro.
    colores = colores.copyWith(
      primary: PaletaJardin.hoja,
      secondary: PaletaJardin.salvia,
      tertiary: PaletaJardin.terracota,
      surface: PaletaJardin.crema,
    );
  }

  final redondeo = BorderRadius.circular(16);

  return ThemeData(
    colorScheme: colores,
    brightness: brillo,
    extensions: [estado],
    scaffoldBackgroundColor: colores.surface,
    appBarTheme: AppBarTheme(
      backgroundColor: colores.surface,
      foregroundColor: colores.onSurface,
      scrolledUnderElevation: 2,
      titleTextStyle: TextStyle(
        color: colores.primary,
        fontSize: 22,
        fontWeight: FontWeight.w600,
      ),
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: colores.surfaceContainerLow,
      margin: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      shape: RoundedRectangleBorder(
        borderRadius: redondeo,
        side: BorderSide(color: colores.outlineVariant),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: colores.surfaceContainer,
      indicatorColor: colores.secondaryContainer,
    ),
    navigationRailTheme: NavigationRailThemeData(
      backgroundColor: colores.surfaceContainer,
      indicatorColor: colores.secondaryContainer,
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: colores.surfaceContainerHighest.withValues(alpha: 0.5),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
      ),
    ),
    floatingActionButtonTheme: FloatingActionButtonThemeData(
      backgroundColor: colores.primary,
      foregroundColor: colores.onPrimary,
    ),
    // El globo de alertas pendientes usa el coral de "crítico".
    badgeTheme: BadgeThemeData(
      backgroundColor: estado.critico,
      textColor: oscuro ? Colors.black : Colors.white,
    ),
    snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
    progressIndicatorTheme: ProgressIndicatorThemeData(
      color: estado.optimo,
      linearTrackColor: colores.surfaceContainerHighest,
    ),
  );
}
