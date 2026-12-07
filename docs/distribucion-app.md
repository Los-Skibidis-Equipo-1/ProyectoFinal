# Distribución de la app (C18)

La app se publica en tres versiones, todas construidas desde la **misma base de código** (`app/`) y apuntando a la API de Azure:

| Plataforma | Dónde se obtiene |
|---|---|
| **Web** | **https://skibidis-plantas.chilecentral.cloudapp.azure.com/** |
| **Android** | `skibidis-plantas-vX.Y.Z.apk` en la [Release de GitHub](https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/releases) |
| **Windows** | `skibidis-plantas-windows-vX.Y.Z.zip` en la misma Release |

## 1. Instalar y usar

### Web
Abrir la dirección en Chrome, Edge o Firefox (actualizados). Funciona desde cualquier red, porque solo usa HTTPS (443). En pantallas angostas se ve como en el teléfono; en pantallas anchas, con barra lateral.

### Android (8.0 o más nuevo)
1. Descargar el `.apk` desde la Release, en el teléfono.
2. Abrirlo. Android pide permitir "instalar apps de origen desconocido" para el navegador o el administrador de archivos: aceptar solo para esta instalación.
3. Si aparece Play Protect ("app no reconocida"), elegir **Instalar de todas formas**. Pasa porque la app no viene de la Play Store; está firmada con la llave del equipo (ver sección 3).
4. La primera vez que se escanea un QR, la app pide el permiso de cámara. Si se niega, se puede escribir el id a mano.

### Windows 10/11 (64 bits)
1. Descargar el `.zip` desde la Release.
2. Clic derecho → **Extraer todo**. **No** abrir el `.exe` desde dentro del zip, porque necesita las DLL y la carpeta `data` que vienen junto a él.
3. Abrir `plantas_app.exe`. Si aparece SmartScreen ("Windows protegió su PC"), elegir **Más información → Ejecutar de todas formas**. Pasa porque el ejecutable no está firmado con un certificado comercial.
4. No necesita instalar nada más: las DLL de Visual C++ ya vienen en el zip.

### Verificar que el archivo no cambió
Cada Release trae `SHA256SUMS.txt`. En PowerShell:
```
Get-FileHash .\skibidis-plantas-v1.0.0.apk -Algorithm SHA256
```
La huella debe ser igual a la que dice el archivo. En Linux o macOS: `sha256sum -c SHA256SUMS.txt`.

## 2. Construir una versión nueva

Requisitos: Flutter 3.47.0 (el mismo del CI), Android SDK, Visual Studio con "Desarrollo de escritorio con C++", y `app/config/azure.json`.

