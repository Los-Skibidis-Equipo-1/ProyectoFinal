import 'package:plantas_app/dominio/alerta.dart';
import 'package:plantas_app/dominio/planta.dart';
import 'package:plantas_app/dominio/riego.dart';

/// Interfaz del acceso a los datos de plantas, especies y alertas.
///
/// Es un contrato: dice QUÉ se puede pedir, no CÓMO se obtiene. Hoy la
/// cumple [RepositorioPlantasMemoria]; con la integración, la cumplirá un
/// repositorio que llame a la API, y nada fuera de `datos/` cambia.
///
/// Todo es `Future` porque la API responde por la red. La versión en memoria
/// también lo es, para que el resto de la app ya esté escrito "en asíncrono".
///
/// Si algo falla, los métodos lanzan `ErrorDatos`.
abstract interface class RepositorioPlantas {
  Future<List<Planta>> listarPlantas();

  Future<List<Especie>> listarEspecies();

  /// Guarda la planta y devuelve cómo quedó (con su id).
  Future<Planta> agregarPlanta(NuevaPlanta datos);

  /// Alertas de todas las plantas, de la más reciente a la más vieja.
  Future<List<Alerta>> listarAlertas();

  Future<void> atenderAlerta(String alertaId);

  /// Registra un riego (como `sp_registrar_riego`): valida la planta y la
  /// fecha, guarda el riego y atiende las alertas `riego_pendiente` de esa
  /// planta. Después, `listarPlantas` y `listarAlertas` ya reflejan el cambio.
  Future<Riego> registrarRiego(String plantaId, NuevoRiego datos);
}
