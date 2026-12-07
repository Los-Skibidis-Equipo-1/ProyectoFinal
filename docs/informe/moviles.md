# Programación de Dispositivos Móviles

> **Estado:** redactado con IA (Claude) a partir de lo que consta en el repositorio (`docs/bitacora-ia.md`, filas C1 a C19 de Chris), para que **Chris lo lea, corrija y apruebe en el pull request**. Cada cifra y cada ruta salen de un archivo del repositorio. Las conclusiones (sección 4) están escritas en primera persona de Chris con base en lo que su bitácora dice que le falló y qué corrigió; **son suyas hasta que él las apruebe o las reescriba**.

Responsable: Christopher Orlando Jáuregui Rangel (issues C1 a C19 de la app, #42 a #60).

## 1. Presentación

Este apartado describe la aplicación del sistema de cuidado de plantas: una sola base de código en Flutter y Dart (`app/`) que corre como app de Android, como aplicación nativa de Windows y como página web servida por HTTPS desde la máquina virtual de Azure. La app deja registrar una cuenta y entrar, dar de alta plantas, ver su estado y su próximo riego, registrar riegos, atender alertas y escanear la etiqueta QR de una planta. Todos los datos viven en la API en Python; la app guarda una copia local para seguir mostrando las plantas sin conexión.

## 2. Introducción

Los lineamientos piden una aplicación multiplataforma con una misma base de código, interfaz adaptativa, separación entre lógica, datos e interfaz, un recurso del dispositivo, persistencia local y consumo de la API, versiones instalables o ejecutables para las tres plataformas y pruebas funcionales en cada una (requisitos c.1 a c.7 de los lineamientos). Este apartado sigue ese orden.

La app es solo un cliente: no guarda reglas que la API deba decidir. La región y la persona salen del token que da la API, y la app nunca manda una región por su cuenta. Las reglas que sí repite (límites de los campos, tipos de espacio, cuándo toca regar) se copiaron de la base de datos y de la API y una prueba las compara, para que el aviso salga antes de mandar la petición y no por error del servidor.

## 3. Contenido

### 3.1 Una base de código, tres plataformas (c.1, C1)

- `app/` se creó con `flutter create` solo para las tres plataformas (Android, web y Windows), con la organización `mx.edu.uaa.skibidis`; la versión actual es `1.0.1+3` (`app/pubspec.yaml`).
- Paquetes de la app: `go_router`, `http`, `sqflite`, `shared_preferences`, `mobile_scanner` y `qr_flutter`; cada uno se verificó en pub.dev antes de usarlo (`docs/dependencias.md`).
- Evidencia de que corre en las tres: `docs/evidencias/c3_android.png`, `c3_web_ancha.png` y `c3_windows.png` (C3) y las pruebas funcionales de C19 (`docs/pruebas-plataformas.md`). Windows se ejecuta como aplicación nativa (`plantas_app.exe`), no dentro de un navegador.

### 3.2 Material Design, navegación, formularios y diseño adaptativo (c.2, C3 a C6)

- **Navegación con `go_router`** (D-09): rutas con URL, rutas protegidas por sesión en un solo lugar (`redirect`) y la pila de cada sección guardada al cambiar de pestaña. El corte adaptativo está en **600 px de ancho**: barra inferior (`NavigationBar`) por debajo y barra lateral (`NavigationRail`) a partir de ahí; el detalle de una planta pasa a dos columnas a los 800 px. Se decide por el ancho y no por la plataforma, para que una ventana angosta de Windows o del navegador también se adapte (`lib/ui/navegacion/marco_adaptativo.dart`).
- **Pantallas:** inicio de sesión, registro, Inicio (resumen del jardín), lista de plantas, detalle, alta de planta, alertas, perfil y escáner (`lib/ui/`).
- **Formularios con validación** (`lib/dominio/validaciones.dart`): correo, contraseña de al menos 8 caracteres, nombre y apellidos con máximos de 80 y 120, estado de 1 a 32, apodo, tipo de espacio y cantidad de riego de 1 a 20 000 ml. Esas reglas se tomaron de la API (`docs/openapi.json`) y de los `CHECK` de la base (`db/01_esquema.sql`), y no se inventaron.
- **Lista adaptativa:** una columna en teléfono y cuadrícula de 2 o 3 columnas en pantallas anchas. Las pruebas abren cada pantalla a 360, 800 y 1280 px y fallan si Flutter reporta un desborde (`docs/pruebas-app.md`).
- **Tema visual** (`lib/ui/tema.dart`, versión 1.0.1): paleta de jardín con claro y oscuro, y colores de estado (óptimo, atención, crítico). El color nunca va solo: cada estado también tiene ícono y texto (`docs/arquitectura-app.md`).

### 3.3 Estado, componentes reutilizables y patrón de diseño (c.3, C7)

- **Patrón MVVM con repositorios** (D-10), sin paquetes de estado externos: dominio en Dart puro (`lib/dominio/`), datos detrás de las interfaces `RepositorioPlantas` y `RepositorioSesion` (`lib/datos/`), controladores con `ChangeNotifier` (`lib/ui/estado/`) y vistas (`lib/ui/`). La única raíz de composición es `lib/app.dart`: cambiar de datos en memoria a la API fue cambiar ese archivo, sin tocar pantallas ni controladores.
- **Widgets `Stateful` solo donde hay estado propio** (formularios, el interruptor de la contraseña, el filtro de alertas, el botón de riego mientras guarda) y `Stateless` en el resto; la tabla completa está en `docs/arquitectura-app.md`.
- **Resultados sin excepciones en la pantalla:** las acciones devuelven `Resultado` (`Exito` o `Fallo`, clase `sealed`), así que el analizador obliga a atender los dos casos.
- **Reglas de capas vigiladas:** `test/arquitectura_test.dart` lee los `import` de cada archivo y falla si una vista importa de `datos/` o si el dominio importa Flutter.

### 3.4 Recurso del dispositivo: cámara y etiqueta QR (c.4, C15)

- Cada planta tiene una etiqueta QR (`skibidis-planta:<id>`) que se imprime y se pega en la maceta; desde la lista, **Escanear etiqueta QR** abre esa planta (`docs/recurso-dispositivo.md`).
- **Permisos:** en Android, `mobile_scanner` pide el permiso `CAMERA` al abrir el escáner; el manifiesto declara `uses-feature camera` con `required="false"` para que la app también se instale en equipos sin cámara. Si se niega el permiso, la app explica cómo darlo y ofrece escribir el código; negarlo no la cierra (`docs/evidencias/c15_android_permiso_negado.png`).
- **Comportamiento alternativo por plataforma:** Windows no usa la cámara (el paquete del escáner no lo soporta) y abre directo la entrada manual del código (`c15_windows_alternativa.png`); en web usa la cámara del navegador por HTTPS y, si no hay permiso o cámara, la misma entrada manual.
- **El QR es entrada no confiable:** solo se acepta el formato `skibidis-planta:<id>` con un id de letras, números y guiones de hasta 120 caracteres; nunca se abre una URL que venga en un QR (`https://…` y `javascript:…` se rechazan) y solo se abre la planta si es de quien la escanea; la API sigue autorizando los datos con el token (`lib/dominio/etiqueta.dart`).

### 3.5 Persistencia local y consumo de la API (c.5, C13 y C14)

- **API por HTTPS con peticiones asíncronas y JSON** (`lib/datos/api/cliente_api.dart`): token en el encabezado `Authorization`, tiempo límite de 15 s y conversión de cualquier falla (sin internet, tiempo agotado, 401, 404, 409, 422, 5xx, JSON inválido) en un mensaje comprensible con «Reintentar». Rutas y campos se tomaron de `docs/openapi.json` (`docs/app-api.md`).
- **La dirección de la API no está en el código:** se lee al compilar de `app/config/*.json` con `--dart-define-from-file`; sin ese archivo la app corre en modo demo con datos en memoria, que es como corren las pruebas y el CI. En Android, el HTTP sin cifrar solo se permite en la compilación de depuración.
- **Almacenamiento local por plataforma** (`docs/registro-decisiones.md`, decisión de C14): SQLite (`sqflite`) en Android y `shared_preferences` en web (`localStorage`) y en Windows, porque `sqflite` no funciona en web; ambas cumplen la misma interfaz `AlmacenLocal`. Se guarda una copia de plantas, especies y alertas, y la sesión (token y correo, **nunca la contraseña**). Al cerrar sesión se borra todo.
- **Sin conexión:** si la API falla por un error temporal, la app muestra lo guardado con un aviso «Sin conexión»; «Reintentar» lo quita al volver la red. Se comprobó en un emulador de Android en modo avión y en Windows sin wifi (`docs/evidencias/c14_android_sin_red.png`, `c14_windows_sin_red.PNG`).
- **Límite que el equipo acepta:** el token queda sin cifrar en el almacenamiento privado de la app; Android lo aísla de otras apps, pero con *root* o con un respaldo sin cifrar se podría leer. Está dicho en el registro de decisiones y el token vence a los 7 días (D-03).

### 3.6 Generación, compilación y distribución (c.6, C18)

- Un solo script construye los tres entregables: `app/scripts/construir_entregables.ps1 -Version X.Y.Z` deja en `dist/vX.Y.Z/` el APK, el zip de Windows, el zip de la web y `SHA256SUMS.txt` (`docs/distribucion-app.md`).
- **Android:** `skibidis-plantas-vX.Y.Z.apk` en la Release de GitHub, **firmado con la llave del equipo** (alias `skibidis`, RSA 2048), verificado con `apksigner` (`docs/evidencias/c18_firma_y_huellas.txt` y `c18_firma_y_huellas_v1.0.1.txt`). La llave y sus contraseñas no están en el repositorio ni se pasaron a la IA (D-06 y bitácora).
- **Windows:** `skibidis-plantas-windows-vX.Y.Z.zip` con `plantas_app.exe` y sus DLL; Windows puede mostrar SmartScreen porque el ejecutable no tiene certificado comercial, y la guía dice cómo continuar.
- **Web:** archivos estáticos servidos por Caddy junto a la API, en `https://skibidis-plantas.chilecentral.cloudapp.azure.com/`; la API queda en `/api` del mismo dominio, así que no hace falta CORS. La app valida el certificado sin excepciones (sin `badCertificateCallback` ni `HttpOverrides`, `docs/evidencias/c12_app_valida_certificado.txt`).
- Hay dos versiones publicadas, `v1.0.0` y `v1.0.1` (esta última con el tema de jardín y la pantalla de Inicio). Las capturas de C19 son de la `v1.0.0`.
- **Probado en equipos distintos al de desarrollo** (`docs/distribucion-app.md`, sección 5): web en la computadora de Andrea y en el teléfono de Alexa, y Windows en la computadora de Alexa, además del teléfono Android de Chris.

### 3.7 Pruebas (c.7, C8, C19 y C2)

- **Pruebas automáticas:** `flutter analyze` y `flutter test` corren en el CI en cada cambio (job `app-flutter`, Flutter 3.47.0). Al terminar C15 pasaban **219 pruebas** (dominio, repositorios, controladores con repositorios falsos sin red, pantallas, escáner con un escáner falso y las reglas de arquitectura); el detalle por archivo está en `docs/pruebas-app.md`. Es la cifra de la bitácora de C15; después se agregaron pruebas del tema y de Inicio, y **Chris debe confirmar el total actual** con `flutter test`.
- **Pruebas funcionales en las tres plataformas** (`docs/pruebas-plataformas.md`, 2026-12-06): 13 casos (registro, inicio de sesión, lista, detalle, alta, riego, alertas, navegación adaptativa, QR, etiqueta, sin conexión, sesión guardada y cierre de sesión) con capturas de ejecución real en `docs/evidencias/c19/`. Android se probó en un teléfono real (Honor XS), Windows con el `.exe` de la Release y la web con la dirección publicada. Los casos que no se repitieron en Android están marcados con ➖ y su razón.
- **Una falla real que esas pruebas encontraron:** el registro respondía 503 con cualquier estado. El nodo Norte, único escritor del directorio de correos, estaba fuera de la VPN, y el `pg-nodo` de Sur había quedado aislado por recrear el contenedor `seguridad` sin recrear `pg-nodo`. La app mostró el aviso sin cerrarse y el resto siguió funcionando; se recrearon los contenedores y el caso pasó en Windows y web. Queda como riesgo conocido que Norte es un punto único de falla para los registros.

### 3.8 Lo que no se hizo o no se probó

- **Notificaciones** (C20, #61): opcionales según el issue y no se implementaron.
- **No se registró la versión de Android ni de Windows** de los equipos de prueba (el documento de C19 lo dice así).
- El caso de registro (P01) no se repitió en Android; las capturas de C19 corresponden a la `v1.0.0`, no a la `v1.0.1`.
- No hay pruebas de integración automáticas que corran la app completa en un dispositivo: las pruebas de pantalla corren con `flutter test` y la prueba en dispositivo fue manual.
- La alerta de riego pendiente no la crea ningún proceso todavía (las de humedad salen de un trigger de la base cuando llega una lectura), por lo que la pantalla de Alertas puede verse vacía; la pantalla de Inicio sí muestra el riego atrasado porque lo calcula la app (`docs/arquitectura-app.md`).

## 4. Conclusiones

> Borrador en primera persona de Chris, escrito con base en su bitácora (`docs/bitacora-ia.md`, filas C1 a C19). **Chris debe leerlo, cambiar lo que no sea cierto y aprobarlo o reescribirlo con sus palabras**; los lineamientos no permiten entregar conclusiones redactadas con IA sin esa revisión.

La app quedó corriendo de punta a punta en Android, Windows y web desde una sola base de código y consumiendo la API real por HTTPS: registro, sesión, plantas, riego, alertas, escáner QR y copia local para ver las plantas sin conexión. Lo que más pesó fue separar el dominio, los datos y las vistas desde C7: cuando llegó el momento de conectar la API (C13) y la caché local (C14) bastó con crear repositorios que cumplían las mismas interfaces y cambiar `app.dart`, y las pantallas y sus pruebas no se tocaron.

Lo que aprendí de la IA en este componente es que escribe rápido pero no conoce el sistema real. Al comparar sus pantallas con la base y la API aparecieron datos que no coincidían: los tipos de espacio de las plantas no eran los del `CHECK` de la base, los tipos de alerta tampoco, y la regla del próximo riego no era la de `fn_proximo_riego`. En los tres casos lo corregí contra `db/01_esquema.sql` y `db/04_funciones.sql` y no contra lo que la IA suponía. Lo mismo me pasó con la infraestructura: una primera versión de `nodo.nft` usaba `flush ruleset` y borraba el NAT del DNS interno de Docker, así que la VPN dejó de resolver el centro; la corregí reemplazando solo la tabla `inet filtro`. Y al probar fail2ban me bloqueé a mí mismo porque en modo `aggressive` cada intento fallido de SSH cuenta doble; quedó anotado en `docs/registro-seguridad.md`.

Las pruebas en las tres plataformas también encontraron lo que las pruebas automáticas no veían: el registro devolvía 503 porque un nodo estaba fuera de la VPN, y eso no lo detecta ninguna prueba de widget con una API falsa. Por eso guardo la evidencia de ejecución real de C19 junto a las pruebas automáticas.

Con más tiempo haría tres cosas: guardar el token cifrado en el dispositivo (hoy está sin cifrar y lo declaré como riesgo), implementar las notificaciones de C20 y automatizar pruebas de la app completa en un dispositivo, que hoy son manuales. También registraría la versión de Android y de Windows de cada prueba, que no anoté.

Sobre la IA: me ayudó a escribir pantallas, formularios y scripts más rápido, pero cada parte que entrego la revisé contra la API y la base y puedo explicarla y modificarla sin ella. El detalle de qué se usó, qué falló y cómo se verificó está en `uso-de-ia.md`.

## 5. Bibliografía

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes, apartado IV c.
- Flutter, documentación oficial: `https://docs.flutter.dev/` y, en particular, la guía de arquitectura de aplicaciones (`https://docs.flutter.dev/app-architecture`), que es la base de la decisión D-10.
- Dart, documentación oficial: `https://dart.dev/`.
- Material Design 3: `https://m3.material.io/`, para los tamaños de ventana compactos y medianos que justifican el corte de 600 px (D-09).
- Paquetes de la app, con la versión fija y la fuente de `docs/dependencias.md`: `go_router` (`https://pub.dev/packages/go_router`), `http` (`https://pub.dev/packages/http`), `sqflite` (`https://pub.dev/packages/sqflite`), `shared_preferences` (`https://pub.dev/packages/shared_preferences`), `mobile_scanner` (`https://pub.dev/packages/mobile_scanner`) y `qr_flutter` (`https://pub.dev/packages/qr_flutter`).
- Documentos del propio repositorio: `docs/arquitectura-app.md`, `docs/app-api.md`, `docs/recurso-dispositivo.md`, `docs/distribucion-app.md`, `docs/pruebas-app.md`, `docs/pruebas-plataformas.md` y `docs/registro-decisiones.md` (D-03, D-09, D-10 y la decisión de almacenamiento local de C14).
