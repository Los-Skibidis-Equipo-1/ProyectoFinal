import 'package:plantas_app/datos/api/cliente_api.dart';
import 'package:plantas_app/datos/api/convertidores.dart';
import 'package:plantas_app/datos/repositorio_plantas.dart';
import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';

/// [RepositorioPlantas] contra la API de Andrea (rutas de `docs/openapi.json`).
///
/// Cumple la MISMA interfaz que la versión en memoria: los controladores y las
/// pantallas no saben cuál de las dos están usando.
class RepositorioPlantasApi implements RepositorioPlantas {
  RepositorioPlantasApi(this._api);

  final ClienteApi _api;

  /// `GET /plantas`, y por cada planta, en paralelo, su próximo riego y su
  /// último riego.
  ///
  /// Límite conocido: `PlantaSalida` no trae el último ni el próximo riego,
  /// así que son 2 llamadas más por planta (N+1). Con las pocas plantas de una
  /// persona es aceptable; se le propuso a la API incluirlos en `PlantaSalida`.
  @override
  Future<List<Planta>> listarPlantas() async {
    final lista = comoLista(await _api.get('/plantas'));
    final plantas = lista.map(comoMapa).toList();
    return Future.wait(plantas.map(_completar));
  }

  Future<Planta> _completar(Map<String, Object?> json) async {
    final id = json['planta_id'];
    if (id is! String) return plantaDesdeJson(json); // lanza ErrorDatos
    // Future.wait (y no `(a, b).wait`): si una falla, relanza el ErrorDatos
    // tal cual, y el controlador lo convierte en un mensaje.
    final respuestas = await Future.wait([
      _api.get('/plantas/$id/proximo-riego'),
      _api.get('/plantas/$id/cuidados'),
    ]);
    final proximo = respuestas[0];
    final cuidados = respuestas[1];
    final proximoTexto = comoMapa(proximo)['proximo_riego'];
    return plantaDesdeJson(
      json,
      proximoRiego: proximoTexto is String
          ? DateTime.tryParse(proximoTexto)?.toLocal()
          : null,
      ultimoRiego: ultimoRiegoDe(comoLista(cuidados)),
    );
  }

  @override
  Future<List<Especie>> listarEspecies() async {
    final lista = comoLista(await _api.get('/especies'));
    return [
      // `?`: si especieDesdeJson devuelve null (especie sin id), no se agrega.
      for (final json in lista) ?especieDesdeJson(comoMapa(json)),
    ];
  }

  @override
  Future<Planta> agregarPlanta(NuevaPlanta datos) async {
    final json = comoMapa(await _api.post('/plantas', plantaAJson(datos)));
    // Planta recién creada: nunca regada; el próximo riego lo calcula el
    // servidor, así que se pide igual que en la lista.
    return _completar(json);
  }

  @override
  Future<List<Alerta>> listarAlertas() async {
    final lista = comoLista(await _api.get('/alertas'));
    final alertas = [for (final json in lista) alertaDesdeJson(comoMapa(json))]
      ..sort((a, b) => b.fecha.compareTo(a.fecha));
    return alertas;
  }

  @override
  Future<void> atenderAlerta(String alertaId) async {
    await _api.post('/alertas/$alertaId/atender');
  }

  /// `POST /plantas/{id}/cuidados` con `tipo: riego`. En el servidor esto
  /// llama a `sp_registrar_riego`, que también atiende los recordatorios de
  /// riego pendiente; el controlador vuelve a leer plantas y alertas después.
  @override
  Future<Riego> registrarRiego(String plantaId, NuevoRiego datos) async {
    final json = comoMapa(
      await _api.post('/plantas/$plantaId/cuidados', riegoAJson(datos)),
    );
    return riegoDesdeJson(json, cantidadMl: datos.cantidadMl);
  }
}
