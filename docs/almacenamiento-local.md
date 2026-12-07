# Almacenamiento local de la app (C14)

La app guarda en el dispositivo una copia de lo último que trajo de la API, para mostrarla sin conexión, y guarda la sesión para no pedir la contraseña cada vez. La decisión y sus riesgos están en D-11 (`docs/registro-decisiones.md`).

## Qué se guarda y dónde

| Qué | Android | Web | Windows |
|---|---|---|---|
| Caché de plantas, especies y alertas | SQLite (`sqflite`), archivo `plantas_cache.db` en la carpeta privada de la app | `shared_preferences` → `localStorage` del navegador, clave `cache_plantas` | `shared_preferences` → archivo en la carpeta de datos de la app (`AppData`), clave `cache_plantas` |
| Sesión (token JWT y usuario) | `shared_preferences` (`sesion_token`, `sesion_usuario`) | igual, en `localStorage` | igual, en `AppData` |

`app.dart` elige la implementación: SQLite en Android y `shared_preferences` en web y escritorio, porque `sqflite` no funciona en web y en escritorio necesita otro paquete. Las dos cumplen la misma interfaz, `AlmacenLocal` (`lib/datos/local/almacen_local.dart`); las pruebas usan `AlmacenMemoria`.

**Nunca se guarda la contraseña.**

## Cómo se usa la caché

- Se guarda **una sola instantánea**, la más reciente: plantas, especies y alertas, con su fecha y el correo de quien tenía la sesión.
- Se muestra solo ante errores **temporales** de la API (sin red, tiempo agotado, errores 5xx), nunca ante un 401 o un 422.
- Nunca se muestra la instantánea de otra persona: se compara el correo.
- Mientras se ven datos guardados, la app muestra el aviso de sin conexión (`aviso_conexion.dart`) con la hora de la copia.
- Si lo guardado está dañado o es de una versión vieja, se ignora: la app no se cae.
- Al cerrar sesión se borran la caché y la sesión.

## Sesión guardada

Al iniciar sesión se guardan el token y el usuario. Al abrir la app, `restaurarSesion` los lee y entra directo. Si lo guardado está dañado, se ignora y se pide iniciar sesión. El token caduca a los 7 días (D-03).

## Límites

- Sin conexión solo se consulta. Agregar plantas, regar o atender alertas fallan con aviso, porque no hay cola de sincronización.
- El token queda sin cifrar en el almacenamiento privado de la app. Los riesgos aceptados y las mitigaciones están en D-11.

## Evidencias

`docs/evidencias/c14_android_sin_red.png`, `docs/evidencias/c14_windows_sin_red.PNG`, y en C19 `P11_sin_conexion.png` y `P12_sesion_guardada.png` de web y Windows. Pruebas: `app/test/almacen_local_test.dart` y `app/test/sin_conexion_test.dart`.
