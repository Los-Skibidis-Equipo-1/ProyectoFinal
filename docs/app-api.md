# Conexión de la app con la API (C13)

## Configuración: la dirección de la API no está en el código

La dirección se lee **al compilar** desde un archivo de `app/config/`:

| Archivo | `API_URL` | Para qué |
|---|---|---|
| `config/azure.json` | `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api` | API real en Azure (HTTPS, C12) |
| `config/local.json` | `http://127.0.0.1:8000` | API corriendo en la misma computadora (Windows, web) |
| `config/local_android.json` | `http://10.0.2.2:8000` | API local vista desde el **emulador** de Android (`10.0.2.2` es la computadora) |

```
cd app
flutter run -d windows --dart-define-from-file=config/azure.json
flutter run -d emulator-5554 --dart-define-from-file=config/azure.json
flutter build apk --dart-define-from-file=config/azure.json
flutter build windows --dart-define-from-file=config/azure.json
```

- Apuntar a otro servidor = usar otro archivo (o crear uno nuevo). **No se toca el código.**
- Sin `--dart-define-from-file`, la app corre en **modo demo** con datos en memoria. Así corren las pruebas y el CI.
- En `config/` solo va la dirección pública. Nunca secretos: lo que se compila dentro de la app se puede extraer del APK o del `.exe`.
- Lo lee `lib/config.dart` (`String.fromEnvironment('API_URL')`); solo `lib/app.dart` decide con eso qué repositorios usar.

## Qué rutas usa

| Acción en la app | Ruta |
|---|---|
| Iniciar sesión | `POST /sesion` → guarda el token |
| Registrarse | `POST /registro` |
| Lista de plantas | `GET /plantas` + por planta `GET /plantas/{id}/proximo-riego` y `GET /plantas/{id}/cuidados` |
| Especies | `GET /especies` |
| Agregar planta | `POST /plantas` |
| Alertas | `GET /alertas`, `POST /alertas/{id}/atender` |
| Registrar riego | `POST /plantas/{id}/cuidados` con `tipo: riego` |

Todas menos `/sesion` y `/registro` llevan `Authorization: Bearer <token>`. El token vive **solo en memoria**: se pierde al cerrar la app (guardarlo es parte del almacenamiento local, C14). Al cerrar sesión, la app olvida el token y borra los datos cargados.

## Manejo de errores de conexión

`lib/datos/api/cliente_api.dart` convierte todo en `ErrorDatos` con un mensaje para el usuario. Las pantallas lo muestran con "Reintentar" (lista) o junto al formulario (login, alta, riego).

| Situación | Mensaje |
|---|---|
| Sin internet, servidor apagado, DNS, TLS, CORS | "No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo." |
| Sin respuesta en 15 s (`API_TIEMPO_LIMITE`) | "El servidor tardó demasiado en responder…" |
| 401 con token | "Tu sesión expiró. Cierra sesión y vuelve a entrar." |
| 401 en login, 404, 409, 422 | El `detalle` que manda la API (por ejemplo, "Ya existe una cuenta con ese correo.") |
| 5xx | "El servidor tuvo un problema…" (no se muestran detalles internos) |
| Respuesta que no es JSON o le faltan campos | "El servidor respondió algo inesperado." |

## Por plataforma

- **Windows:** sin pasos extra.
- **Android:**
  - `INTERNET` va en `android/app/src/main/AndroidManifest.xml`; sin él, el APK release no se conecta.
  - HTTP sin cifrar (solo para la API local) se permite **únicamente en debug** (`src/debug/AndroidManifest.xml`). El release solo usa HTTPS.
- **Web:**
  - El navegador aplica CORS: la API solo acepta el origen de Azure (`CORS_ORIGENES`).
  - La web contra la API se prueba cuando esté publicada en Azure (C15).
  - Desde `flutter run -d chrome` en local, la API rechaza el origen `localhost` y la app muestra "No hay conexión…" (es el comportamiento correcto).

## Pruebas

- `test/api_test.dart`: cliente HTTP (token, JSON, acentos, sin red, tiempo agotado, 401, 409, 422, 5xx, JSON inválido), convertidores JSON ↔ dominio y repositorios.
- `test/app_api_test.dart`: la app completa contra la API falsa. Comprueba que al iniciar sesión **lista las plantas de la API**, y que **sin red avisa** y "Reintentar" carga cuando vuelve. También que el login sin red avisa, que se usa el próximo riego del servidor y que se borran los datos al cerrar sesión.
- `test/apoyo/api_falsa.dart`: responde como la API (mismas rutas y JSON del OpenAPI) con `MockClient`, **sin red real**.

## Límites conocidos y propuestas para la API

1. `PlantaSalida` no trae el último ni el próximo riego: la lista hace 2 llamadas extra por planta (N+1). **Propuesta:** agregar `fecha_ultimo_riego` y `proximo_riego` a `PlantaSalida`.
2. `EspecieSalida` no trae `humedad_ideal_min` ni `humedad_ideal_max` (la base sí los tiene): sin ellos la app muestra el % de humedad pero no "Seca/Ideal/Encharcada". **Propuesta:** agregarlos a `EspecieSalida`. La app ya los lee si llegan.
3. `tipo_espacio` en la API acepta cualquier texto de hasta 30 caracteres, pero la base solo 4 valores (`ck_planta_espacio`). La app solo ofrece esos 4.
4. El token no se renueva: al vencer (7 días, D-03) hay que volver a iniciar sesión.
