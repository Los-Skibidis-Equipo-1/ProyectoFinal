import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Widget raíz de la app.
///
/// Es el único lugar que conoce las implementaciones de los repositorios
/// ("raíz de composición"). Aquí se decide si los datos salen de la memoria o
/// de la API; el resto de la app solo ve las interfaces y los controladores.
class AppPlantas extends StatefulWidget {
  const AppPlantas({
    super.key,
    this.sesion,
    this.plantas,
    this.ubicacionInicial = Rutas.inicio,
  });

  /// Las pruebas pasan aquí sus propios controladores (con sesión abierta o
  /// con un repositorio que falla). En la app normal son null.
  final ControladorSesion? sesion;
  final ControladorPlantas? plantas;

  /// Pantalla donde arranca la app (las pruebas la cambian).
  final String ubicacionInicial;

  @override
  State<AppPlantas> createState() => _AppPlantasState();
}

/// Stateful porque crea objetos que deben vivir lo mismo que la app (los
/// controladores y el router) y liberarlos en `dispose`. Si se crearan en
/// `build`, cada redibujo los reiniciaría.
class _AppPlantasState extends State<AppPlantas> {
  late final ControladorSesion _sesion =
      widget.sesion ?? ControladorSesion(RepositorioSesionMemoria());
  late final ControladorPlantas _plantas =
      widget.plantas ?? ControladorPlantas(RepositorioPlantasMemoria());
  late final GoRouter _router = crearRouter(
    _sesion,
    ubicacionInicial: widget.ubicacionInicial,
  );

  @override
  void initState() {
    super.initState();
    if (!_plantas.cargado) _plantas.cargar();
  }

  @override
  void dispose() {
    _router.dispose();
    if (widget.sesion == null) _sesion.dispose();
    if (widget.plantas == null) _plantas.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlcanceSesion(
      controlador: _sesion,
      child: AlcancePlantas(
        controlador: _plantas,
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
