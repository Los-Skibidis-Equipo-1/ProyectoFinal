# =====================================================================
# A10 · Instala la base en el nodo REAL de esta computadora (por la VPN)
#
# Lo corre CADA integrante en su computadora, por fases, en este orden y
# esperando a que los 3 terminen cada fase antes de pasar a la siguiente:
#
#   1. -Fase base       levanta pg-nodo e instala 01 a 08 (esquema, roles,
#                       región de este nodo, RLS y cuenta de replicación)
#   2. -Fase publicar   09: publica la región de este nodo (y las globales
#                       si este nodo es el escritor)
#   3. -Fase suscribir  10: se suscribe a la región del nodo anterior del
#                       anillo y a las globales, por las IP de la VPN.
#                       UNA COMPUTADORA A LA VEZ: norte, centro y sur (si
#                       se corre en paralelo las 3 se esperan en círculo)
#   4. -Fase probar     pruebas de A9 en este nodo, prueba de A10 (los 3
#                       nodos responden por la VPN), estado de la
#                       replicación y latencia a Azure (para D-01 §4)
#
# Uso (raíz del repo, PowerShell, con el contenedor `seguridad` y la VPN arriba):
#   powershell -ExecutionPolicy Bypass -File db\nodo\instalar_nodo.ps1 -Fase base
#
# Necesita en .env (que NO se sube):
#   NODO_LOCAL          norte | centro | sur (el de esta computadora)
#   POSTGRES_PASSWORD   contraseña de postgres de ESTE nodo (puede ser distinta en cada uno)
#   PG_PASS_ADMIN, PG_PASS_API, PG_PASS_REPORTES, PG_PASS_REPLICA
#                       IGUALES en los 3 nodos (la API y las suscripciones
#                       entran a todos). Se comparten entre el equipo en
#                       privado, nunca en el repo ni en un chat con IA.
#   ESCRITOR_GLOBALES   el mismo en los 3 (D-01 §4)
# Opcionales: VPN_NORTE_IP, VPN_CENTRO_IP, VPN_SUR_IP (10.10.0.2/3/4 por omisión, C9)
#
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('base', 'publicar', 'suscribir', 'probar')]
    [string]$Fase
)

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envFile = Join-Path $raiz '.env'
$c = 'pg-nodo'

function Fallar([string]$m) { Write-Host "ERROR: $m" -ForegroundColor Red; exit 1 }
function Paso([string]$m)   { Write-Host "== $m" -ForegroundColor Cyan }
function Bien([string]$m)   { Write-Host "   OK  $m" -ForegroundColor Green }

# Copia la carpeta db\ del repo al contenedor (por si se recreó o cambió algún script).
function Copiar-Db {
    if ((& docker inspect -f '{{.State.Running}}' $c 2>$null) -ne 'true') { Fallar "pg-nodo no está corriendo; corre primero -Fase base" }
    docker exec $c rm -rf /tmp/db | Out-Null
    docker cp (Join-Path $raiz 'db') "${c}:/tmp/" | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo copiar db\ a pg-nodo' }
}

