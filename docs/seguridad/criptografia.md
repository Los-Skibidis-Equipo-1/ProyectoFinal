# Criptografía aplicada (B18)

Dos herramientas en `api/plantas/seguridad/`, con sus pruebas en
`api/tests/seguridad/`. La decisión y sus alternativas están en D-06
(`docs/registro-decisiones.md`).

| Necesidad | Herramienta | Algoritmo | Módulo |
|---|---|---|---|
| Que un dato no se pueda leer ni cambiar sin la llave | Cifrado | AES-256-GCM | `cifrado.py` |
| Demostrar que un archivo no cambió desde que lo firmó su autor | Firma digital | Ed25519 (SHA-256 del archivo) | `firmas.py` |

Qué se protege con cada una (decisión D-06):

- **Se cifra:** las notas de los cuidados (`cuidado.notas`), en
  `api/plantas/servicios/jardin.py`. Ver la sección 1.1.
- **Se firma:** el respaldo cifrado de A17. Ver la sección 2.1.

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

### 1.1 Dónde se usa: las notas de los cuidados

**Por qué las notas.** Es el único campo de texto libre del sistema: la
persona puede escribir cualquier cosa («le puse abono porque me mudé», un
teléfono, un nombre). Los demás datos personales ya tienen otras capas
(fragmentación por región, enmascarado en las vistas, roles, TLS y respaldo
cifrado; ver `docs/datos/requerimientos.md`). Los nombres y apellidos **no**
se cifran: ver «Qué no cubre» (sección 4).

**Cómo funciona** (en `ServicioDePlantas`, entre la ruta y el repositorio):

| Momento | Qué pasa |
|---|---|
| `POST` de un cuidado con notas | Se valida (500 caracteres, sin caracteres raros) y se revisa que midan ≤ 344 bytes. Se cifra con el contexto `cuidado.notas\|<planta_id>` y **lo único que llega a PostgreSQL es el token**. La respuesta al cliente lleva la nota en texto normal |
| `GET` de los cuidados | Se leen los tokens y se descifran antes de responder |
| Nota guardada antes del cifrado (no empieza con `c1.`) | Se muestra tal cual |
| Nota que no se puede descifrar (alterada, otra llave, copiada a otra planta) | Se muestra `[nota no disponible]` y el registro de la API avisa con el id del cuidado, sin el contenido. Una sola nota mala no tira la lista |
| La API arranca sin `CIFRADO_LLAVE` | Arranca y avisa, pero **se niega a guardar notas** (error 500); nunca las guarda en texto. Registrar cuidados sin notas sigue funcionando |
| `CIFRADO_LLAVE` mal puesta (corta, no base64, igual a otra llave) | La API ni arranca |

**Por qué 344 bytes.** La columna es `varchar(500)` y no se cambió el esquema
(habría que coordinar con Alexa en tres nodos). Un texto de *n* bytes se
vuelve un token de `3 + ceil(4·(n + 28)/3)` caracteres (prefijo `c1.`,
nonce de 12 bytes y etiqueta de 16, en base64). Con 344 bytes el token mide
499; con 345 ya mide 501. La prueba
`test_el_limite_hace_que_el_token_siempre_quepa_en_500` lo comprueba con
letras de 1, 2, 3 y 4 bytes. Se cuentan **bytes** y no caracteres porque la
`ñ` ocupa 2 y un emoji 4.

**Por qué el contexto lleva la planta.** Si alguien con acceso a la base
copia el token de una nota a otra planta, el descifrado falla (el contexto es
distinto) y se muestra `[nota no disponible]`.

**Qué ve cada quien.**

| Quién | Qué ve de una nota |
|---|---|
| La persona dueña de la planta | El texto |
| Alguien con acceso solo a la base o a un respaldo | `c1.Le-c9b…` |
| La cuenta de reportes | Nada (A7 ya le oculta `notas`) |
| La tabla `auditoria` | El token: la API nunca le manda a la base el texto |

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

Corrida real de la verificación, antes y después de cambiar el archivo (la de
Andrea con el respaldo de A17 está en `docs/evidencias/b18_firma_respaldo.txt`):

```
Firma correcta: el archivo no cambió
No se pudo completar: La firma no corresponde al archivo      (código de salida 1)
```

### 2.1 Qué se firma: el respaldo de A17

**Decisión (D-06):** se firma **solo el respaldo cifrado de A17**, el archivo
que se guarda fuera de la base. Sirve para demostrar que el respaldo que se
restaura es el que se hizo y que nadie lo cambió en medio. El informe de B19
no se firma: vive en git y su historial ya dice quién lo cambió y cuándo.

El respaldo (`db/respaldo/respaldo.ps1`, de Alexa) ya viene cifrado
(AES-256-CBC) y sellado con un HMAC, y eso protege que no se lea y que no
cambie. Pero ese HMAC se calcula con `RESPALDO_PASS`, que **comparten** quien
respalda y quien restaura: cualquiera que la tenga podría fabricar un
respaldo válido. La firma agrega lo que falta: **quién** lo hizo, porque solo
quien tiene la llave privada puede firmar y quien verifica no puede
falsificarla. No reemplaza el HMAC, lo complementa.

