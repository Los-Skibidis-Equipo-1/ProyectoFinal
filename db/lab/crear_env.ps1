# B21 · Crea (o completa) el archivo .env del laboratorio con contraseñas y
# llaves aleatorias, para no inventarlas ni editar a mano.
#
# Uso, desde la raíz del repositorio:
#   powershell -ExecutionPolicy Bypass -File db\lab\crear_env.ps1
#
# Qué hace:
#   - Si NO hay .env: lo crea a partir de .env.example, cambiando cada valor
#     «cambiar_...» por uno aleatorio, y agrega CIFRADO_LLAVE (B18).
#   - Si YA hay .env: NO toca nada de lo que tiene (cambiar una contraseña
#     que ya está en el volumen de una base la deja inservible). Solo agrega
#     las variables que la API en Docker necesita y todavía no están.
#   - -Forzar: reemplaza el .env completo (guarda antes una copia .env.bak).
#
# Nunca muestra los valores generados. Los secretos quedan solo en .env, que
# está en .gitignore. Guarda una copia privada de CIFRADO_LLAVE: si se pierde,
# las notas ya cifradas no se pueden leer.
param([switch]$Forzar)

$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$ejemploRuta = Join-Path $raiz '.env.example'
$envRuta = Join-Path $raiz '.env'
$sinBom = New-Object System.Text.UTF8Encoding($false)

if (-not (Test-Path $ejemploRuta)) { throw "No encuentro $ejemploRuta. Corre el script desde el repositorio." }

$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()

# Texto aleatorio de bytes, en base64 seguro para URL y sin relleno ("=").
function New-Base64Url([int]$bytes) {
    $b = New-Object byte[] $bytes
    $rng.GetBytes($b)
    return ([Convert]::ToBase64String($b)).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

# Clave solo con letras y números (sin símbolos que estorben en .env, URLs o psql).
function New-Clave([int]$largo) {
    $t = ''
    while ($t.Length -lt $largo) { $t += ((New-Base64Url 24) -replace '[^A-Za-z0-9]', '') }
    return $t.Substring(0, $largo)
}

# Las llaves (JWT, HMAC, respaldo) llevan 64 caracteres; las contraseñas, 32.
function New-ValorSecreto([string]$nombre) {
    if ($nombre -match '(SECRET|_KEY|RESPALDO_PASS)$') { return New-Clave 64 }
    return New-Clave 32
}

# Llave de B18: 32 bytes aleatorios en base64url (el formato de generar-llave).
function New-LlaveCifrado { return New-Base64Url 32 }

$ejemplo = Get-Content -Path $ejemploRuta -Encoding UTF8
$valoresEjemplo = @{}
foreach ($l in $ejemplo) {
    if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $valoresEjemplo[$matches[1]] = $matches[2].Trim() }
}

# Lo que docker-compose.yml exige (con :?) más la llave de las notas.
$necesarias = @(
    'JWT_SECRET', 'CORREO_HMAC_KEY', 'PG_PASS_API', 'MONGO_PASS_API',
    'NODO_NORTE_HOST', 'NODO_CENTRO_HOST', 'NODO_SUR_HOST',
    'MONGO_NORTE_HOST', 'MONGO_CENTRO_HOST', 'MONGO_SUR_HOST',
    'CIFRADO_LLAVE'
)

$existe = Test-Path $envRuta
if ($existe -and $Forzar) {
    Copy-Item -Path $envRuta -Destination "$envRuta.bak" -Force
    Write-Host "Copia del .env anterior: $envRuta.bak"
    $existe = $false
}

$agregadas = @()
$avisos = @()

if (-not $existe) {
    # .env nuevo: la plantilla con todos los «cambiar_...» sustituidos.
    $salida = @()
    foreach ($l in $ejemplo) {
        if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*cambiar_\S*\s*$') {
            $salida += ('{0}={1}' -f $matches[1], (New-ValorSecreto $matches[1]))
            $agregadas += $matches[1]
        } else {
            $salida += $l
        }
    }
    $salida += ''
    $salida += '# B18: llave que cifra las notas de los cuidados. Guarda una copia privada.'
    $salida += ('CIFRADO_LLAVE={0}' -f (New-LlaveCifrado))
    $agregadas += 'CIFRADO_LLAVE'
} else {
    # .env existente: se conserva tal cual y solo se agrega lo que falta.
    $salida = @(Get-Content -Path $envRuta -Encoding UTF8)
    $actuales = @{}
    foreach ($l in $salida) {
        if ($l -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') { $actuales[$matches[1]] = $matches[2].Trim() }
    }
    foreach ($n in $necesarias) {
        $v = $actuales[$n]
        if ($actuales.ContainsKey($n) -and $v -and ($v -notmatch '^cambiar_')) { continue }
        if ($actuales.ContainsKey($n)) {
            $avisos += "$n está en tu .env pero vacía o con el valor de ejemplo: cámbiala a mano."
            continue
        }
        if ($n -eq 'CIFRADO_LLAVE') { $nuevo = New-LlaveCifrado }
        elseif ($valoresEjemplo.ContainsKey($n) -and $valoresEjemplo[$n] -notmatch '^cambiar_') { $nuevo = $valoresEjemplo[$n] }
        else { $nuevo = New-ValorSecreto $n }
        if ($agregadas.Count -eq 0) {
            $salida += ''
            $salida += '# B21: agregadas por db\lab\crear_env.ps1'
        }
        $salida += ('{0}={1}' -f $n, $nuevo)
        $agregadas += $n
    }
}

if (-not $existe -or $agregadas.Count -gt 0) {
    [System.IO.File]::WriteAllLines($envRuta, [string[]]$salida, $sinBom)
}

Write-Host ''
if ($agregadas.Count -gt 0) {
    Write-Host "Listo. Variables generadas o agregadas en .env ($($agregadas.Count)):" -ForegroundColor Green
    $agregadas | ForEach-Object { Write-Host "  $_" }
} else {
    Write-Host 'Tu .env ya tenía todo lo necesario. No cambié nada.' -ForegroundColor Green
}
foreach ($a in $avisos) { Write-Host "AVISO: $a" -ForegroundColor Yellow }
Write-Host ''
Write-Host 'No se muestran los valores. Están solo en .env (no se sube a git).'
Write-Host 'Guarda una copia PRIVADA de CIFRADO_LLAVE: si se pierde, las notas cifradas no se recuperan.'
