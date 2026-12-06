import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:plantas_app/ui/comunes/aviso_conexion.dart';

import 'package:plantas_app/ui/estado/controlador_plantas.dart';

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

/// Posición de "Alertas" en [destinos] (lleva la insignia de pendientes).
const indiceAlertas = 2;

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
    final pendientes = AlcancePlantas.de(context).alertasPendientes;

    // Pone un globo con el número de alertas pendientes sobre el ícono de
    // "Alertas". Si no hay pendientes, no se muestra.
    Widget icono(int indice, IconData datos) {
      final base = Icon(datos);
      if (indice != indiceAlertas || pendientes == 0) return base;
      return Badge(label: Text('$pendientes'), child: base);
    }

    if (ancho < anchoMinimoLateral) {
      return Scaffold(
        // El aviso va abajo, junto a la barra: arriba chocaría con la barra
        // de estado del teléfono y con el AppBar de cada pantalla.
        body: Column(
          children: [
            Expanded(child: navigationShell),
            const AvisoConexion(),
          ],
        ),
        bottomNavigationBar: NavigationBar(
          selectedIndex: navigationShell.currentIndex,
          onDestinationSelected: _irA,
          destinations: [
            for (final (i, d) in destinos.indexed)
              NavigationDestination(
                icon: icono(i, d.icono),
                selectedIcon: icono(i, d.iconoSeleccionado),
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
                for (final (i, d) in destinos.indexed)
                  NavigationRailDestination(
                    icon: icono(i, d.icono),
                    selectedIcon: icono(i, d.iconoSeleccionado),
                    label: Text(d.etiqueta),
                  ),
              ],
            ),
          ),
          const VerticalDivider(width: 1),
          Expanded(
            child: Column(
              children: [
                Expanded(child: navigationShell),
                const AvisoConexion(),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
