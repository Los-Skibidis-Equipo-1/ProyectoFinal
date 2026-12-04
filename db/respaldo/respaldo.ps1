# =====================================================================
# A17 · Respaldo cifrado de un nodo y recuperación en OTRA computadora.
#
#   powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase respaldar
#   powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase restaurar -Archivo respaldos\respaldo_norte_<fecha>.enc
#   powershell -ExecutionPolicy Bypass -File db\respaldo\respaldo.ps1 -Fase limpiar
#
# respaldar  Respalda un nodo: pg-norte del laboratorio si está prendido; si
#            no, el nodo real pg-nodo (A10). Otro: -Contenedor pg-sur.
#            Deja respaldos\respaldo_<nodo>_<fecha>.enc y su .hmac (no se
#            suben a git) y la evidencia docs\evidencias\a17_respaldo_<nodo>.txt.
# restaurar  En la OTRA computadora: crea un contenedor vacío pg-restaurado
#            (no toca pg-nodo ni el laboratorio), comprueba el sello, descifra,
#            restaura, compara las filas contra el manifiesto y corre las
#            pruebas SQL. Evidencia: docs\evidencias\a17_restauracion.txt
# limpiar    Borra el contenedor pg-restaurado.
#
# Necesita en .env: RESPALDO_PASS (64 caracteres, la MISMA en quien respalda y
# quien restaura; se pasa en privado, nunca junto con el archivo).
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('respaldar', 'restaurar', 'limpiar')]
    [string]$Fase,
    [string]$Contenedor = '',
    [string]$Archivo = ''
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envFile = Join-Path $raiz '.env'
$dirRespaldos = Join-Path $raiz 'respaldos'
$evid = Join-Path $raiz 'docs\evidencias'
$destino = 'pg-restaurado'

function Fallar([string]$m) { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
function Paso([string]$m)   { Write-Host "== $m" -ForegroundColor Cyan }
function Corriendo([string]$c) { (& docker inspect -f '{{.State.Running}}' $c 2>$null) -eq 'true' }
function Guardar([string]$ruta, [string[]]$lineas) {
    [System.IO.File]::WriteAllText($ruta, ($lineas -join "`r`n") + "`r`n", (New-Object System.Text.UTF8Encoding $false))
}

if ($Fase -ne 'limpiar') {
    if (-not (Test-Path $envFile)) { Fallar "no existe $envFile" }
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
    }
    if (-not $env:RESPALDO_PASS -or $env:RESPALDO_PASS.Length -lt 32 -or $env:RESPALDO_PASS -match 'cambiar') { Fallar 'falta RESPALDO_PASS en .env (32 caracteres o más, no el valor de ejemplo)' }
}

