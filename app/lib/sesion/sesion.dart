import 'package:flutter/material.dart';

/// Estado de la sesión de la app.
///
/// En C3 la sesión es solo local (un botón la abre y otro la cierra), sin
/// llamar a la API. El inicio de sesión real con la API llega en otra issue y
/// solo tendrá que cambiar [iniciar] y [cerrar]; las rutas no cambian.
///
/// Es un [ChangeNotifier]: cuando la sesión cambia, avisa a quien la escucha
/// (el router), y el router vuelve a revisar a qué pantalla se puede entrar.
class EstadoSesion extends ChangeNotifier {
  bool _activa = false;

  /// `true` si hay una sesión abierta.
  bool get activa => _activa;

  /// Abre la sesión y avisa a quien escucha.
  void iniciar() {
    if (_activa) return;
    _activa = true;
    notifyListeners();
  }

  /// Cierra la sesión y avisa a quien escucha.
  void cerrar() {
    if (!_activa) return;
    _activa = false;
    notifyListeners();
  }
}

/// Pone el [EstadoSesion] al alcance de todas las pantallas que están debajo
/// en el árbol de widgets, sin tener que pasarlo de constructor en constructor.
class AlcanceSesion extends InheritedNotifier<EstadoSesion> {
  const AlcanceSesion({
    super.key,
    required EstadoSesion sesion,
    required super.child,
  }) : super(notifier: sesion);

  /// Devuelve la sesión desde cualquier pantalla: `AlcanceSesion.de(context)`.
  static EstadoSesion de(BuildContext context) {
    final alcance = context
        .dependOnInheritedWidgetOfExactType<AlcanceSesion>();
    assert(alcance != null, 'No hay un AlcanceSesion arriba en el árbol.');
    return alcance!.notifier!;
  }
}
