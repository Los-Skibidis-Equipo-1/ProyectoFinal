import 'package:flutter/material.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/repositorio_sesion.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/usuario.dart';

/// ViewModel de la sesión (patrón MVVM).
///
/// - Guarda el estado que ven las pantallas: quién tiene la sesión y si hay
///   una operación en curso ([ocupado]).
/// - Habla con los datos solo a través de la interfaz [RepositorioSesion]: no
///   sabe si del otro lado hay memoria o la API.
/// - Convierte los errores de datos en un [Resultado]: las pantallas nunca
///   reciben excepciones.
///
/// Es un [ChangeNotifier]: avisa al router (rutas protegidas) y a las
/// pantallas cuando la sesión cambia.
class ControladorSesion extends ChangeNotifier {
  ControladorSesion(this._repositorio);

  final RepositorioSesion _repositorio;

  Usuario? _usuario;
  bool _ocupado = false;
  bool _desechado = false;

  bool get activa => _usuario != null;
  Usuario? get usuario => _usuario;
  String? get correo => _usuario?.correo;

  /// `true` mientras se inicia sesión o se registra (para desactivar botones).
  bool get ocupado => _ocupado;

  Future<Resultado<Usuario>> iniciarSesion({
    required String correo,
    required String password,
  }) => _ejecutar(() async {
    final usuario = await _repositorio.iniciarSesion(
      correo: correo,
      password: password,
    );
    _usuario = usuario;
    return usuario;
  });

  Future<Resultado<void>> registrar(NuevoUsuario datos) =>
      _ejecutar(() => _repositorio.registrar(datos));

  /// Recupera la sesión guardada en el dispositivo, sin red (al abrir la
  /// app). Si no hay, se queda sin sesión y el router manda al login.
  Future<void> restaurar() async {
    try {
      final usuario = await _repositorio.restaurarSesion();
      if (usuario == null) return;
      _usuario = usuario;
      _avisar();
    } on ErrorDatos {
      // Sesión guardada ilegible: como si no hubiera.
    }
  }

  /// Cierra la sesión. La sesión local se borra SIEMPRE, aunque falle la
  /// llamada al servidor: si no hay red, el usuario igual debe poder salir.
  Future<void> cerrarSesion() async {
    try {
      await _repositorio.cerrarSesion();
    } on ErrorDatos {
      // Se ignora a propósito: lo importante es borrar la sesión local.
    } finally {
      _usuario = null;
      _avisar();
    }
  }

  /// Marca [ocupado], ejecuta la acción y convierte el error en [Fallo].
  Future<Resultado<T>> _ejecutar<T>(Future<T> Function() accion) async {
    _ocupado = true;
    _avisar();
    try {
      return Exito(await accion());
    } on ErrorDatos catch (error) {
      return Fallo(error.mensaje);
    } finally {
      _ocupado = false;
      _avisar();
    }
  }

  /// No avisa si el controlador ya se desechó (una respuesta que llega
  /// después de cerrar la app no debe tronar).
  void _avisar() {
    if (!_desechado) notifyListeners();
  }

  @override
  void dispose() {
    _desechado = true;
    super.dispose();
  }
}

/// Pone el [ControladorSesion] al alcance de las pantallas.
class AlcanceSesion extends InheritedNotifier<ControladorSesion> {
  const AlcanceSesion({
    super.key,
    required ControladorSesion controlador,
    required super.child,
  }) : super(notifier: controlador);

  /// Quien lo llama en `build` se redibuja cuando la sesión cambia.
  static ControladorSesion de(BuildContext context) {
    final alcance = context.dependOnInheritedWidgetOfExactType<AlcanceSesion>();
    assert(alcance != null, 'No hay un AlcanceSesion arriba en el árbol.');
    return alcance!.notifier!;
  }
}
