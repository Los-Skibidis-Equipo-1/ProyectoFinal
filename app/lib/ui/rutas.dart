import 'package:go_router/go_router.dart';

import 'package:plantas_app/ui/navegacion/marco_adaptativo.dart';
import 'package:plantas_app/ui/alertas/pantalla_alertas.dart';
import 'package:plantas_app/ui/plantas/pantalla_detalle_planta.dart';
import 'package:plantas_app/ui/inicio/pantalla_inicio.dart';
import 'package:plantas_app/ui/sesion/pantalla_login.dart';
import 'package:plantas_app/ui/plantas/pantalla_nueva_planta.dart';
import 'package:plantas_app/ui/perfil/pantalla_perfil.dart';
import 'package:plantas_app/ui/plantas/pantalla_plantas.dart';
import 'package:plantas_app/ui/sesion/pantalla_registro.dart';
import 'package:plantas_app/ui/escaner/pantalla_escanear.dart';
import 'package:plantas_app/ui/estado/controlador_sesion.dart';

/// Nombres de las rutas en un solo lugar, para no escribir textos sueltos.
abstract final class Rutas {
  static const login = '/login';
  static const registro = '/registro';
  static const inicio = '/inicio';
  static const plantas = '/plantas';
  static const alertas = '/alertas';
  static const perfil = '/perfil';
  static const nuevaPlanta = '/plantas/nueva';
  static const escanear = '/plantas/escanear';

  /// Ruta del detalle de una planta: `/plantas/<id>`.
  static String detallePlanta(String id) => '$plantas/$id';
}

/// Rutas que se pueden ver sin sesión. Todas las demás están protegidas.
const rutasPublicas = {Rutas.login, Rutas.registro};

/// Crea el router de la app.
///
/// La protección por sesión está en [GoRouter.redirect]:
/// - sin sesión y en una ruta protegida → se manda a `/login`;
/// - con sesión y en `/login` o `/registro` → se manda a `/inicio`.
///
/// `refreshListenable: sesion` hace que el router vuelva a revisar la regla
/// cada vez que la sesión cambia (al entrar o al cerrar sesión).
///
/// [ubicacionInicial] sirve a las pruebas para abrir la app en una pantalla.
GoRouter crearRouter(
  ControladorSesion sesion, {
  String ubicacionInicial = Rutas.inicio,
}) {
  return GoRouter(
    initialLocation: ubicacionInicial,
    refreshListenable: sesion,
    redirect: (context, state) {
      final esPublica = rutasPublicas.contains(state.matchedLocation);
      if (!sesion.activa && !esPublica) return Rutas.login;
      if (sesion.activa && esPublica) return Rutas.inicio;
      return null; // null = se queda donde iba
    },
    routes: [
      GoRoute(
        path: Rutas.login,
        builder: (context, state) => const PantallaLogin(),
      ),
      GoRoute(
        path: Rutas.registro,
        builder: (context, state) => const PantallaRegistro(),
      ),
      // Las 4 secciones con barra de navegación. Cada rama guarda su propia
      // pila de pantallas, así que al cambiar de sección no se pierde dónde
      // estabas (por ejemplo, el detalle de una planta).
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) =>
            MarcoAdaptativo(navigationShell: navigationShell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: Rutas.inicio,
                builder: (context, state) => const PantallaInicio(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: Rutas.plantas,
                builder: (context, state) => const PantallaPlantas(),
                routes: [
                  // 'nueva' y 'escanear' van antes que ':id'; si no, se
                  // tomarían como el id de una planta.
                  GoRoute(
                    path: 'nueva',
                    builder: (context, state) => const PantallaNuevaPlanta(),
                  ),
                  GoRoute(
                    path: 'escanear',
                    builder: (context, state) => const PantallaEscanear(),
                  ),
                  GoRoute(
                    path: ':id',
                    builder: (context, state) =>
                        PantallaDetallePlanta(id: state.pathParameters['id']!),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: Rutas.alertas,
                builder: (context, state) => const PantallaAlertas(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: Rutas.perfil,
                builder: (context, state) => const PantallaPerfil(),
              ),
            ],
          ),
        ],
      ),
    ],
  );
}
