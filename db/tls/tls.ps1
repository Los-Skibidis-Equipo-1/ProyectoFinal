# =====================================================================
# A14 · TLS entre los nodos de PostgreSQL (por la VPN) y revisión del
# cifrado en reposo. Se corre por fases desde la raíz del repo:
#
#   powershell -ExecutionPolicy Bypass -File db\tls\tls.ps1 -Fase <fase>
#
#   Fase        Quién            Qué hace
#   ca          solo Alexa       crea la CA del equipo (volumen Docker plantas-ca)
#                                y deja su certificado público en db\tls\ca.crt
#   solicitud   los 3            crea la llave privada DENTRO de pg-nodo y deja la
#                                solicitud pública en db\tls\nodos\<nodo>.csr
#   firmar      solo Alexa       firma las 3 solicitudes: db\tls\nodos\<nodo>.crt
#   activar     los 3            enciende TLS 1.3, pasa las suscripciones a
#                                verify-full y reinicia pg-nodo con el pg_hba
#                                que solo acepta TLS
#   probar      los 3            una conexión sin TLS es rechazada en los 3 nodos,
#                                con TLS verificado entra, la replicación va
#                                cifrada y se revisa el cifrado del disco.
#                                Evidencia: docs\evidencias\a14_tls_<nodo>.txt
#
# Entre fases el intercambio es por git (solo archivos públicos: .csr y .crt).
# Ninguna llave privada sale de su contenedor o de su volumen.
#
# Necesita en .env: NODO_LOCAL y PG_PASS_REPLICA (probar).
# Opcionales: VPN_NORTE_IP, VPN_CENTRO_IP, VPN_SUR_IP (10.10.0.2/3/4).
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('ca', 'solicitud', 'firmar', 'activar', 'probar')]
    [string]$Fase
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envFile = Join-Path $raiz '.env'
$dirTls = Join-Path $raiz 'db\tls'
$dirNodos = Join-Path $dirTls 'nodos'
$c = 'pg-nodo'
$tlsEnContenedor = '/var/lib/postgresql/data/tls'

function Fallar([string]$m) { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
function Paso([string]$m)   { Write-Host "== $m" -ForegroundColor Cyan }
function Bien([string]$m)   { Write-Host "   OK  $m" -ForegroundColor Green }
function Siguiente([string]$m) { Write-Host "Siguiente: $m" -ForegroundColor Yellow }

# --- .env ---------------------------------------------------------------
if (-not (Test-Path $envFile)) { Fallar "no existe $envFile" }
Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
}
if (-not $env:NODO_LOCAL) { Fallar 'falta NODO_LOCAL en .env' }
$nodo = $env:NODO_LOCAL.ToLower()
if ($nodo -notin 'norte', 'centro', 'sur') { Fallar 'NODO_LOCAL debe ser norte, centro o sur' }
$ip = @{
    norte  = if ($env:VPN_NORTE_IP)  { $env:VPN_NORTE_IP }  else { '10.10.0.2' }
    centro = if ($env:VPN_CENTRO_IP) { $env:VPN_CENTRO_IP } else { '10.10.0.3' }
    sur    = if ($env:VPN_SUR_IP)    { $env:VPN_SUR_IP }    else { '10.10.0.4' }
}
New-Item -ItemType Directory -Force -Path $dirNodos | Out-Null
Write-Host "Nodo de esta computadora: $nodo ($($ip[$nodo]))" -ForegroundColor Yellow

# Corre tls.sh en un contenedor desechable con el volumen de la CA y la
# carpeta db\tls montados (solo para las fases de Alexa: ca y firmar).
function En-Ca([string[]]$Argumentos) {
    $salida = & docker run --rm -v plantas-ca:/ca -v "${dirTls}:/tls" --entrypoint sh postgres:16 /tls/tls.sh @Argumentos 2>&1
    $codigo = $LASTEXITCODE
    $salida | ForEach-Object { Write-Host "   $_" }
    if ($codigo -ne 0) { Fallar "tls.sh $($Argumentos[0]) falló" }
}