1. Subir la versión en `app/pubspec.yaml` (`version: X.Y.Z+N`; `N` sube siempre en 1, porque Android no instala un APK con `versionCode` menor).
2. Desde la raíz del repo:
   ```
   powershell -ExecutionPolicy Bypass -File app\scripts\construir_entregables.ps1 -Version X.Y.Z
   ```
   Deja todo en `dist\vX.Y.Z\` (carpeta ignorada por git): el APK, el zip de Windows, el zip de la web y `SHA256SUMS.txt`.
3. Crear la Release `vX.Y.Z` en GitHub y subir el APK, el zip de Windows y `SHA256SUMS.txt`.

**Decisiones del build:**
- `--dart-define-from-file=config/azure.json`: la dirección de la API sale de la configuración, no del código (C13, `docs/app-api.md`).
- La web se construye con `--no-web-resources-cdn`, para que CanvasKit se sirva desde nuestro servidor y no desde un CDN de Google. Así no depende de un tercero durante la evaluación.

## 3. Firma del APK

- El APK de release se firma con **la llave del equipo** (`skibidis-plantas.jks`, alias `skibidis`, RSA 2048), no con la de depuración. Android solo deja actualizar una app si la versión nueva viene firmada con la misma llave, así que nadie puede publicar una "actualización" falsa.
- La llave **no está en el repositorio**. `app/android/key.properties` (ignorado por git; plantilla en `key.properties.example`) dice dónde está y guarda sus contraseñas. Tanto la llave como las contraseñas se guardan en un gestor de contraseñas y con respaldo. Si se pierde la llave, los teléfonos tendrían que desinstalar la app para instalar una versión nueva.
- Sin `key.properties` (por ejemplo, en el CI), `build.gradle.kts` firma con la llave de depuración, para que la compilación no falle.
- Para verificar la firma: `apksigner verify --print-certs skibidis-plantas-vX.Y.Z.apk` (en `Android\Sdk\build-tools\<versión>\`).
- Huella SHA-256 del certificado del equipo: `af214ef4ef352a19e151c5884da6760c9b5a5d168dc88c1f84b84c6bd3197633`. Si un APK muestra otra, no es nuestro.

## 4. Publicar la web en la VM

La web es archivos estáticos que sirve **Caddy**, el mismo proxy HTTPS de la API (C12):
- `/api/*` va a la API;
- todo lo demás va a la web (`/srv/web/actual` en el contenedor, `/opt/skibidis-web/actual` en la VM, solo lectura).

Como la web y la API comparten dominio, no hace falta CORS, y usan el mismo certificado.

1. Desde la PC, subir el zip:
   ```
   scp -i $HOME\.ssh\skibidis_azure dist\vX.Y.Z\skibidis-plantas-web-vX.Y.Z.zip admin_azure@skibidis-plantas.chilecentral.cloudapp.azure.com:~/
   ```
2. En la VM, desde la raíz del repo:
   ```
   sudo bash infra/azure/publicar_web.sh ~/skibidis-plantas-web-vX.Y.Z.zip
   ```
   Cambia de versión de un solo golpe (un `mv` de carpeta) y guarda la anterior en `/opt/skibidis-web/anterior`. Para regresar a ella, ver el comentario al inicio del script.

**No hace falta reiniciar Caddy** para publicar una versión nueva: lee los archivos en cada petición. Sí hay que recrearlo (`sudo docker compose up -d --force-recreate proxy`) si cambia el `Caddyfile` o el compose.

`index.html`, `flutter_bootstrap.js` y el service worker se sirven con `Cache-Control: no-cache`, para que una versión nueva se vea con solo recargar.

## 5. Prueba en equipos distintos al de desarrollo

| Plataforma | Quién | Equipo y red | Resultado | Evidencia |
|---|---|---|---|---|
| Web | Andrea | Su computadora, en su casa (red distinta a la de desarrollo); navegador de escritorio | ✅ abrió por HTTPS e inició sesión con la cuenta de prueba (pantalla de perfil) | `docs/evidencias/c18/web_andrea.png` |
| Web | Alexa | Su teléfono (iPhone con Safari, por la captura), conectado por Wi-Fi según el ícono de la captura | ✅ abrió por HTTPS y mostró «Mis plantas» con datos de la API | `docs/evidencias/c18/web_alexa.png` |
| Android | Chris | Teléfono real Honor XS (versión de Android no registrada), distinto a la computadora de desarrollo | ✅ instaló el APK de la Release, inició sesión y usó la app (C19) | `docs/evidencias/c19/android/A1_api_login.png` |
| Windows | Alexa | Su computadora, Windows 11 | ✅ abrió `plantas_app.exe` del zip de la Release y mostró el detalle de una planta con datos de la API | `docs/evidencias/c18/windows_alexa.png` |

Referencia en el equipo de desarrollo: `docs/evidencias/c18/web_pc_desarrollo.png` (la web en la computadora de Chris).

Qué se revisa en cada una:
1. Instala o abre sin errores.
2. Se inicia sesión con una cuenta de prueba.
3. Se ve la lista de plantas (datos de la API).

Las pruebas funcionales completas de las tres plataformas son C19 (`docs/pruebas-plataformas.md`).
