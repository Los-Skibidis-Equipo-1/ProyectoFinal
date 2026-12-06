# Pruebas funcionales en las 3 plataformas (C19)

Estado: **BORRADOR. Falta que Chris lo revise, complete lo marcado PENDIENTE y lo firme.** Este documento solo reúne lo que ya consta en `docs/evidencias/` (cada captura se abrió y se describe lo que se ve) y dice con claridad lo que no hay. No se inventa ningún resultado de prueba.

Plataformas: **Web** (HTTPS en la VM de Azure), **Android** (APK firmado de la Release v1.0.0) y **Windows** (zip de la Release v1.0.0). Cómo se instala cada una: `docs/distribucion-app.md`. Pruebas automáticas de la app (no sustituyen a estas): `docs/pruebas-app.md`.

## 1. Qué se comprueba en cada plataforma

1. Abre o instala sin errores.
2. Registro e inicio de sesión con una cuenta de prueba.
3. Lista y detalle de plantas, con datos de la API.
4. Registrar un riego.
5. Comportamiento **sin red** (mensaje claro y datos guardados, sin cerrarse).
6. Escaneo de la etiqueta QR y su alternativa sin cámara (C15).

## 2. Evidencia que ya existe

| Plataforma | Archivo | Qué se ve | Fecha visible |
|---|---|---|---|
| Web | `c18/web_pc_desarrollo.png` | Navegador de escritorio en `https://skibidis-plantas.chilecentral.cloudapp.azure.com/#/plantas`: «Mis plantas» con la planta «nopalin» (Nopal · Casa) | No |
| Web | `c18/web_alexa.png` | Navegador de un teléfono (por sus barras parece Safari en iPhone) en el mismo dominio: «Mis plantas» con «nopalin» | Hora 6:35, sin fecha |
| Web | `c18/web_andrea.png` | Navegador de escritorio en `.../#/perfil`: el correo `usuarioprueba@ejemplo.com`, 0 plantas registradas y 0 alertas pendientes, y el texto «Sesión simulada. Tu nombre y tu región llegan con la conexión a la API.» | 08:35, 06/12/2026 |
| Android | `c14_android_sin_red.png` | Teléfono Android con modo avión: «Mis plantas» con «nopalin» y el aviso «Sin conexión. Mostrando datos guardados el 05/12/2026 22:34.» con botón Reintentar | Hora 10:40 |
| Android | `c15_android_permiso_negado.png` | Pantalla «Escanear etiqueta» con el permiso de cámara negado: explica cómo darlo en Ajustes y ofrece escribir el código | Hora 11:54 |
| Windows | `c13_config_local.png` | «Crear cuenta» con el formulario lleno y el aviso «No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo.» (junto al terminal de VS Code que corre la app) | No |
| Windows | `c13_sin_red.png` | Igual que la anterior, sin el terminal | No |
| Windows | `c13_lista_api_windows.png` | Detalle de «nopalin»: especie Nopal, espacio Casa, ubicación Jardín, sin sensor de humedad, «Próximo riego: Hoy» y botón «Registrar riego» | No |
| Windows | `c14_windows_sin_red.PNG` | «Mis plantas» con «nopalin» y «Sin conexión. Mostrando datos guardados el 05/12/2026 22:46.» | 05/12/2026 22:46 (la de los datos guardados) |
| Windows | `c15_windows_alternativa.png` | «Escanear etiqueta»: en escritorio no se usa la cámara y se escribe el código (36 caracteres) | No |
| Windows | `c15_windows_codigo_manual.png` | Detalle de «nopalin» abierto con ese código, «Próximo riego: Atrasado 1 día» | No |
| Windows | `c18/windows_alexa.png` | Aplicación `plantas_app` en tema oscuro, detalle de «nopalin», «Atrasado 1 día» | No |
| (sin plataforma) | `c15_etiqueta_qr.png` | Cuadro «Etiqueta de nopalin» con el QR y el código `skibidis-planta:<id>`; sin marco de ventana | No |
| Todas | `c18_firma_y_huellas.txt`, `c18_web_https.txt` | El APK firmado con la llave del equipo (huella SHA-256 `af214ef4…`), las huellas de los tres archivos de la Release v1.0.0 y la respuesta 200 de la web por HTTPS con sus cabeceras de seguridad | 06/12/2026 |

