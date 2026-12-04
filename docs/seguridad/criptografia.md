# Criptografía aplicada (B18)

Dos herramientas en `api/plantas/seguridad/`, con sus pruebas en
`api/tests/seguridad/`. La decisión y sus alternativas están en D-06
(`docs/registro-decisiones.md`).

| Necesidad | Herramienta | Algoritmo | Módulo |
|---|---|---|---|
| Que un dato no se pueda leer ni cambiar sin la llave | Cifrado | AES-256-GCM | `cifrado.py` |
| Demostrar que un archivo no cambió desde que lo firmó su autor | Firma digital | Ed25519 (SHA-256 del archivo) | `firmas.py` |

Otras piezas de criptografía que ya existen y no se tocan: `scrypt` para las
contraseñas, HMAC-SHA256 para el correo (B6) y la credencial de dispositivo
(B15), JWT HS256 para la sesión (B11), TLS 1.3 entre nodos (A14) y el respaldo
cifrado de A17 (en shell, AES-256-CBC más HMAC).

## 1. Cifrado de un dato (AES-256-GCM)

**Qué hace.** Convierte un texto pequeño (hasta 4096 bytes) en un token
`c1.<base64url>`. El token contiene un *nonce* aleatorio de 12 bytes, el
texto cifrado y una etiqueta de autenticación de 16 bytes.

**Por qué GCM.** Cifra y comprueba la integridad en una sola operación. Si
alguien cambia un byte, usa otra llave o pide el dato con otro contexto, el
descifrado falla con `DescifradoFallido` y no devuelve texto. Con CBC hay
que agregar un HMAC aparte (como hace A17) y es fácil olvidar comprobarlo
antes de descifrar.

**El nonce.** Se genera con `os.urandom(12)` en cada cifrado. Por eso cifrar
dos veces `"Ana"` da dos tokens distintos. Repetir un nonce con la misma
llave rompe GCM; con 96 bits al azar eso no pasa en el volumen de este
proyecto (la recomendación de NIST es no pasar de unos 2³² cifrados por
llave, y aquí hay cientos de miles de usuarios como máximo).

**El contexto.** Es una etiqueta (por ejemplo `usuario.nombre`) que entra al
cálculo como «datos asociados» pero no se guarda. Si alguien copia el valor
cifrado de una columna a otra, el descifrado falla.

**La llave.**
- 32 bytes aleatorios en base64url, en la variable `CIFRADO_LLAVE` del
  `.env` (que no se sube al repositorio).
- Se crea con `python -m plantas.seguridad.cifrado generar-llave`.
- Debe ser distinta de las otras tres llaves de la API; `desde_entorno`
  lo comprueba y se niega a arrancar si coincide.
- Es el único secreto: **si se pierde, lo cifrado no se recupera**.

### Uso en línea de comandos

El texto entra por la entrada estándar (no como argumento) para que no
quede en el historial de la terminal.

```powershell
cd api
$env:CIFRADO_LLAVE = python -m plantas.seguridad.cifrado generar-llave
"Ana Lopez" | python -m plantas.seguridad.cifrado cifrar --contexto usuario.nombre
```

Resultado de una corrida real (el token cambia en cada ejecución):

```
c1.Le-c9bcYvlG_hcVKvLXGNbu1Av0xQXVNKUUaO…
```

Descifrar con el contexto correcto devuelve `Ana Lopez`. Con otro contexto:

```
No se pudo completar: No se pudo descifrar: la llave, el contexto o los datos no son los correctos
```

(El código de salida es 1.)

### Uso desde Python

```python
from plantas.seguridad.cifrado import Cifrador

cifrador = Cifrador.desde_entorno(os.environ)
token = cifrador.cifrar("Ana Lopez", "usuario.nombre")
cifrador.descifrar(token, "usuario.nombre")   # "Ana Lopez"
```

## 2. Firma de archivos (Ed25519)

**Qué hace.** `firmar` calcula el SHA-256 del archivo y lo firma con la
llave privada; guarda la firma (64 bytes en base64) en `<archivo>.firma`.
`verificar` recalcula el SHA-256 y comprueba la firma con la llave pública.
Lo que se firma es `plantas-firma-v1|` más el resumen: el prefijo evita que
la misma firma sirva para otro uso, y el resumen permite firmar archivos
grandes leyéndolos por pedazos (tope de 512 MiB).

**Por qué Ed25519.** Llaves y firmas cortas, firma determinista (sin
nonce que se pueda repetir por error, que es el fallo famoso de ECDSA) y
una API sin parámetros que elegir mal.

**Quién guarda qué.**

