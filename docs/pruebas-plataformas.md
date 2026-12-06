# Pruebas funcionales en las tres plataformas (C19)

Evidencia de que **la misma app** (una sola base de código en `app/`) corre y funciona en:
- **Android**: un APK instalado en un teléfono o en el emulador;
- **Windows**: la app nativa (`.exe`), no el navegador;
- **web**: la versión desplegada en Azure.

Todas usan la misma API en Azure. Cubre el punto 7 de Dispositivos Móviles en los lineamientos: navegación, visualización de información, captura de datos, comunicación con la API y adaptación de la interfaz.

Las pruebas automáticas (de widget) están en `docs/pruebas-app.md`. Esto es la prueba **manual** con la app real, usando exactamente los archivos de la Release v1.0.0 y la web publicada (`docs/distribucion-app.md`).

## 1. Qué se probó

| | Android | Windows | Web |
|---|---|---|---|
| Versión de la app | `skibidis-plantas-v1.0.0.apk` (Release v1.0.0, C18) | `plantas_app.exe` de `skibidis-plantas-windows-v1.0.0.zip` (Release v1.0.0) | https://skibidis-plantas.chilecentral.cloudapp.azure.com/ (v1.0.0) |
| Dónde | _(teléfono y modelo, o emulador `pixel_api35`, Android 15)_ | _(Windows 11, resolución)_ | _(navegador y versión)_ |
| API | `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api` | igual | igual (mismo dominio que la web) |
| Almacenamiento local | SQLite | `shared_preferences` | `shared_preferences` (almacenamiento del navegador) |
| Fecha | 2026-12-__ | 2026-12-__ | 2026-12-__ |
| Probó | Chris | Chris | Chris |

Cuenta de prueba: un correo **de prueba**, no uno personal real. La contraseña no se escribe aquí.

## 2. Casos de prueba

Resultado: ✅ pasa · ❌ falla (con nota) · ➖ no aplica en esa plataforma (con justificación).
Las capturas están en `docs/evidencias/c19/<plataforma>/` con el nombre del caso. Por ejemplo, `android/P05_nueva_planta.png`.

| Caso | Qué se hace | Qué se espera | Android | Windows | Web |
|---|---|---|---|---|---|
| **P01** Registro con validación | Se envía el formulario de registro vacío o con un correo inválido; luego se envía bien | Primero se ven los mensajes de error en los campos; luego se crea la cuenta y se entra (la API responde 201) | |✅ | ✅|
| **P02** Inicio de sesión | Una contraseña incorrecta (una sola vez); luego la correcta | Primero sale un mensaje de error claro, sin cerrar la app; luego se entra a Plantas | ✅|✅ | ✅|
| **P03** Lista de plantas | Abrir la pestaña Plantas | Se ven las plantas que trae la API. En teléfono es una lista; con 600 px o más, una cuadrícula |✅ |✅ |✅ |
| **P04** Detalle de planta | Tocar una planta | Se ven la especie, el espacio, la humedad (o "sin sensor" / "sin lecturas recientes") y el próximo riego |✅ |✅ |✅ |
| **P05** Nueva planta | Enviar el formulario con errores; luego llenarlo bien | Primero se ven las validaciones; luego la planta aparece en la lista y sigue ahí al volver a cargar | |✅ |✅|
| **P06** Registrar riego | En el detalle, registrar un riego (en ml) | Se actualiza el próximo riego; si había una alerta de riego pendiente, pasa a atendida | |✅ |✅ |
| **P07** Alertas | Abrir la pestaña Alertas | Se ven las alertas pendientes y el número en el ícono de la barra |✅ |✅ |✅ |
| **P08** Navegación adaptativa | Recorrer Plantas, Alertas y Perfil; en web, angostar la ventana y luego ensancharla | Con menos de 600 px, barra inferior; con 600 px o más, barra lateral (`NavigationRail`); el detalle usa 2 columnas a partir de 800 px | ✅| ✅| ✅|
| **P09** Recurso del dispositivo (QR) | Escanear la etiqueta QR de una planta | Android: pide el permiso de cámara, escanea y abre la planta; si se niega el permiso, ofrece escribir el id. Windows: entrada manual del id. Web: lo que corresponda (ver la nota). Un QR ajeno se rechaza | | ✅|✅ |
| **P10** Etiqueta QR | En el detalle, abrir "Etiqueta" | Se ve el QR `skibidis-planta:<id>` | |✅ | ✅|
| **P11** Sin conexión | Quitar la red (modo avión / desconectar el Wi-Fi o el cable / DevTools → Offline) y navegar | Sale el aviso de "sin conexión" abajo; se siguen viendo los datos guardados; la app no se cierra. Al volver la red, todo vuelve a la normalidad | |✅ | ✅|
| **P12** Sesión guardada | Cerrar la app por completo y volver a abrirla | Se entra sin volver a iniciar sesión, con los datos guardados en el almacenamiento local | |✅ | ✅|
| **P13** Cerrar sesión | Perfil → Cerrar sesión | Vuelve al inicio; al reabrir la app, pide iniciar sesión otra vez (el token y los datos locales se borraron) | |✅ |✅ |

**Nota sobre P09 en web y Windows:** 
Windows: el paquete del escáner (mobile_scanner) no tiene soporte para Windows, y las computadoras de escritorio muchas veces no tienen cámara. Por eso la app ofrece siempre la entrada manual del id de la planta: se escribe el número que aparece bajo el QR de la etiqueta. Es la alternativa que piden los lineamientos (evidencia en docs/recurso-dispositivo.md, C15).
Web: el navegador pide permiso para usar la cámara de la computadora y escanea igual que en Android. Funciona porque la web se sirve por HTTPS. Si el usuario niega el permiso o no hay cámara, la app ofrece la misma entrada manual que Windows.
Android: Todo teléfono tiene cámara, y es el uso natural. El usuario está junto a la planta con el teléfono en la mano y escanea la etiqueta pegada en la maceta. En una computadora no es práctico, y muchas no tienen cámara.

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
