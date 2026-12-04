# =====================================================================
# A16 · Toma una muestra de monitoreo de los nodos y arma el reporte.
#
# Uso (raíz del repo, PowerShell):
#   powershell -ExecutionPolicy Bypass -File db\monitoreo\monitorear.ps1
#   powershell -ExecutionPolicy Bypass -File db\monitoreo\monitorear.ps1 -Etiqueta despues -Antes antes
#
# Detecta solo dónde está:
#   * laboratorio (pg-norte, pg-centro, pg-sur y sus MongoDB) -> los 3 nodos
#   * nodo real de A10 (pg-nodo) -> el nodo de esta computadora (NODO_LOCAL)
#
# Guarda las muestras en docs\evidencias\a16_<etiqueta>_<nodo>.json (y
# a16_<etiqueta>_mongo_<nodo>.json) y el reporte en
# docs\evidencias\a16_<etiqueta>.md. Con -Antes compara con una muestra
# anterior y el reporte incluye el crecimiento del almacenamiento.
# Necesita Python 3.10 o más nuevo (solo biblioteca estándar).
#
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
param(
    [string]$Etiqueta = (Get-Date -Format 'yyyyMMdd_HHmm'),
    [string]$Antes = ''
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$evid = Join-Path $raiz 'docs\evidencias'
function Fallar([string]$m) { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
function Corriendo([string]$c) { (& docker inspect -f '{{.State.Running}}' $c 2>$null) -eq 'true' }
if ($Etiqueta -notmatch '^[\w-]+$') { Fallar 'la etiqueta solo puede tener letras, números, - y _' }

# --- ¿Laboratorio o nodo real? ------------------------------------------
if (Corriendo 'pg-norte') {
    $nodos = @(
        @{ Pg = 'pg-norte';  Mongo = 'mongo-norte';  Nombre = 'norte' },
        @{ Pg = 'pg-centro'; Mongo = 'mongo-centro'; Nombre = 'centro' },
        @{ Pg = 'pg-sur';    Mongo = 'mongo-sur';    Nombre = 'sur' }
    )
    Write-Host '== Laboratorio: 3 nodos' -ForegroundColor Cyan
} elseif (Corriendo 'pg-nodo') {
    $envFile = Join-Path $raiz '.env'
    $nodoLocal = (Get-Content $envFile | Where-Object { $_ -match '^\s*NODO_LOCAL\s*=' } | Select-Object -First 1) -replace '^\s*NODO_LOCAL\s*=\s*', ''
    if ($nodoLocal -notin 'norte', 'centro', 'sur') { Fallar 'falta NODO_LOCAL en .env' }
    $nodos = @(@{ Pg = 'pg-nodo'; Mongo = ''; Nombre = $nodoLocal.Trim() })
    Write-Host "== Nodo real de esta computadora: $nodoLocal" -ForegroundColor Cyan
} else {
    Fallar 'no hay nodos corriendo (ni el laboratorio pg-norte ni el nodo real pg-nodo)'
}

foreach ($n in $nodos) {
    $c = $n.Pg
    if (-not (Corriendo $c)) { Fallar "$c no está corriendo" }
    # Instala (o actualiza) el esquema monitoreo: es idempotente.
    docker cp (Join-Path $raiz 'db\13_monitoreo.sql') "${c}:/tmp/13_monitoreo.sql" | Out-Null
    $s = & docker exec -e PGOPTIONS='-c client_min_messages=warning' $c psql -U postgres -d plantas -q -v ON_ERROR_STOP=1 -f /tmp/13_monitoreo.sql 2>&1
    if ($LASTEXITCODE -ne 0) { $s | ForEach-Object { Write-Host "   $_" }; Fallar "13_monitoreo.sql falló en $c" }

    $json = & docker exec $c psql -U postgres -d plantas -tA -c 'SELECT monitoreo.fn_muestra()' 2>&1
    if ($LASTEXITCODE -ne 0) { Fallar "no se pudo tomar la muestra de $c : $json" }
    $archivo = Join-Path $evid "a16_${Etiqueta}_$($n.Nombre).json"
    [System.IO.File]::WriteAllText($archivo, ($json -join "`n"), (New-Object System.Text.UTF8Encoding $false))
    Write-Host "   $c -> $archivo"

    if ($n.Mongo -and (Corriendo $n.Mongo)) {
        docker cp (Join-Path $PSScriptRoot 'mongo_muestra.js') "$($n.Mongo):/tmp/mongo_muestra.js" | Out-Null
        $mj = & docker exec $n.Mongo mongosh --quiet --nodb /tmp/mongo_muestra.js 2>&1
        if ($LASTEXITCODE -eq 0) {
            $archivo = Join-Path $evid "a16_${Etiqueta}_mongo_$($n.Nombre).json"
            [System.IO.File]::WriteAllText($archivo, ($mj -join "`n"), (New-Object System.Text.UTF8Encoding $false))
            Write-Host "   $($n.Mongo) -> $archivo"
        } else { Write-Host "   Aviso: no se pudo tomar la muestra de $($n.Mongo): $mj" -ForegroundColor Yellow }
    }
}

# --- Reporte --------------------------------------------------------------
$reporte = Join-Path $evid "a16_$Etiqueta.md"
$argumentos = @((Join-Path $PSScriptRoot 'reporte.py'), $evid, $Etiqueta)
if ($Antes) { $argumentos += @('--antes', $Antes) }
$md = & python @argumentos 2>&1
if ($LASTEXITCODE -ne 0) { $md | ForEach-Object { Write-Host "   $_" }; Fallar 'reporte.py falló (¿tienes Python 3.10 o más nuevo?)' }
[System.IO.File]::WriteAllText($reporte, ($md -join "`n") + "`n", (New-Object System.Text.UTF8Encoding $false))
$md | ForEach-Object { Write-Host $_ }
Write-Host ''
Write-Host "Reporte guardado en $reporte" -ForegroundColor Green
