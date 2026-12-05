import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

/// Ancho (en píxeles lógicos) a partir del cual se usa la barra lateral.
///
/// 600 es el corte de Material Design entre "compacto" (teléfono) y
/// "mediano" (tableta, ventana de escritorio o navegador).
const double anchoMinimoLateral = 600;

/// Una sección de la navegación principal.
class Destino {
  const Destino(this.etiqueta, this.icono, this.iconoSeleccionado);

  final String etiqueta;
  final IconData icono;
  final IconData iconoSeleccionado;
}

/// Las secciones, en el mismo orden que las ramas de `rutas.dart`.
const destinos = [
  Destino('Inicio', Icons.home_outlined, Icons.home),
  Destino('Plantas', Icons.local_florist_outlined, Icons.local_florist),
  Destino('Alertas', Icons.notifications_outlined, Icons.notifications),
  Destino('Perfil', Icons.person_outline, Icons.person),
];

/// Marco de la app con sesión: decide entre barra inferior y barra lateral
/// según el ancho disponible, no según la plataforma. Así una ventana angosta
/// de Windows o del navegador también usa la barra inferior.
class MarcoAdaptativo extends StatelessWidget {
  const MarcoAdaptativo({super.key, required this.navigationShell});

  /// Lo da go_router: contiene la pantalla de la sección actual.
  final StatefulNavigationShell navigationShell;

  void _irA(int indice) {
    // Si se toca la sección en la que ya estás, regresa a su primera pantalla.
    navigationShell.goBranch(
      indice,
      initialLocation: indice == navigationShell.currentIndex,
    );
  }

  @override
  Widget build(BuildContext context) {
    final ancho = MediaQuery.sizeOf(context).width;

    if (ancho < anchoMinimoLateral) {
      return Scaffold(
        body: navigationShell,
        bottomNavigationBar: NavigationBar(
          selectedIndex: navigationShell.currentIndex,
          onDestinationSelected: _irA,
          destinations: [
            for (final d in destinos)
              NavigationDestination(
                icon: Icon(d.icono),
                selectedIcon: Icon(d.iconoSeleccionado),
                label: d.etiqueta,
              ),
          ],
        ),
      );
    }

    return Scaffold(
      body: Row(
        children: [
          SafeArea(
            child: NavigationRail(
              selectedIndex: navigationShell.currentIndex,
              onDestinationSelected: _irA,
              labelType: NavigationRailLabelType.all,
              destinations: [
                for (final d in destinos)
                  NavigationRailDestination(
                    icon: Icon(d.icono),
                    selectedIcon: Icon(d.iconoSeleccionado),
                    label: Text(d.etiqueta),
                  ),
              ],
            ),
          ),
          const VerticalDivider(width: 1),
          Expanded(child: navigationShell),
        ],
      ),
    );
  }
}
