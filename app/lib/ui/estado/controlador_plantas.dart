import 'package:flutter/material.dart';
import 'package:plantas_app/datos/error_datos.dart';
import 'package:plantas_app/datos/local/almacen_local.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/resultado.dart';
import 'package:plantas_app/dominio/riego.dart';

/// ViewModel de plantas, especies y alertas (patrón MVVM).
///
/// Las pantallas leen de aquí el estado (listas, cargando, error) y le piden
/// las acciones (agregar, atender). El controlador habla con los datos solo
/// por la interfaz [RepositorioPlantas].
///
/// Con un [AlmacenLocal], guarda en el dispositivo cada carga exitosa y, si
/// la siguiente falla por un problema temporal (sin red, tiempo agotado,
/// servidor caído), muestra lo guardado con [mostrandoGuardados] = `true`.
class ControladorPlantas extends ChangeNotifier {
  ControladorPlantas(
    this._repositorio, {
    this._almacen,
    String? Function()? usuarioActual,
  }) : _usuarioActual = usuarioActual ?? (() => null);

  final RepositorioPlantas _repositorio;
  final AlmacenLocal? _almacen;

  /// Correo de quien tiene la sesión (lo da el ControladorSesion). Sirve para
  /// no mostrar nunca lo guardado de otra persona.
  final String? Function() _usuarioActual;

  bool _mostrandoGuardados = false;
  DateTime? _guardadoEn;

  List<Planta> _plantas = const [];
  List<Especie> _especies = const [];
  List<Alerta> _alertas = const [];
  bool _cargando = false;
  bool _cargado = false;
  String? _error;
  bool _desechado = false;

  /// Cambia con cada [limpiar]: una carga que empezó antes ya no aplica.
  int _generacion = 0;

  List<Planta> get plantas => _plantas;
  List<Especie> get especies => _especies;
  List<Alerta> get alertas => _alertas;

  bool get cargando => _cargando;

  /// `true` cuando ya hubo al menos una carga exitosa.
  bool get cargado => _cargado;

  /// Mensaje si la última carga falló; `null` si todo bien.
  String? get error => _error;

  /// `true` si lo que se ve salió del dispositivo porque la API no respondió.
  bool get mostrandoGuardados => _mostrandoGuardados;

  /// Cuándo se guardó lo que se está mostrando sin conexión.
  DateTime? get guardadoEn => _guardadoEn;

  int get alertasPendientes => _alertas.where((a) => !a.atendida).length;

  Planta? buscar(String id) {
    for (final planta in _plantas) {
      if (planta.id == id) return planta;
    }
    return null;
  }

  Especie? especie(int id) {
    for (final especie in _especies) {
      if (especie.id == id) return especie;
    }
    return null;
  }

  List<Alerta> alertasDe(FiltroAlertas filtro) =>
      _alertas.where(filtro.incluye).toList();

  /// Carga (o recarga) todo desde el repositorio.
  Future<void> cargar() async {
    if (_cargando) return;
    final generacion = _generacion;
    _cargando = true;
    _error = null;
    _avisar();
    try {
      final plantas = await _repositorio.listarPlantas();
      final especies = await _repositorio.listarEspecies();
      final alertas = await _repositorio.listarAlertas();
      // Si se cerró sesión mientras se cargaba, estos datos ya no son de
      // nadie: se descartan.
      if (generacion != _generacion) return;
      _plantas = plantas;
      _especies = especies;
      _alertas = alertas;
      _cargado = true;
      _mostrandoGuardados = false;
      _guardadoEn = null;
      await _guardarEnDispositivo();
    } on ErrorDatos catch (error) {
      if (generacion != _generacion) return;
      // Solo si es un problema temporal se recurre a lo guardado. Un 401 o
      // un 422 no se "arreglan" mostrando datos viejos.
      if (!error.temporal || !await _usarGuardados(generacion)) {
        _error = error.mensaje;
      }
    } finally {
      if (generacion == _generacion) {
        _cargando = false;
        _avisar();
      }
    }
  }