switch ($Fase) {

    'respaldar' {
        if (-not $Contenedor) {
            if (Corriendo 'pg-norte') { $Contenedor = 'pg-norte' }
            elseif (Corriendo 'pg-nodo') { $Contenedor = 'pg-nodo' }
            else { Fallar 'no hay ningún nodo corriendo (laboratorio pg-norte o nodo real pg-nodo)' }
        }
        if (-not (Corriendo $Contenedor)) { Fallar "$Contenedor no está corriendo" }
        $nodo = if ($Contenedor -eq 'pg-nodo') { ($env:NODO_LOCAL).ToLower() } else { $Contenedor -replace '^pg-', '' }
        Paso "Respaldando $Contenedor (nodo $nodo)"

        docker cp (Join-Path $PSScriptRoot 'respaldo.sh') "${Contenedor}:/tmp/respaldo.sh" | Out-Null
        $s = & docker exec -u postgres -e RESPALDO_PASS $Contenedor sh /tmp/respaldo.sh respaldar $nodo /tmp/respaldos 2>&1
        $codigo = $LASTEXITCODE
        $s | ForEach-Object { Write-Host "   $_" }
        if ($codigo -ne 0) { Fallar 'el respaldo falló' }

        New-Item -ItemType Directory -Force -Path $dirRespaldos | Out-Null
        docker cp "${Contenedor}:/tmp/respaldos/." $dirRespaldos | Out-Null
        if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo sacar el respaldo del contenedor' }
        docker exec -u postgres $Contenedor rm -rf /tmp/respaldos | Out-Null
        $enc = Get-ChildItem $dirRespaldos -Filter "respaldo_${nodo}_*.enc" | Sort-Object LastWriteTime | Select-Object -Last 1

        Guardar (Join-Path $evid "a17_respaldo_$nodo.txt") (@(
            "A17 · Respaldo del nodo $nodo ($Contenedor) en $env:COMPUTERNAME · $(Get-Date -Format 'yyyy-MM-dd HH:mm')", '') +
            ($s | ForEach-Object { "$_" }) + @('', "Archivo: respaldos\$($enc.Name) ($([math]::Round($enc.Length / 1MB, 1)) MB, cifrado con AES-256 + sello HMAC-SHA256)"))
        Write-Host ''
        Write-Host "Listo: respaldos\$($enc.Name) y respaldos\$($enc.Name).hmac" -ForegroundColor Green
        Write-Host 'Pásale los DOS archivos a quien va a restaurar (Drive, OneDrive o USB: van cifrados).' -ForegroundColor Yellow
        Write-Host 'RESPALDO_PASS va por OTRO medio privado, nunca junto con los archivos.' -ForegroundColor Yellow
    }

    'restaurar' {
        if (-not $Archivo) { Fallar 'falta -Archivo (la ruta del .enc)' }
        $Archivo = (Resolve-Path $Archivo -ErrorAction SilentlyContinue).Path
        if (-not $Archivo -or -not (Test-Path "$Archivo.hmac")) { Fallar 'no encuentro el .enc o su .hmac (deben estar juntos, con el mismo nombre)' }
        if (& docker ps -a --format '{{.Names}}' | Where-Object { $_ -eq $destino }) {
            Fallar "ya existe el contenedor $destino; bórralo con -Fase limpiar y vuelve a intentar"
        }
        $nombre = Split-Path $Archivo -Leaf
        $lineas = @("A17 · Restauración de $nombre en $env:COMPUTERNAME · $(Get-Date -Format 'yyyy-MM-dd HH:mm')", '')

        Paso "Creando ${destino}: un PostgreSQL 16 vacío y aparte (no toca pg-nodo ni el laboratorio)"
        # Contraseña desechable: el contenedor no publica puertos y se borra al terminar.
        $b = New-Object byte[] 24; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
        $env:PG_RESTAURADO_PASS = [Convert]::ToBase64String($b)
        docker run -d --name $destino -e POSTGRES_PASSWORD=$env:PG_RESTAURADO_PASS postgres:16 | Out-Null
        if ($LASTEXITCODE -ne 0) { Fallar "no se pudo crear $destino" }
        # La imagen enciende PostgreSQL dos veces la primera vez (una temporal para
        # crearlo y la definitiva): se espera el aviso de que terminó y luego a
        # que acepte conexiones.
        $listo = $false
        foreach ($i in 1..90) {
            if (& docker logs $destino 2>&1 | Select-String 'init process complete') {
                & docker exec $destino pg_isready -U postgres -q 2>$null
                if ($LASTEXITCODE -eq 0) { $listo = $true; break }
            }
            Start-Sleep -Seconds 1
        }
        if (-not $listo) { Fallar "$destino no arrancó (revisa: docker logs $destino)" }

        Paso 'Copiando el respaldo, el script y las pruebas'
        docker cp $Archivo "${destino}:/tmp/$nombre" | Out-Null
        docker cp "$Archivo.hmac" "${destino}:/tmp/$nombre.hmac" | Out-Null
        docker cp (Join-Path $PSScriptRoot 'respaldo.sh') "${destino}:/tmp/respaldo.sh" | Out-Null
        docker cp (Join-Path $raiz 'db') "${destino}:/tmp/" | Out-Null
        docker exec -u root $destino chown -R postgres /tmp | Out-Null

        Paso 'Comprobando el sello, descifrando y restaurando'
        $s = & docker exec -u postgres -e RESPALDO_PASS $destino sh /tmp/respaldo.sh restaurar "/tmp/$nombre" 2>&1
        $codigo = $LASTEXITCODE
        $s | ForEach-Object { Write-Host "   $_" }
        $lineas += '--- Restauración ---'; $lineas += ($s | ForEach-Object { "$_" })
        if ($codigo -ne 0) { Guardar (Join-Path $evid 'a17_restauracion.txt') $lineas; Fallar 'la restauración falló' }

        Paso 'Comparando las filas contra el manifiesto del respaldo'
        $s = & docker exec -u postgres -e RESPALDO_PASS $destino sh /tmp/respaldo.sh comparar 2>&1
        $compararOk = ($LASTEXITCODE -eq 0)
        $s | ForEach-Object { $col = if ("$_" -match '^FALLO') { 'Red' } elseif ("$_" -match '^OK') { 'Green' } else { 'Gray' }; Write-Host "   $_" -ForegroundColor $col }
        $lineas += '', '--- Filas: respaldo contra restauración ---'; $lineas += ($s | ForEach-Object { "$_" })

        $rep = (& docker exec $destino psql -U postgres -d plantas -tA -c "SELECT (SELECT count(*) FROM pg_subscription) || ' suscripciones, ' || (SELECT count(*) FROM pg_publication) || ' publicaciones'").Trim()
        $lineas += "Replicación en la copia: $rep (debe ser 0 y 0: la copia no se conecta a los nodos)"
        Write-Host "   Replicación en la copia: $rep" -ForegroundColor Gray

        Paso 'Pruebas SQL sobre la copia restaurada'
        $lineas += '', '--- Pruebas SQL ---'
        $total = 0; $fallas = 0
        $pruebas = [ordered]@{ a5_pruebas_funciones = 17; a6_pruebas_triggers = 17; a7_pruebas_roles = 24; a9_pruebas_fragmentacion = 22; a13_pruebas_carga = 14; a20_pruebas_catalogo = 10 }
        foreach ($p in $pruebas.Keys) {
            $out = & docker exec -u postgres $destino sh -c "cd /tmp/db/tests && psql -X -U postgres -d plantas -f $p.sql 2>&1"
            $ok = ($out | Select-String 'OK    ').Count
            $mal = ($out | Select-String 'FALLO|ERROR').Count
            $total += $ok
            $estado = if ($mal -eq 0 -and $ok -eq $pruebas[$p]) { 'OK   ' } else { $fallas++; 'FALLO' }
            $texto = "$estado $p : $ok de $($pruebas[$p]) OK, $mal errores"
            Write-Host "   $texto" -ForegroundColor $(if ($estado -eq 'OK   ') { 'Green' } else { 'Red' })
            $lineas += $texto
        }
        $lineas += '', "Total: $total pruebas SQL OK sobre la copia restaurada"
        Guardar (Join-Path $evid 'a17_restauracion.txt') $lineas
        if ($compararOk -and $fallas -eq 0 -and $rep -eq '0 suscripciones, 0 publicaciones') {
            Write-Host "Listo: restaurado en $env:COMPUTERNAME, mismas filas que el respaldo y $total pruebas SQL OK." -ForegroundColor Green
            Write-Host 'Evidencia: docs\evidencias\a17_restauracion.txt. Cuando termines: -Fase limpiar' -ForegroundColor Green
        } else {
            Fallar 'algo no coincidió; revisa docs\evidencias\a17_restauracion.txt'
        }
    }

    'limpiar' {
        docker rm -f $destino 2>$null | Out-Null
        Write-Host "Contenedor $destino borrado (el archivo .enc se queda en respaldos\)." -ForegroundColor Green
    }
}