| Archivo | Quién lo tiene | ¿Se sube al repo? |
|---|---|---|
| Llave privada `.pem` | Solo quien firma, fuera del repositorio | **Nunca** (`*.pem` está en `.gitignore`) |
| Llave pública `.pub.pem` | Quien verifica | Sí, si se quiere publicar (agregar excepción en `.gitignore`) |
| `<archivo>.firma` | Viaja con el archivo | Sí |

La llave privada se crea con permisos `600` y, si existe `FIRMA_LLAVE_CLAVE`
(12 caracteres o más), el PEM se cifra con esa contraseña. `generar-par` no
sobrescribe una llave existente.

### Uso en línea de comandos

```powershell
cd api
# Una sola vez, FUERA del repositorio (ejemplo: C:\llaves\)
$env:FIRMA_LLAVE_CLAVE = "<una contraseña larga que solo tú sabes>"
python -m plantas.seguridad.firmas generar-par --privada C:\llaves\firma.pem --publica C:\llaves\firma.pub.pem

# Firmar y verificar
python -m plantas.seguridad.firmas firmar ..\respaldo.tar --privada C:\llaves\firma.pem
python -m plantas.seguridad.firmas verificar ..\respaldo.tar --publica C:\llaves\firma.pub.pem
```

Corrida real de la verificación, antes y después de cambiar el archivo:

```
Firma correcta: el archivo no cambió
No se pudo completar: La firma no corresponde al archivo      (código de salida 1)
```

## 3. Qué se prueba

`api/tests/seguridad/test_cifrado.py` y `test_firmas.py` (61 pruebas):

| Caso | Resultado esperado |
|---|---|
| Cifrar y descifrar | Vuelve el mismo texto; el token no contiene el texto |
| Cifrar dos veces lo mismo | Dos tokens distintos |
| Un byte del token cambiado | `DescifradoFallido` |
| Otra llave u otro contexto | `DescifradoFallido` |
| Token vacío, sin prefijo, base64 inválido, enorme | `DescifradoFallido` (mismo mensaje) |
| Llave de 16 o 33 bytes, no base64 o igual a otra llave de la API | `ConfiguracionInvalida` sin mostrar la llave |
| Archivo firmado y sin cambios | Verificación correcta |
| **Archivo alterado después de firmar** (un byte) | `FirmaInvalida` |
| Firma alterada, mal formada o de otro archivo | `FirmaInvalida` |
| Llave pública de otra persona | `FirmaInvalida` |
| Llave privada cifrada sin contraseña o con otra | `ConfiguracionInvalida` |
| Llave de otro tipo (curva P-256) o archivo que no es llave | `ConfiguracionInvalida` |
| Archivo inexistente, demasiado grande o no escribible | `ArchivoNoDisponible` / `ArchivoDemasiadoGrande` |

## 4. Qué NO cubre (límites)

- **Sin rotación de llaves.** El token `c1` no dice con qué llave se cifró.
  Para cambiar la llave hay que descifrar todo con la vieja y cifrar con la
  nueva. Si se necesitara, se agregaría un identificador de llave (`c2`).
- **Sin gestor de secretos.** Las llaves viven en `.env` y en archivos
  locales; en producción lo normal sería Azure Key Vault o similar.
- **Sin certificados ni revocación en la firma.** Quien verifica debe
  obtener la llave pública por un canal de confianza (en persona o por un PR
  revisado). Si la llave privada se filtra, no hay forma de «revocarla»
  salvo publicar otra llave pública y dejar de confiar en la anterior.
- **Es una herramienta, aún no está conectada a un campo de la base de
  datos.** Qué dato cifrar y qué archivos firmar es la decisión pendiente de
  D-06 (sección 3).
- **Un atacante con acceso al servidor y al `.env` tiene la llave.** El
  cifrado protege contra quien robe solo la base de datos o un respaldo.
- La API usa la biblioteca `cryptography`; no se implementó ningún
  algoritmo a mano.

## 5. Cómo se defiende (preguntas probables)

- **¿Por qué no cifrar con AES-CBC?** No autentica: hace falta un HMAC aparte
  y verificarlo antes de descifrar. GCM lo hace junto.
- **¿Qué pasa si se repite el nonce?** Con la misma llave, un atacante podría
  recuperar la XOR de los textos y falsificar etiquetas. Por eso es aleatorio
  y nuevo en cada cifrado, y por eso hay un tope de tamaño.
- **¿Cifrar es lo mismo que firmar?** No. Cifrar da confidencialidad (nadie
  lee); firmar da integridad y autoría (nadie cambia sin que se note) pero el
  archivo sigue legible.
- **¿Por qué la firma usa llave pública y privada?** Para que quien verifica
  no pueda firmar: con HMAC la misma llave firma y verifica.
- **¿Dónde está la llave?** En `.env` (`CIFRADO_LLAVE`) y en un `.pem` fuera
  del repositorio. Nunca en chats, commits ni bitácoras.