# Copia tls.sh a pg-nodo (se pierde cada vez que el contenedor se recrea).
function Copiar-Tls {
    if ((& docker inspect -f '{{.State.Running}}' $c 2>$null) -ne 'true') { Fallar 'pg-nodo no está corriendo (A10: docker start pg-nodo)' }
    docker cp (Join-Path $dirTls 'tls.sh') "${c}:/tmp/tls.sh" | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo copiar tls.sh a pg-nodo' }
}

function En-Nodo([string[]]$Argumentos, [string[]]$Entorno = @()) {
    $e = @(); foreach ($x in $Entorno) { $e += @('-e', $x) }
    $salida = & docker exec -u postgres @e $c sh /tmp/tls.sh @Argumentos 2>&1
    $script:codigoNodo = $LASTEXITCODE
    return $salida
}

switch ($Fase) {

    'ca' {
        Paso 'Creando la CA del equipo (la llave queda solo en el volumen Docker plantas-ca de esta computadora)'
        docker volume create plantas-ca | Out-Null
        En-Ca @('ca', '/ca')
        & docker run --rm -v plantas-ca:/ca -v "${dirTls}:/tls" --entrypoint cp postgres:16 /ca/ca.crt /tls/ca.crt
        if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo copiar ca.crt al repo' }
        Bien "certificado público de la CA en db\tls\ca.crt"
        Siguiente 'sube db\tls\ca.crt (git add db/tls/ca.crt) y avisa a los demás que corran -Fase solicitud'
    }

    'solicitud' {
        Copiar-Tls
        Paso "Creando la llave privada y la solicitud de pg-$nodo"
        $s = En-Nodo @('solicitud', $nodo)
        $s | ForEach-Object { Write-Host "   $_" }
        if ($codigoNodo -ne 0) { Fallar 'no se pudo crear la solicitud' }
        $destino = Join-Path $dirNodos "$nodo.csr"
        docker cp "${c}:$tlsEnContenedor/server.csr" $destino | Out-Null
        if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo sacar la solicitud del contenedor' }
        Bien "solicitud pública en db\tls\nodos\$nodo.csr (la llave privada se quedó en pg-nodo)"
        Siguiente "súbela: git add db/tls/nodos/$nodo.csr ; git commit ; git push. Alexa la firma con -Fase firmar"
    }

    'firmar' {
        if (-not (Test-Path (Join-Path $dirTls 'ca.crt'))) { Fallar 'no hay db\tls\ca.crt: corre primero -Fase ca' }
        $faltan = @()
        foreach ($n in 'norte', 'centro', 'sur') {
            if (-not (Test-Path (Join-Path $dirNodos "$n.csr"))) { $faltan += $n; continue }
            Paso "Firmando pg-$n para $($ip[$n])"
            En-Ca @('firmar', '/ca', "/tls/nodos/$n.csr", $n, $ip[$n], "/tls/nodos/$n.crt")
        }
        if ($faltan.Count) { Write-Host "   Faltan las solicitudes de: $($faltan -join ', ') (haz git pull cuando las suban y vuelve a correr esta fase)" -ForegroundColor Yellow }
        else { Bien 'los 3 certificados están en db\tls\nodos\' }
        Siguiente 'sube los .crt (git add db/tls/nodos/*.crt ; git commit ; git push) y que los 3 corran -Fase activar'
    }

    'activar' {
        $crt = Join-Path $dirNodos "$nodo.crt"
        foreach ($f in (Join-Path $dirTls 'ca.crt'), $crt) {
            if (-not (Test-Path $f)) { Fallar "falta $f (haz git pull; Alexa debe haber corrido -Fase firmar)" }
        }
        Copiar-Tls
        Paso 'Copiando el certificado de este nodo y el de la CA a pg-nodo'
        docker cp $crt "${c}:$tlsEnContenedor/server.crt" | Out-Null
        docker cp (Join-Path $dirTls 'ca.crt') "${c}:$tlsEnContenedor/ca.crt" | Out-Null
        docker exec -u root $c chown postgres:postgres "$tlsEnContenedor/server.crt" "$tlsEnContenedor/ca.crt" | Out-Null

        Paso 'Encendiendo TLS y pasando las suscripciones a verify-full'
        $s = En-Nodo @('activar')
        $s | ForEach-Object { Write-Host "   $_" }
        if ($codigoNodo -ne 0) { Fallar 'no se pudo activar TLS' }

        Paso 'Reiniciando pg-nodo con el pg_hba.conf que solo acepta TLS (los datos se conservan)'
        docker compose -f (Join-Path $raiz 'db\nodo\compose.yml') --env-file $envFile up -d --force-recreate --wait
        if ($LASTEXITCODE -ne 0) { Fallar 'pg-nodo no volvió a levantar (revisa: docker logs pg-nodo)' }
        $ssl = (& docker exec $c psql -U postgres -d plantas -tA -c 'SHOW ssl').Trim()
        $hba = (& docker exec $c psql -U postgres -d plantas -tA -c "SELECT count(*) FROM pg_hba_file_rules WHERE type = 'hostnossl' AND 'reject' = auth_method").Trim()
        if ($ssl -ne 'on' -or $hba -eq '0') { Fallar "después del reinicio: ssl=$ssl y reglas hostnossl reject=$hba (¿estás en la rama de A14?)" }
        Bien 'TLS encendido y pg_hba rechaza las conexiones sin TLS'
        Write-Host '   Las suscripciones hacia un nodo que todavía no activa marcan error hasta que lo haga: es normal.' -ForegroundColor Yellow
        Siguiente 'cuando los 3 activen, esperen 30 segundos y corran -Fase probar'
    }

    'probar' {
        if (-not $env:PG_PASS_REPLICA) { Fallar 'falta PG_PASS_REPLICA en .env' }
        Copiar-Tls
        $ev = Join-Path $raiz "docs\evidencias\a14_tls_$nodo.txt"
        $lineas = @("A14 · Nodo $nodo ($($ip[$nodo])) · $(Get-Date -Format 'yyyy-MM-dd HH:mm')", '', '--- TLS (desde este nodo hacia los 3, por la VPN) ---')

        Paso 'TLS: sin TLS se rechaza, con TLS verificado entra, la replicación va cifrada'
        $s = En-Nodo @('probar', $ip['norte'], $ip['centro'], $ip['sur']) @('PG_PASS_REPLICA')
        $tlsOk = ($codigoNodo -eq 0)
        $s | ForEach-Object { $col = if ("$_" -match '^FALLO') { 'Red' } elseif ("$_" -match '^OK') { 'Green' } else { 'Gray' }; Write-Host "   $_" -ForegroundColor $col }
        $lineas += ($s | ForEach-Object { "$_" })

        Paso 'Cifrado en reposo: ¿el disco donde Docker guarda los datos está cifrado?'
        $carpetaDocker = Join-Path $env:LOCALAPPDATA 'Docker'
        $unidad = (Split-Path -Qualifier $carpetaDocker)
        $estado = $null
        try { $estado = (New-Object -ComObject Shell.Application).NameSpace("$unidad\").Self.ExtendedProperty('System.Volume.BitLockerProtection') } catch { }
        $texto = switch ($estado) {
            1 { 'cifrado (BitLocker o cifrado de dispositivo activo)' }
            3 { 'cifrándose en este momento' }
            5 { 'BitLocker SUSPENDIDO (los datos no están protegidos mientras siga así)' }
            6 { 'cifrado (bloqueado)' }
            2 { 'SIN cifrar' }
            4 { 'descifrándose' }
            default { 'no se pudo saber (Windows no lo reporta en esta edición)' }
        }
        $col = if ($estado -in 1, 3, 6) { 'Green' } else { 'Yellow' }
        Write-Host "   Unidad $unidad (datos de Docker Desktop): $texto" -ForegroundColor $col
        $lineas += '', '--- Cifrado en reposo ---', "Unidad $unidad, donde Docker Desktop guarda el volumen de pg-nodo: $texto"

        Set-Content -Path $ev -Value $lineas -Encoding UTF8
        if ($tlsOk) { Write-Host "Listo: TLS comprobado en este nodo. Evidencia en $ev" -ForegroundColor Green }
        else { Fallar "alguna prueba de TLS falló. Revisa $ev" }
        if ($estado -notin 1, 3, 6) {
            Write-Host 'Aviso: el disco no aparece cifrado. Eso no detiene A14, pero anótalo: ver db\tls\README.md (cifrado en reposo).' -ForegroundColor Yellow
        }
    }
}
