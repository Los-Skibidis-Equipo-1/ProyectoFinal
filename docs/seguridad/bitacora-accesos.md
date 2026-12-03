# Bitácora de accesos de la API (B13)

Responsable: Andrea Guadalupe Pérez Jiménez. Issue #33. Código: `api/plantas/web/accesos.py`. Pruebas: `api/tests/web/test_bitacora_accesos.py`.

## Qué registra

Cada petición deja **una línea JSON**. Ejemplo de un inicio de sesión fallido (los valores son de mentira):

```json
{"momento":"2026-12-02T22:10:31.402+00:00","id_peticion":"9f1c0d7e5b2a4c6e8a3b1d2f4e5a6b7c","metodo":"POST","ruta":"/sesion","estado":401,"resultado":"rechazado","duracion_ms":212.4,"cliente":"10.10.0.3","evento":"sesion_fallida","huella_correo":"3fa91c0be7d2"}
```

| Campo | Qué es |
|---|---|
| `momento` | Fecha y hora en UTC |
| `id_peticion` | Identificador de la petición; también va en la cabecera de respuesta `X-Id-Peticion`, para que alguien que reporte un problema pueda dar ese número |
| `metodo`, `ruta` | Método HTTP y **plantilla** de la ruta (`/plantas/{planta_id}`), nunca los valores |
| `estado`, `resultado` | Código HTTP y `ok` (menor de 400), `rechazado` (4xx) o `error` (5xx) |
| `duracion_ms` | Cuánto tardó la API |
| `cliente` | Dirección del par que se conectó (ver «Límites») |
| `evento` | Solo en lo que más importa revisar: `sesion_iniciada`, `sesion_fallida`, `registro_creado`, `registro_rechazado`, `token_rechazado` (401 en una ruta privada) y `acceso_denegado` (403) |
| `usuario_id`, `region_id` | Quién fue, solo si traía un token válido |
| `huella_correo` | Solo en `/sesion` y `/registro`: los primeros 12 caracteres del HMAC del correo |
| `ruta_pedida` | Solo si la ruta no existe: lo pedido, recortado a 100 caracteres |

Nivel: `WARNING` para 401, 403 y 413; `ERROR` para 5xx; `INFO` para el resto.

## Qué nunca se escribe

- Contraseñas ni el cuerpo de la petición.
- El token ni ninguna cabecera (tampoco `Authorization`).
- La cadena de consulta (`?algo=...`) ni los valores de los parámetros de la ruta.
- El correo en claro. La huella permite ver que alguien insiste con la misma cuenta, pero no recuperar el correo (es parte de un HMAC con una llave que no está en el repositorio).

Hay pruebas que mandan contraseñas, tokens, correos y consultas conocidos y comprueban que ninguno aparece en lo escrito.

**Líneas falsificadas:** todo va dentro de `json.dumps` con `ensure_ascii=True`, así que un salto de línea o un carácter de control en la ruta queda escapado y no puede crear otra línea (`test_un_salto_de_linea_en_la_ruta_no_crea_otra_linea`).

## Dónde se escribe

| `API_BITACORA_ACCESOS` | Resultado |
|---|---|
| No existe | La salida de errores del proceso (`docker logs`) |
| Ruta de un archivo | Ese archivo (la carpeta se crea si falta), con permisos 600 y rotación: 5 archivos anteriores de hasta 5 MiB |

Si el archivo no se puede abrir, la API **no arranca** (`ConfiguracionInvalida`): es mejor eso que correr sin bitácora.

## Cómo ver los intentos fallidos

Con la bitácora en un archivo (Linux o la VM de Azure):

```bash
grep '"evento":"sesion_fallida"' /var/log/plantas/accesos.log
# Cuántos intentos fallidos tuvo cada huella (quien insiste con una misma cuenta):
grep '"evento":"sesion_fallida"' /var/log/plantas/accesos.log | grep -o '"huella_correo":"[0-9a-f]*"' | sort | uniq -c | sort -rn
```

Con `docker logs` (PowerShell): `docker logs api 2>&1 | Select-String sesion_fallida`.

## Límites (para la defensa)

- **No bloquea a nadie.** Registrar los intentos fallidos no los frena: sigue sin haber límite de intentos (ver D-03, sección 5). Esta bitácora es lo que permitiría detectar y decidir un bloqueo.
- **`cliente` puede ser la dirección del proxy.** Detrás del proxy de Azure será la del proxy hasta que se decida en qué confiar de `X-Forwarded-For`. No se lee esa cabecera porque cualquiera puede inventarla (hay una prueba).
- **Datos personales.** La dirección IP y el `usuario_id` son datos personales: B20 (aviso de privacidad) debe mencionarlos, y la rotación (5 × 5 MiB) fija cuánto tiempo se conservan.
- **Un archivo por proceso.** Si se corren varios procesos de `uvicorn` con el mismo archivo, la rotación puede perder líneas; con un solo proceso o `docker logs` no hay problema.
