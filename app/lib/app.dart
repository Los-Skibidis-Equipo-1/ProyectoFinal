import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:plantas_app/config.dart';
import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/repositorio_plantas_api.dart';
import 'package:plantas_app/datos/api/repositorio_sesion_api.dart';
import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/local/almacen_preferencias.dart';
import 'package:plantas_app/datos/local/almacen_sesion.dart';
import 'package:plantas_app/datos/local/almacen_sqlite.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/datos/repositorio_plantas_memoria.dart';
import 'package:plantas_app/datos/repositorio_sesion.dart';
import 'package:plantas_app/datos/repositorio_sesion_memoria.dart';
import 'package:plantas_app/ui/estado/controlador_plantas.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';
import 'package:plantas_app/ui/rutas.dart';

/// Widget raíz de la app.
///
/// Es el único lugar que conoce las implementaciones de los repositorios
/// ("raíz de composición"):
/// - con `API_URL` configurado (`--dart-define-from-file=config/...json`),
///   usa los repositorios de la API;
/// - sin configuración, usa los de memoria (modo demo y pruebas).
///
/// Con API, además guarda en el dispositivo la sesión y lo último que llegó,
/// para abrir sin conexión (C14):
/// - Android (y iOS): SQLite;
/// - web y escritorio: `shared_preferences` (la alternativa).
///
/// El resto de la app solo ve las interfaces y los controladores.
class AppPlantas extends StatefulWidget {
  const AppPlantas({
    super.key,
    this.sesion,
    this.plantas,
    this.ubicacionInicial = Rutas.inicio,
  });

  /// Las pruebas pasan aquí sus propios controladores. En la app normal son
  /// null y se crean según la configuración.
  final ControladorSesion? sesion;
  final ControladorPlantas? plantas;

  /// Pantalla donde arranca la app (las pruebas la cambian).
  final String ubicacionInicial;

  @override
  State<AppPlantas> createState() => _AppPlantasState();
}

/// Stateful porque crea objetos que deben vivir lo mismo que la app (cliente,
/// controladores y router) y liberarlos en `dispose`.
class _AppPlantasState extends State<AppPlantas> {
  /// Un solo cliente para los dos repositorios: comparten el token.
  late final ClienteApi? _api = Config.usaApi
      ? ClienteApi(
          urlBase: Config.apiUrl,
          tiempoLimite: const Duration(seconds: Config.tiempoLimiteSegundos),
        )
      : null;

  late final ControladorSesion _sesion =
      widget.sesion ?? ControladorSesion(_repositorioSesion());
  late final ControladorPlantas _plantas =
      widget.plantas ??
      ControladorPlantas(
        _repositorioPlantas(),
        almacen: _almacenLocal(),
        usuarioActual: () => _sesion.correo,
      );
  late final GoRouter _router = crearRouter(
    _sesion,
    ubicacionInicial: widget.ubicacionInicial,
  );

  RepositorioSesion _repositorioSesion() {
    final api = _api;
    return api == null
        ? RepositorioSesionMemoria()
        : RepositorioSesionApi(api, almacen: AlmacenSesionPreferencias());
  }

  /// En modo demo no hace falta: los datos de memoria nunca fallan.
  AlmacenLocal? _almacenLocal() {
    if (_api == null) return null;
    final movil =
        !kIsWeb &&
        (defaultTargetPlatform == TargetPlatform.android ||
            defaultTargetPlatform == TargetPlatform.iOS);
    return movil ? AlmacenSqlite() : AlmacenPreferencias();
  }

  RepositorioPlantas _repositorioPlantas() {
    final api = _api;
    return api == null
        ? RepositorioPlantasMemoria()
        : RepositorioPlantasApi(api);
  }

  bool _sesionActiva = false;

  @override
  void initState() {
    super.initState();
    _sesion.addListener(_alCambiarSesion);
    _alCambiarSesion();
    // Si la sesión la creó la app (no una prueba), se intenta recuperar la
    // guardada. Al lograrlo, _alCambiarSesion carga los datos (o los
    // guardados, si no hay red).
    if (widget.sesion == null) _sesion.restaurar();
  }

  /// Los datos se cargan al iniciar sesión (la API pide el token) y se borran
  /// al cerrarla.
  void _alCambiarSesion() {
    final activa = _sesion.activa;
    if (activa == _sesionActiva) return;
    _sesionActiva = activa;
    if (activa) {
      if (!_plantas.cargado) _plantas.cargar();
    } else {
      _plantas.limpiar();
    }
  }

  @override
  void dispose() {
    _sesion.removeListener(_alCambiarSesion);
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
