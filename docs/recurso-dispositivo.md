# Recurso del dispositivo: escanear etiquetas QR (C15)

Cada planta tiene una **etiqueta QR** (botón **Ver etiqueta QR** en su detalle) para imprimirla y pegarla en la maceta. Desde **Mis plantas → Escanear etiqueta QR**, al leerla se abre esa planta.

## Comportamiento por plataforma

| Plataforma | Cámara | Si no se puede usar |
|---|---|---|
| **Android** | `mobile_scanner` pide el permiso `CAMERA` al abrir el escáner | Permiso negado → explica cómo darlo (Ajustes → Apps → plantas_app → Permisos → Cámara) y ofrece **escribir el código**; al regresar, "Ya di el permiso: usar la cámara" lo vuelve a intentar |
| **Web** | La cámara del navegador (pide permiso el navegador; requiere HTTPS o `localhost`) | Permiso negado → explica que se permite desde el candado de la barra de direcciones y ofrece escribir el código |
| **Windows (escritorio)** | **No se usa** (comportamiento alternativo) | Se abre directo la opción de escribir el código, que aparece en texto debajo del QR de la etiqueta |

Sin cámara disponible o con un error al abrirla, pasa lo mismo: mensaje claro y entrada manual. **Negar el permiso no rompe la app**: `mobile_scanner` no lanza una excepción, avisa por `errorBuilder`, y la pantalla cambia de modo.

En Android, el manifiesto declara `CAMERA` y `uses-feature camera` con `required="false"`. Así la app también se instala en dispositivos sin cámara, donde funciona la entrada manual.

## Seguridad: el QR es entrada no confiable

Cualquiera puede imprimir un QR, así que `lib/dominio/etiqueta.dart`:
- solo acepta `skibidis-planta:<id>`, con un id de letras, números y guiones, y largo máximo de 120;
- **nunca abre una URL** que venga en un QR (`https://…`, `javascript:…` se rechazan);
- rechaza intentos como `../../admin` o `1' OR '1'='1`;
- aunque el formato sea válido, **solo abre la planta si es del usuario** (si no, "No encontramos esa planta entre las tuyas"); los datos los sigue autorizando la API con el token.

## Pruebas (`test/escaner_test.dart`)

La cámara real no existe en una prueba, así que se usa un **escáner falso** que simula "permiso negado", "sin cámara" o "leyó tal QR" (la pantalla recibe el escáner por `constructorEscaner`).

- Negar el permiso no rompe la app: muestra el motivo, ofrece escribir el código y la app sigue funcionando (abre la planta y la navegación sigue).
- Volver a la cámara después de dar el permiso.
- Sin cámara disponible.
- QR válido → abre la planta; QR con URL → se rechaza; QR de una planta ajena → no se abre.
- Entrada manual inválida.
- **Windows:** no se abre la cámara y se escribe el código.
- El detalle muestra el QR y el código en texto.
- Sin desbordes a 360, 800 y 1280 px.
- Reglas de la etiqueta (formatos válidos e inválidos).

`arquitectura_test.dart` revisa que solo `lib/ui/escaner/` use `mobile_scanner` y `qr_flutter`.
