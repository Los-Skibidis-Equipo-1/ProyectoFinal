# Evidencias de Programación de Dispositivos Móviles

Índice de las evidencias de la app, ordenadas por los puntos que piden los lineamientos para Programación de Dispositivos Móviles (inciso c). Cada fila dice dónde está la evidencia; las capturas están en `docs/evidencias/`.

**Entregables:**

| Entregable | Dónde |
|---|---|
| Web desplegada | https://skibidis-plantas.chilecentral.cloudapp.azure.com/ |
| APK de Android y app de Windows | [Releases](https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/releases) (v1.0.1, la más reciente; v1.0.0 es la que se usó en las pruebas de C18 y C19) |
| Código de la app | `app/` |
| Instrucciones de instalación y ejecución | `docs/distribucion-app.md` y la sección "Usar la app" del `README.md` |

## 1. Una sola base de código en Android, web y Windows (app nativa)

| Qué se ve | Evidencia |
|---|---|
| La misma app en Android, web (ancha y angosta) y Windows | `c3_android.png`, `c3_web_ancha.png`, `c3_web_angosta.png`, `c3_windows.png` |
| Las tres versiones corriendo en equipos distintos al de desarrollo | `c18/web_andrea.png`, `c18/web_alexa.png`, `c18/windows_alexa.png`, `c19/android/A1_api_login.png` (teléfono real Honor XS); tabla en `docs/distribucion-app.md`, sección 5 |

## 2. Material Design: navegación, listas, formularios, validación e interfaz adaptativa

| Qué se ve | Evidencia |
|---|---|
| Barra inferior en teléfono y barra lateral en pantalla ancha (corte en 600 px, D-09) | `c3_web_angosta.png`, `c3_web_ancha.png`; `c19/web/P08_telefono.png`, `c19/web/P08_ancha.png` |
| Lista y detalle a 360, 800 y 1280 px (lista o cuadrícula; detalle en 1 o 2 columnas) | `c5_lista_360.PNG`, `c5_lista_800.PNG`, `c5_lista_1280.PNG`, `c5_detalle_360.PNG`, `c5_detalle_800.PNG`, `c5_detalle_1280.PNG` |
| Formularios con validación (inicio de sesión, registro, nueva planta) en las tres plataformas | `c4_login_error_movil.png`, `c4_login_error_web.png`, `c4_login_error_windows.png`, `c4_registro_errores_movil.PNG`, `c4_registro_errores_web.PNG`, `c4_registro_errores_windows.PNG`, `c5_alta_errores.PNG`, `c5_alta_planta.PNG` |
| Alertas y perfil a 360, 800 y 1280 px | `c6_alertas_360.PNG`, `c6_alertas_800.PNG`, `c6_alertas_1280.PNG`, `c6_perfil_360.PNG`, `c6_perfil_800.PNG`, `c6_perfil_1280.PNG` |

## 3. Manejo de estado y separación de capas (MVVM con repositorios)

| Qué se ve | Evidencia |
|---|---|
| Decisión y diagrama de capas | D-10 en `docs/registro-decisiones.md`; `docs/arquitectura-app.md` |
| Reglas de dependencias entre capas que el CI hace cumplir | `app/test/arquitectura_test.dart` |
| Pruebas de widget y de los controladores (232 al cierre) en el CI | `docs/pruebas-app.md`; `c8_ci_flutter.PNG` |

## 4. Recurso del dispositivo con permisos y alternativa por plataforma

| Qué se ve | Evidencia |
|---|---|
| Decisión: QR con la cámara; entrada manual donde no hay cámara | D-12 en `docs/registro-decisiones.md`; `docs/recurso-dispositivo.md` |
| Android con el permiso negado: ofrece escribir el id | `c15_android_permiso_negado.png` |
| Windows: entrada manual del id | `c15_windows_alternativa.png`, `c15_windows_codigo_manual.png` |
| Etiqueta QR de una planta | `c15_etiqueta_qr.png`; `c19/web/P10_etiqueta_qr.png` |
| Escáner en la web | `c19/web/P09_escanear.png` |

## 5. Persistencia local y consumo de la API (HTTP asíncrono, JSON, errores de conexión)

| Qué se ve | Evidencia |
|---|---|
| La dirección de la API sale de la configuración | `c13_config_local.png`; `docs/app-api.md` |
| Lista con datos de la API en Windows | `c13_lista_api_windows.png` |
| Aviso de sin conexión sin que la app se cierre | `c13_sin_red.png`; `c19/web/P11_sin_conexion.png`, `c19/windows/P11_sin_conexion.png` |
| Sin red se siguen viendo los datos guardados (SQLite en Android; `shared_preferences` en web y Windows, D-11) | `c14_android_sin_red.png`, `c14_windows_sin_red.PNG`; `docs/almacenamiento-local.md` |
| Sesión guardada al cerrar y abrir la app | `c19/web/P12_sesion_guardada.png`, `c19/windows/P12_sesion_guardada.png` |
| La app valida el certificado HTTPS (no acepta uno inválido) | `c12_app_valida_certificado.txt` |
| Registro rechazado con un nodo caído: la app muestra el error y sigue funcionando | `docs/pruebas-plataformas.md`, sección de fallas |

## 6. Generación y distribución para las tres plataformas

| Qué se ve | Evidencia |
|---|---|
| Decisión y procedimiento | D-13 en `docs/registro-decisiones.md`; `docs/distribucion-app.md` |
| APK firmado con la llave del equipo y huellas SHA-256 | `c18_firma_y_huellas.txt` (v1.0.0), `c18_firma_y_huellas_v1.0.1.txt` (v1.0.1) |
| Web por HTTPS con cabeceras de seguridad y la API en `/api` | `c18_web_https.txt` |

## 7. Pruebas funcionales en las tres plataformas

| Qué se ve | Evidencia |
|---|---|
| Documento de pruebas con resultados por plataforma | `docs/pruebas-plataformas.md` |
| Capturas de cada caso | `c19/android/`, `c19/windows/`, `c19/web/` |
| Pruebas automáticas | `docs/pruebas-app.md` |

## Uso de IA y decisiones

- Bitácora de IA: `docs/bitacora-ia.md` (filas de Chris de C1 a C19 y del tema visual).
- Decisiones de la app: D-09 (navegación), D-10 (arquitectura), D-11 (almacenamiento local), D-12 (recurso del dispositivo), D-13 (distribución) y D-14 (colores de estado e Inicio), en `docs/registro-decisiones.md`.
