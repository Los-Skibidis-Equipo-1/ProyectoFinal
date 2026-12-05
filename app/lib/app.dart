import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'plantas/repositorio.dart';
import 'rutas/rutas.dart';
import 'sesion/sesion.dart';

/// Widget raíz de la app.
class AppPlantas extends StatefulWidget {
  const AppPlantas({
    super.key,
    this.sesion,
    this.repositorio,
    this.ubicacionInicial = Rutas.inicio,
  });

  /// Las pruebas pasan aquí una sesión ya abierta o cerrada. En la app normal
  /// es null y se crea una nueva.
  final EstadoSesion? sesion;

  /// Igual que [sesion]: las pruebas pueden pasar su propio repositorio.
  final RepositorioPlantas? repositorio;

  /// Pantalla donde arranca la app (las pruebas la cambian).
  final String ubicacionInicial;

  @override
  State<AppPlantas> createState() => _AppPlantasState();
}

class _AppPlantasState extends State<AppPlantas> {
  // El router se crea una sola vez. Si se creara en build(), cada
  // reconstrucción reiniciaría la navegación.
  late final EstadoSesion _sesion = widget.sesion ?? EstadoSesion();
  late final RepositorioPlantas _repositorio =
      widget.repositorio ?? RepositorioPlantasMemoria();
  late final GoRouter _router = crearRouter(
    _sesion,
    ubicacionInicial: widget.ubicacionInicial,
  );

  @override
  void dispose() {
    _router.dispose();
    if (widget.sesion == null) _sesion.dispose();
    if (widget.repositorio == null) _repositorio.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlcanceSesion(
      sesion: _sesion,
      child: AlcancePlantas(
        repositorio: _repositorio,
        child: MaterialApp.router(
          title: 'Plantas - Los Skibidis',
          debugShowCheckedModeBanner: false,
          theme: ThemeData(colorSchemeSeed: Colors.green),
          darkTheme: ThemeData(
            colorSchemeSeed: Colors.green,
            brightness: Brightness.dark,
          ),
          routerConfig: _router,
        ),
      ),
    );
  }
}