  /// Carga lo guardado en el dispositivo. Devuelve `false` si no hay nada
  /// guardado de esta persona.
  Future<bool> _usarGuardados(int generacion) async {
    final almacen = _almacen;
    final usuario = _usuarioActual();
    if (almacen == null || usuario == null) return false;
    final guardada = await almacen.leer();
    if (generacion != _generacion) return false;
    if (guardada == null || guardada.usuario != usuario) return false;
    _plantas = guardada.plantas;
    _especies = guardada.especies;
    _alertas = guardada.alertas;
    _cargado = true;
    _mostrandoGuardados = true;
    _guardadoEn = guardada.guardadoEn;
    _error = null;
    return true;
  }

  /// Guarda en el dispositivo lo que hay ahora. Si falla (disco lleno, etc.),
  /// la app sigue: la caché es una ayuda, no algo indispensable.
  Future<void> _guardarEnDispositivo() async {
    final almacen = _almacen;
    final usuario = _usuarioActual();
    if (almacen == null || usuario == null || _mostrandoGuardados) return;
    try {
      await almacen.guardar(
        Instantanea(
          usuario: usuario,
          guardadoEn: DateTime.now(),
          plantas: _plantas,
          especies: _especies,
          alertas: _alertas,
        ),
      );
    } on Object {
      // Se ignora a propósito (ver arriba).
    }
  }

  /// Borra todo lo cargado y lo guardado en el dispositivo (al cerrar
  /// sesión): los datos de una persona no se quedan para la siguiente que
  /// use el equipo.
  void limpiar() {
    _almacen?.borrar();
    _mostrandoGuardados = false;
    _guardadoEn = null;
    _generacion++;
    _plantas = const [];
    _especies = const [];
    _alertas = const [];
    _cargando = false;
    _cargado = false;
    _error = null;
    _avisar();
  }

  Future<Resultado<Planta>> agregar(NuevaPlanta datos) async {
    try {
      final planta = await _repositorio.agregarPlanta(datos);
      _plantas = [..._plantas, planta];
      _avisar();
      await _guardarEnDispositivo();
      return Exito(planta);
    } on ErrorDatos catch (error) {
      return Fallo(error.mensaje);
    }
  }

  Future<Resultado<void>> atenderAlerta(String alertaId) async {
    try {
      await _repositorio.atenderAlerta(alertaId);
      _alertas = [
        for (final alerta in _alertas)
          alerta.id == alertaId ? alerta.atender() : alerta,
      ];
      _avisar();
      await _guardarEnDispositivo();
      return const Exito(null);
    } on ErrorDatos catch (error) {
      return Fallo(error.mensaje);
    }
  }

  /// Registra un riego. Después vuelve a leer plantas y alertas del
  /// repositorio, porque registrar el riego también cambia otras cosas (el
  /// último riego y las alertas de riego pendiente): la fuente de verdad son
  /// los datos, no una copia que el controlador "adivine".
  Future<Resultado<Riego>> registrarRiego(
    String plantaId,
    NuevoRiego datos,
  ) async {
    try {
      final riego = await _repositorio.registrarRiego(plantaId, datos);
      _plantas = await _repositorio.listarPlantas();
      _alertas = await _repositorio.listarAlertas();
      _avisar();
      await _guardarEnDispositivo();
      return Exito(riego);
    } on ErrorDatos catch (error) {
      return Fallo(error.mensaje);
    }
  }

  void _avisar() {
    if (!_desechado) notifyListeners();
  }

  @override
  void dispose() {
    _desechado = true;
    super.dispose();
  }
}

/// Pone el [ControladorPlantas] al alcance de las pantallas.
class AlcancePlantas extends InheritedNotifier<ControladorPlantas> {
  const AlcancePlantas({
    super.key,
    required ControladorPlantas controlador,
    required super.child,
  }) : super(notifier: controlador);

  static ControladorPlantas de(BuildContext context) {
    final alcance = context
        .dependOnInheritedWidgetOfExactType<AlcancePlantas>();
    assert(alcance != null, 'No hay un AlcancePlantas arriba en el árbol.');
    return alcance!.notifier!;
  }
}