## 3. Lo que NO hay (y debe resolver Chris)

| Plataforma | Qué falta como evidencia |
|---|---|
| Android | Ninguna captura de la app **con red**: instalación del APK, registro o inicio de sesión, lista de plantas con datos de la API y registro de un riego. Solo hay modo avión y permiso negado |
| Windows | Ninguna captura del **inicio de sesión** ni del registro de un riego terminado; la última captura de cada flujo ya es la lista o el detalle |
| Web | Una captura desde una **red distinta a la de desarrollo** (datos móviles u otra casa) con registro e inicio de sesión; comportamiento sin red en la web; registrar un riego |
| Todas | Qué dispositivo y versión se usó en cada captura (Android: modelo y versión; Windows: 10 u 11; web: navegador) |

## 4. Diferencias entre este documento y `docs/distribucion-app.md` (sección 5)

Esa sección dice que Andrea probó la web desde un teléfono Android con Chrome y datos móviles (`web_datos_moviles_andrea.png`), que instaló el APK y vio sus plantas en un «Samsung Galaxy A__» (`android_andrea_registro.png`, `android_andrea_plantas.png`) y que Alexa abrió Windows e inició sesión (`windows_alexa_inicio.png`). **Ninguno de esos cuatro archivos existe** en `docs/evidencias/c18/` (hay `web_alexa.png`, `web_andrea.png`, `web_pc_desarrollo.png` y `windows_alexa.png`), el modelo del teléfono quedó como `A__`, y `web_andrea.png` es una ventana de escritorio, no un teléfono. Esas filas tampoco forman parte de la tabla (hay una línea en blanco antes). Hay que corregirlas o subir las capturas que faltan; este borrador no da por buenas esas filas.

Además, en `web_andrea.png` el perfil muestra «Sesión simulada». Chris debe confirmar si es un texto fijo de esa pantalla o si la web de Azure corre con una sesión simulada, porque la lista de las otras dos capturas de la web sí muestra una planta.

## 5. Tabla de pruebas funcionales (la completa Chris)

Se marca **con evidencia** solo lo que muestra una captura de la sección 2; el resto queda PENDIENTE hasta que alguien lo pruebe y suba la captura.

| Prueba | Web | Android | Windows |
|---|---|---|---|
| Abre o instala sin errores | Con evidencia (`web_pc_desarrollo`, `web_alexa`) | PENDIENTE (instalación) | Con evidencia (`windows_alexa`) |
| Registro / inicio de sesión | PENDIENTE (hay listas con datos, lo que sugiere sesión, pero no hay captura del inicio) | PENDIENTE | PENDIENTE (solo el formulario con error de red) |
| Lista de plantas con datos de la API | Con evidencia | PENDIENTE (solo la lista guardada sin red) | Con evidencia (`c13_lista_api_windows`, `c14_windows_sin_red`) |
| Detalle de planta | PENDIENTE | PENDIENTE | Con evidencia |
| Registrar un riego | PENDIENTE | PENDIENTE | PENDIENTE |
| Sin red: mensaje y datos guardados | PENDIENTE | Con evidencia (`c14_android_sin_red`) | Con evidencia (`c14_windows_sin_red`, `c13_sin_red`) |
| Escaneo de etiqueta: permiso de cámara negado | No aplica | Con evidencia (`c15_android_permiso_negado`) | No aplica (sin cámara) |
| Escaneo de etiqueta: alternativa con código | PENDIENTE | PENDIENTE | Con evidencia (`c15_windows_alternativa`, `c15_windows_codigo_manual`) |

## 6. Firma

Revisado y completado por: PENDIENTE (Chris) · fecha: PENDIENTE.
Cada integrante que participó debe poder explicar esto sin ayuda de la IA.
