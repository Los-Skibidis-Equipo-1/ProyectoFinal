/// Configuración de la app, leída AL COMPILAR desde un archivo JSON:
///
/// ```
/// flutter run -d windows --dart-define-from-file=config/azure.json
/// flutter build apk --dart-define-from-file=config/azure.json
/// ```
///
/// Cambiar de servidor (Azure, local, otro) es elegir otro archivo de
/// `config/`: no se toca el código. Si no se pasa ningún archivo, `apiUrl`
/// queda vacío y la app usa los datos de ejemplo en memoria (modo demo).
///
/// Aquí solo van datos públicos (la dirección de la API). Nunca secretos: lo
/// que se compila dentro de la app se puede leer desde el APK o el `.exe`.
abstract final class Config {
  /// Dirección base de la API, sin `/` al final. Por ejemplo
  /// `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api`.
  static const apiUrl = String.fromEnvironment('API_URL');

  /// Segundos que se espera una respuesta antes de darla por perdida.
  static const tiempoLimiteSegundos = int.fromEnvironment(
    'API_TIEMPO_LIMITE',
    defaultValue: 15,
  );

  /// `true` si se configuró una API; `false` = modo demo en memoria.
  static bool get usaApi => apiUrl.isNotEmpty;
}
