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
| Dónde | Teléfono real Honor XS (versión de Android no registrada) | Computadora de Chris (versión de Windows no registrada) | Navegador de escritorio en la computadora de Chris (versión no registrada) |
| API | `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api` | igual | igual (mismo dominio que la web) |
| Almacenamiento local | SQLite | `shared_preferences` | `shared_preferences` (almacenamiento del navegador) |
| Fecha | 2026-12-06 | 2026-12-06 | 2026-12-06 |
| Probó | Chris | Chris | Chris |

Cuenta de prueba: un correo **de prueba**, no uno personal real. La contraseña no se escribe aquí.

## 2. Casos de prueba

Resultado: ✅ pasa · ❌ falla (con nota) · ➖ no aplica en esa plataforma (con justificación).
Las capturas están en `docs/evidencias/c19/<plataforma>/` con el nombre del caso. Por ejemplo, `android/P05_nueva_planta.png`.

| Caso | Qué se hace | Qué se espera | Android | Windows | Web |
|---|---|---|---|---|---|
| **P01** Registro con validación | Se envía el formulario de registro vacío o con un correo inválido; luego se envía bien | Primero se ven los mensajes de error en los campos; luego se crea la cuenta y se entra (la API responde 201) | ➖ |✅ | ✅|
| **P02** Inicio de sesión | Una contraseña incorrecta (una sola vez); luego la correcta | Primero sale un mensaje de error claro, sin cerrar la app; luego se entra a Plantas | ✅|✅ | ✅|
| **P03** Lista de plantas | Abrir la pestaña Plantas | Se ven las plantas que trae la API. En teléfono es una lista; con 600 px o más, una cuadrícula |✅ |✅ |✅ |
| **P04** Detalle de planta | Tocar una planta | Se ven la especie, el espacio, la humedad (o "sin sensor" / "sin lecturas recientes") y el próximo riego |✅ |✅ |✅ |
| **P05** Nueva planta | Enviar el formulario con errores; luego llenarlo bien | Primero se ven las validaciones; luego la planta aparece en la lista y sigue ahí al volver a cargar | ✅ |✅ |✅|
| **P06** Registrar riego | En el detalle, registrar un riego (en ml) | Se actualiza el próximo riego; si había una alerta de riego pendiente, pasa a atendida | ➖ |✅ |✅ |
| **P07** Alertas | Abrir la pestaña Alertas | Se ven las alertas pendientes y el número en el ícono de la barra |✅ |✅ |✅ |
| **P08** Navegación adaptativa | Recorrer Plantas, Alertas y Perfil; en web, angostar la ventana y luego ensancharla | Con menos de 600 px, barra inferior; con 600 px o más, barra lateral (`NavigationRail`); el detalle usa 2 columnas a partir de 800 px | ✅| ✅| ✅|
| **P09** Recurso del dispositivo (QR) | Escanear la etiqueta QR de una planta | Android: pide el permiso de cámara, escanea y abre la planta; si se niega el permiso, ofrece escribir el id. Windows: entrada manual del id. Web: lo que corresponda (ver la nota). Un QR ajeno se rechaza | ✅ (C15) | ✅|✅ |
| **P10** Etiqueta QR | En el detalle, abrir "Etiqueta" | Se ve el QR `skibidis-planta:<id>` | ➖ |✅ | ✅|
| **P11** Sin conexión | Quitar la red (modo avión / desconectar el Wi-Fi o el cable / DevTools → Offline) y navegar | Sale el aviso de "sin conexión" abajo; se siguen viendo los datos guardados; la app no se cierra. Al volver la red, todo vuelve a la normalidad | ➖ (C14) |✅ | ✅|
| **P12** Sesión guardada | Cerrar la app por completo y volver a abrirla | Se entra sin volver a iniciar sesión, con los datos guardados en el almacenamiento local | ➖ |✅ | ✅|
| **P13** Cerrar sesión | Perfil → Cerrar sesión | Vuelve al inicio; al reabrir la app, pide iniciar sesión otra vez (el token y los datos locales se borraron) | ➖ |✅ |✅ |

**Nota sobre P09 (recurso del dispositivo):**

- **Windows:** el paquete del escáner (mobile_scanner) no tiene soporte para Windows, y las computadoras de escritorio muchas veces no tienen cámara. Por eso la app ofrece siempre la entrada manual del id de la planta: se escribe el código (id) de la planta que aparece en su etiqueta. Es la alternativa que piden los lineamientos (evidencia en docs/recurso-dispositivo.md, C15).
- **Web:** el navegador pide permiso para usar la cámara de la computadora y escanea igual que en Android. Funciona porque la web se sirve por HTTPS. Si el usuario niega el permiso o no hay cámara, la app ofrece la misma entrada manual que Windows.
- **Android:** todo teléfono tiene cámara, y es el uso natural. El usuario está junto a la planta con el teléfono en la mano y escanea la etiqueta pegada en la maceta. En una computadora no es práctico, y muchas no tienen cámara.

**Android:** se probó en un teléfono real (Honor XS) con los cinco puntos que piden los lineamientos (comunicación con la API, visualización, captura de datos, navegación y adaptación de la interfaz). ➖ = no se repitió en Android porque se cubrió en Windows y web. El QR con la cámara y el permiso negado en Android ya tienen evidencia en C15 (`docs/evidencias/c15_android_permiso_negado.png`, `docs/recurso-dispositivo.md`), y el modo sin red en C14 (`docs/evidencias/c14_android_sin_red.png`).

Capturas de Android (`docs/evidencias/c19/android/`):

| Caso | Archivo |
|---|---|
| P02 Inicio de sesión | `A1_api_login.png` |
| P03 y P08 Lista y navegación | `A5_adaptacion_horizontal.png`, `A4_navegacion_alertas.png` |
| P04 Detalle | `A2_visualizacion_detalle.png` |
| P05 Nueva planta | `guardar_vacio.png` (validación), `Guardar_proceso.png`, `Guardar_correcto.jpg`, `A3_captura_guardada.png` |
| P07 Alertas | `A4_navegacion_alertas.png` |

En Windows, la lista de plantas (P03) se ve en las capturas de P08 (`P08_ancha.png`, `P08_telefono.png`).

## 3. Fallas encontradas

| Caso | Plataforma | Qué pasó | Qué se hizo |
|---|---|---|---|
| P01 | Las tres | El registro respondió 503 (`NodoNoDisponible`) con cualquier estado. El nodo Norte, único escritor de las tablas globales (directorio de correos), estaba fuera de la VPN, y el `pg-nodo` de Sur estaba aislado por recrear `seguridad` sin recrear `pg-nodo`. La app mostró el aviso de error sin cerrarse; iniciar sesión y lo demás siguieron funcionando. | Se recreó el `pg-nodo` de Sur y se levantó el nodo Norte; después P01 pasó en Windows y web. Se reportó al equipo que Norte es un punto único de falla para los registros (pendiente de D-01). |
| Perfil | Las tres | La pantalla de perfil muestra el texto fijo «Sesión simulada…», que quedó de antes de conectar la API (C6). No afecta el funcionamiento. | Se quita del código en la rama `feature/chris-tema-jardin`. |

## 4. Firma

Revisado y completado por Chris · 2026-12-06. Las pruebas y las capturas son de ejecución real; la estructura del documento se hizo con ayuda de IA (`docs/bitacora-ia.md`).