function Ejecutar-Psql([string]$Descripcion, [string[]]$Parametros) {
    $salida = & docker exec -e PGOPTIONS='-c client_min_messages=warning' $c `
        psql -U postgres -d plantas -q -v ON_ERROR_STOP=1 @Parametros 2>&1
    if ($LASTEXITCODE -ne 0) {
        $salida | ForEach-Object { Write-Host "   $_" }
        Fallar "$Descripcion falló"
    }
}

# --- .env ---------------------------------------------------------------
if (-not (Test-Path $envFile)) { Fallar "no existe $envFile" }
Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
}
foreach ($v in 'NODO_LOCAL', 'POSTGRES_PASSWORD', 'PG_PASS_ADMIN', 'PG_PASS_API', 'PG_PASS_REPORTES', 'PG_PASS_REPLICA') {
    if (-not (Get-Item "env:$v" -ErrorAction SilentlyContinue)) { Fallar "falta $v en .env" }
}
$nodo = $env:NODO_LOCAL.ToLower()
if ($nodo -notin 'norte', 'centro', 'sur') { Fallar 'NODO_LOCAL debe ser norte, centro o sur' }
$region = @{ norte = 1; centro = 2; sur = 3 }[$nodo]
$escritor = if ($env:ESCRITOR_GLOBALES) { $env:ESCRITOR_GLOBALES } else { 'norte' }
$ip = @{
    norte  = if ($env:VPN_NORTE_IP)  { $env:VPN_NORTE_IP }  else { '10.10.0.2' }
    centro = if ($env:VPN_CENTRO_IP) { $env:VPN_CENTRO_IP } else { '10.10.0.3' }
    sur    = if ($env:VPN_SUR_IP)    { $env:VPN_SUR_IP }    else { '10.10.0.4' }
}
Write-Host "Nodo de esta computadora: $nodo (región $region, VPN $($ip[$nodo])); escritor de las globales: $escritor" -ForegroundColor Yellow

# --- La VPN debe estar arriba ---------------------------------------------
$estado = (& docker inspect -f '{{.State.Running}}' seguridad 2>$null)
if ($estado -ne 'true') { Fallar "el contenedor 'seguridad' no está corriendo; levántalo con la VPN (infra/wireguard/README.md)" }
& docker exec seguridad ping -c 1 -W 3 10.10.0.1 | Out-Null
if ($LASTEXITCODE -ne 0) { Fallar 'la VPN no llega al centro (10.10.0.1). Revisa la VPN antes de seguir.' }
Bien 'contenedor seguridad arriba y la VPN llega a Azure (10.10.0.1)'

switch ($Fase) {

    'base' {
        Paso 'Levantando pg-nodo (comparte la red del contenedor seguridad)...'
        docker compose -f (Join-Path $PSScriptRoot 'compose.yml') --env-file $envFile up -d --wait
        if ($LASTEXITCODE -ne 0) { Fallar 'no se pudo levantar pg-nodo' }
        Copiar-Db

        Paso 'Instalando 00 a 08...'
        Ejecutar-Psql '00_limpiar_replicacion.sql' @('-f', '/tmp/db/00_limpiar_replicacion.sql')
        foreach ($s in '01_esquema', '02_datos_base', '03_indices', '04_funciones', '05_triggers') {
            Ejecutar-Psql "$s.sql" @('-f', "/tmp/db/$s.sql")
        }
        Ejecutar-Psql '06_roles.sql' @('-v', "pass_admin=$env:PG_PASS_ADMIN", '-v', "pass_api=$env:PG_PASS_API",
                                       '-v', "pass_reportes=$env:PG_PASS_REPORTES", '-f', '/tmp/db/06_roles.sql')
        Ejecutar-Psql '07_fragmentacion.sql' @('-v', "region=$region", '-f', '/tmp/db/07_fragmentacion.sql')
        Ejecutar-Psql '08_rls_replicacion.sql' @('-v', "escritor=$escritor", '-v', "pass_replica=$env:PG_PASS_REPLICA",
                                                 '-f', '/tmp/db/08_rls_replicacion.sql')
        $r = (& docker exec $c psql -U postgres -d plantas -tA -c "SHOW app.region_local").Trim()
        Bien "base instalada; este nodo atiende la región $r"
        Write-Host 'Siguiente: cuando los 3 terminen esta fase, corre -Fase publicar' -ForegroundColor Yellow
    }

    'publicar' {
        Copiar-Db
        Paso 'Publicando (09)...'
        Ejecutar-Psql '09_publicaciones.sql' @('-v', "escritor=$escritor", '-f', '/tmp/db/09_publicaciones.sql')
        & docker exec $c psql -U postgres -d plantas -c "SELECT pubname AS publicacion FROM pg_publication ORDER BY 1"
        Write-Host 'Siguiente: cuando los 3 publiquen, corran -Fase suscribir UNO POR UNO (norte, centro, sur)' -ForegroundColor Yellow
    }

    'suscribir' {
        Copiar-Db
        Paso 'Suscribiendo por la VPN (10)...'
        # A14: si este nodo ya tiene la CA del equipo, las suscripciones nuevas
        # verifican el certificado del otro nodo (verify-full); si no, prefer.
        & docker exec $c test -f /var/lib/postgresql/data/tls/ca.crt
        $ssl = if ($LASTEXITCODE -eq 0) { 'verify-full sslrootcert=/var/lib/postgresql/data/tls/ca.crt' } else { 'prefer' }
        Ejecutar-Psql '10_suscripciones.sql' @('-v', "escritor=$escritor", '-v', "pass_replica=$env:PG_PASS_REPLICA",
            '-v', "host_norte=$($ip['norte'])", '-v', "host_centro=$($ip['centro'])", '-v', "host_sur=$($ip['sur'])",
            '-v', "sslmode=$ssl", '-f', '/tmp/db/10_suscripciones.sql')
        Bien 'suscripciones creadas'
        Write-Host 'Siguiente: espera unos segundos y corre -Fase probar' -ForegroundColor Yellow
    }

    'probar' {
        Copiar-Db
        $ev = Join-Path $raiz "docs\evidencias\a10_nodo_$nodo.txt"
        $lineas = @("A10 · Nodo $nodo (región $region, VPN $($ip[$nodo])) · $(Get-Date -Format 'yyyy-MM-dd HH:mm')", '')

        Paso 'Los 3 nodos responden por la VPN (como plantas_replica, con contraseña)'
        $ok = 0
        foreach ($n in 'norte', 'centro', 'sur') {
            $r = & docker exec -e "PGPASSWORD=$env:PG_PASS_REPLICA" $c psql -X -tA `
                "host=$($ip[$n]) port=5432 dbname=plantas user=plantas_replica connect_timeout=5" `
                -c "SELECT inet_server_addr() || ' región ' || current_setting('app.region_local', true) || ' · ' || (SELECT count(*) FROM app.estado) || ' estados'" 2>&1
            if ($LASTEXITCODE -eq 0) { $ok++; Bien "$n ($($ip[$n])): $r"; $lineas += "OK    $n responde por la VPN: $r" }
            else { Write-Host "   NO  $n ($($ip[$n])): $r" -ForegroundColor Red; $lineas += "FALLO $n no responde: $r" }
        }

        Paso 'Estado de la replicación en este nodo'
        $subs = & docker exec $c psql -U postgres -d plantas -X -tA -F ' | ' -c `
            "SELECT s.subname, CASE WHEN st.pid IS NULL THEN 'sin proceso' ELSE 'recibiendo' END,
                    coalesce(to_char(st.last_msg_receipt_time, 'HH24:MI:SS'), '-')
             FROM pg_subscription s LEFT JOIN pg_stat_subscription st ON st.subid = s.oid AND st.relid IS NULL
             ORDER BY 1"
        $subs | ForEach-Object { Write-Host "   $_" }
        $lineas += '', 'Suscripciones (nombre | estado | último mensaje):'; $lineas += $subs

        Paso 'Pruebas de A9 en este nodo'
        docker exec $c sh -c "psql -U postgres -d plantas -f /tmp/db/tests/a9_pruebas_fragmentacion.sql > /tmp/a9.txt 2>&1"
        $a9 = & docker exec $c cat /tmp/a9.txt
        $a9ok = ($a9 | Select-String 'OK    ').Count
        Write-Host "   A9: $a9ok de 22 OK"
        $lineas += '', "Pruebas de A9 en este nodo: $a9ok de 22 OK"

        Paso 'Latencia a Azure por la VPN (para la tabla de D-01 §4)'
        $ping = & docker exec seguridad ping -c 20 -i 0.5 10.10.0.1 2>&1
        $resumen = $ping | Select-String 'packet loss|rtt|round-trip'
        $resumen | ForEach-Object { Write-Host "   $_" }
        $lineas += '', 'Latencia a Azure (10.10.0.1), 20 pings:'; $lineas += ($resumen | ForEach-Object { "$_" })

        Set-Content -Path $ev -Value $lineas -Encoding UTF8
        if ($ok -eq 3 -and $a9ok -eq 22) {
            Write-Host "Listo: los 3 nodos responden por la VPN. Evidencia en $ev" -ForegroundColor Green
        } else {
            Fallar "algo no pasó ($ok de 3 nodos responden; A9 $a9ok de 22). Revisa $ev"
        }
    }
}