El script deja `respaldos\respaldo_<nodo>_<fecha>.enc` y su `.hmac`. La firma
se hace sobre el `.enc` y queda en `respaldo_<nodo>_<fecha>.enc.firma`.

Pasos (PowerShell, en la carpeta `api`):

```powershell
# 1. Una sola vez: crear el par de llaves FUERA del repositorio
mkdir C:\llaves
$env:FIRMA_LLAVE_CLAVE = Read-Host "Contraseña de la llave (12 o más caracteres)"
python -m plantas.seguridad.firmas generar-par --privada C:\llaves\firma.pem --publica C:\llaves\firma.pub.pem

# 2. Cada vez que se hace un respaldo: firmarlo
python -m plantas.seguridad.firmas firmar ..\respaldos\respaldo_<nodo>_<fecha>.enc --privada C:\llaves\firma.pem
#    crea respaldo_<nodo>_<fecha>.enc.firma junto al archivo

# 3. Antes de correr respaldo.ps1 -Fase restaurar: verificar (solo necesita la pública)
python -m plantas.seguridad.firmas verificar ..\respaldos\respaldo_<nodo>_<fecha>.enc --publica ..\docs\seguridad\llave-publica-firma.pem
```

- La llave **privada** (`C:\llaves\firma.pem`) y su contraseña no se suben ni
  se pegan en ningún chat. Se respalda en un USB u otro lugar propio.
- La llave **pública** de Andrea ya está en
  `docs/seguridad/llave-publica-firma.pem` y llega por este PR, que revisa Alexa: así quien verifica la obtiene por un
  canal de confianza (`.gitignore` tiene una excepción solo para ese nombre).
- El archivo `.firma` viaja junto al `.enc` y al `.hmac`. El script de A17
  todavía **no** verifica la firma por su cuenta: se verifica a mano antes de
  restaurar (integrarlo al script sería un cambio aparte, con Alexa).
- Si el respaldo cambia un solo byte, `verificar` responde «La firma no
  corresponde al archivo» y termina con código 1.

## 3. Qué se prueba

`api/tests/seguridad/test_cifrado.py` y `test_firmas.py` (61 pruebas),
`api/tests/servicios/test_notas_cifradas.py` (17) y cuatro más en
`api/tests/web/test_api.py` (arranque con y sin `CIFRADO_LLAVE`):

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
| Nota guardada: lo que recibe el repositorio | Un token `c1.…` que no contiene el texto; el cliente recibe el texto |
| Nota de 344 bytes (con `a`, `ñ`, `€`, emoji) / de 345 o más | Se guarda y el token cabe en 500 / se rechaza **sin abrir conexión** |
| Nota anterior al cifrado, nota alterada, copiada a otra planta o con otra llave | Texto tal cual / `[nota no disponible]` y aviso en el registro sin el contenido |
| Sin llave: guardar una nota / leer una nota cifrada / leer una nota vieja | Error de configuración (no se guarda en texto) / error / se lee |
| API con `CIFRADO_LLAVE` corta, no base64, igual a JWT o al HMAC | La API ni arranca; el mensaje no incluye la llave |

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
- **Nombres y apellidos no se cifran.** Cifrarlos obliga a ampliar
  `usuario.nombre` (80) y `apellidos` (120) en los tres nodos, a mover el
  enmascarado de A7 (`left(apellidos, 1) \|\| '***'`) fuera de la base, a perder
  el `ORDER BY apellidos` de la lista de administración y a migrar los 100 000
  usuarios de A13. Se acepta como **riesgo** (ya tienen fragmentación,
  enmascarado, roles, TLS y respaldo cifrado) y queda como mejora futura en el
  análisis de B20.
- **Las notas escritas antes de B18 siguen en texto** hasta que alguien las
  vuelva a guardar; no se hizo script de migración (hoy no hay notas reales).
- **No se puede buscar ni ordenar por nota** en SQL: la base solo ve el
  token. Hoy ninguna consulta lo necesita.
- **Una sola llave para todas las notas.** Quien tenga `CIFRADO_LLAVE` las
  lee todas; no hay una llave por persona.
- **Límite de 344 bytes** en lugar de los 500 caracteres de antes.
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
- **¿Por qué cifraron las notas y no el nombre?** Porque es el único texto
  libre (puede traer cualquier dato) y se puede cifrar sin tocar el esquema.
  Cifrar el nombre rompería el enmascarado de A7, el orden de la lista y las
  columnas, y ya tiene otras capas de protección (sección 4).
- **¿Qué pasa si se pierde `CIFRADO_LLAVE`?** Las notas guardadas se muestran
  como `[nota no disponible]`; no hay forma de recuperarlas. Las nuevas
  necesitan una llave nueva.
- **¿Qué pasa si alguien cambia una nota en la base?** GCM detecta el cambio:
  la nota no se descifra y queda un aviso en el registro.
- **¿Dónde está la llave?** En `.env` (`CIFRADO_LLAVE`) y en un `.pem` fuera
  del repositorio. Nunca en chats, commits ni bitácoras.
