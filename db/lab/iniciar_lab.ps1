# =====================================================================
# Laboratorio local de 3 nodos: levanta los contenedores, instala la base
# en cada uno con su región (A9) y monta la replicación del anillo y de
# las tablas globales (A11), carga el catálogo de especies (A20) y prepara
# el MongoDB de cada región (A15). Al final corre las pruebas y guarda evidencias.
#
# Uso (desde la raíz del repo, en PowerShell, con Docker Desktop abierto):
#   powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1
#   powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1 -Datos
# Con -Datos además genera (si no existen) y carga los 100 000 usuarios
# sintéticos de A13 en PostgreSQL y sus lecturas en MongoDB, toma las
# muestras de monitoreo de antes y después de la carga (A16) y mide las
# consultas frecuentes con esa carga (A18). Unos 5 minutos.
# Necesita Python 3.10 o más nuevo (solo la biblioteca estándar).
#
# Necesita en .env: POSTGRES_PASSWORD, PG_PASS_ADMIN, PG_PASS_API,
# PG_PASS_REPORTES, PG_PASS_REPLICA, MONGO_INITDB_ROOT_USERNAME,
# MONGO_INITDB_ROOT_PASSWORD y MONGO_PASS_API; con -Datos, CORREO_HMAC_KEY.
# Opcional: MONGO_TTL_DIAS (90 por defecto; cuántos días se guardan las lecturas).
# Opcionales: ESCRITOR_GLOBALES (norte por defecto; D-01 §4) y
# NODO_NORTE_HOST / NODO_CENTRO_HOST / NODO_SUR_HOST (en el laboratorio
# son los nombres de los contenedores; en las 3 computadoras serán las
# IP de la VPN).
#
# Evidencias: docs\evidencias\a9_pruebas_<nodo>.txt, a11_pruebas_replicacion.txt,
# a20_catalogo_<nodo>.txt, a15_mongo_<nodo>.txt y, con -Datos, a13_carga_<nodo>.txt,
# a13_conteos.json, a16_antes_a13*, a16_despues_a13* (con el reporte .md),
# a18_explain_<nodo>.txt y a18_mongo_<nodo>.txt
# Responsable: Alexa Yalee Sánchez Tejeda · IA: generado y revisado (Claude)
# =====================================================================
param([switch]$Datos)

$ErrorActionPreference = 'Continue'
# Que la salida de docker/psql (UTF-8) se lea bien en la consola y en las evidencias.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envFile = Join-Path $raiz '.env'

function Fallar($mensaje) {
    Write-Host "ERROR: $mensaje" -ForegroundColor Red
    exit 1
}

# Corre psql dentro de un contenedor; si falla, muestra la salida y se detiene.
function Ejecutar-Psql {
    param([string]$Contenedor, [string]$Descripcion, [string[]]$Parametros)
    $salida = & docker exec -e PGOPTIONS='-c client_min_messages=warning' $Contenedor `
        psql -U postgres -d plantas -q -v ON_ERROR_STOP=1 @Parametros 2>&1
    if ($LASTEXITCODE -ne 0) {
        $salida | ForEach-Object { Write-Host "   $_" }
        Fallar "$Descripcion falló en $Contenedor"
    }
}

# --- 1. Leer .env -----------------------------------------------------
if (-not (Test-Path $envFile)) { Fallar "no existe $envFile (cópialo de .env.example y pon tus contraseñas)" }
Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*([^#=\s]+)\s*=\s*(.*)$') { Set-Item -Path "env:$($matches[1])" -Value $matches[2] }
}
$obligatorias = @('POSTGRES_PASSWORD', 'PG_PASS_ADMIN', 'PG_PASS_API', 'PG_PASS_REPORTES', 'PG_PASS_REPLICA',
                  'MONGO_INITDB_ROOT_USERNAME', 'MONGO_INITDB_ROOT_PASSWORD', 'MONGO_PASS_API')
if ($Datos) { $obligatorias += 'CORREO_HMAC_KEY' }
foreach ($v in $obligatorias) {
    if (-not (Get-Item "env:$v" -ErrorAction SilentlyContinue)) { Fallar "falta $v en .env" }
}
$escritor = if ($env:ESCRITOR_GLOBALES) { $env:ESCRITOR_GLOBALES } else { 'norte' }
if ($escritor -notin 'norte', 'centro', 'sur') { Fallar "ESCRITOR_GLOBALES debe ser norte, centro o sur" }
$hostNorte  = if ($env:NODO_NORTE_HOST)  { $env:NODO_NORTE_HOST }  else { 'pg-norte' }
$hostCentro = if ($env:NODO_CENTRO_HOST) { $env:NODO_CENTRO_HOST } else { 'pg-centro' }
$hostSur    = if ($env:NODO_SUR_HOST)    { $env:NODO_SUR_HOST }    else { 'pg-sur' }
$hosts = @("host_norte=$hostNorte", "host_centro=$hostCentro", "host_sur=$hostSur")

$ttlDias = if ($env:MONGO_TTL_DIAS) { $env:MONGO_TTL_DIAS } else { '90' }
$env:MONGO_TTL_DIAS = $ttlDias

$nodos = @(
    @{ Contenedor = 'pg-norte';  Mongo = 'mongo-norte';  Nombre = 'norte';  Region = 1 },
    @{ Contenedor = 'pg-centro'; Mongo = 'mongo-centro'; Nombre = 'centro'; Region = 2 },
    @{ Contenedor = 'pg-sur';    Mongo = 'mongo-sur';    Nombre = 'sur';    Region = 3 }
)
$pgEscritor = "pg-$escritor"

# Cuenta los OK de una evidencia y se detiene si hay errores o faltan pruebas.
function Revisar-Evidencia([string]$Nombre, [string]$Evidencia, [int]$Esperadas) {
    $ok = (Select-String -Path $Evidencia -Pattern '^OK    |NOTICE:  OK    ').Count
    $fallo = (Select-String -Path $Evidencia -Pattern 'FALLO|ERROR').Count
    if ($fallo -gt 0 -or $ok -ne $Esperadas) { Fallar "$Nombre : $ok de $Esperadas OK y $fallo errores (revisa $Evidencia)" }
    Write-Host "   $Nombre : $ok pruebas OK" -ForegroundColor Green
}

# --- 2. Levantar los 3 nodos y copiarles los scripts ----------------
Write-Host '== Levantando pg-norte, pg-centro, pg-sur y los 3 MongoDB...' -ForegroundColor Cyan
docker compose -f (Join-Path $PSScriptRoot 'docker-compose.yml') --env-file $envFile up -d --wait
if ($LASTEXITCODE -ne 0) { Fallar 'docker compose no pudo levantar los nodos (¿Docker Desktop está abierto?)' }

foreach ($n in $nodos) {
    docker exec $n.Contenedor rm -rf /tmp/db | Out-Null
    docker cp (Join-Path $raiz 'db') "$($n.Contenedor):/tmp/" | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar "no se pudo copiar db\ a $($n.Contenedor)" }
}

# --- 3. Quitar la replicación anterior (dos vueltas; ver 00) --------
Write-Host '== Limpiando replicación anterior...' -ForegroundColor Cyan
foreach ($vuelta in 1, 2) {
    foreach ($n in $nodos) {
        Ejecutar-Psql $n.Contenedor '00_limpiar_replicacion.sql' @('-f', '/tmp/db/00_limpiar_replicacion.sql')
    }
}

# --- 4. Instalar 01 a 08 en cada nodo --------------------------------
foreach ($n in $nodos) {
    $c = $n.Contenedor
    Write-Host "== Instalando en $c (región $($n.Region))" -ForegroundColor Cyan
    foreach ($s in '01_esquema', '02_datos_base', '03_indices', '04_funciones', '05_triggers') {
        Ejecutar-Psql $c "$s.sql" @('-f', "/tmp/db/$s.sql")
    }
    Ejecutar-Psql $c '06_roles.sql' @('-v', "pass_admin=$env:PG_PASS_ADMIN", '-v', "pass_api=$env:PG_PASS_API",
                                      '-v', "pass_reportes=$env:PG_PASS_REPORTES", '-f', '/tmp/db/06_roles.sql')
    Ejecutar-Psql $c '07_fragmentacion.sql' @('-v', "region=$($n.Region)", '-f', '/tmp/db/07_fragmentacion.sql')
    Ejecutar-Psql $c '08_rls_replicacion.sql' @('-v', "escritor=$escritor", '-v', "pass_replica=$env:PG_PASS_REPLICA",
                                                '-f', '/tmp/db/08_rls_replicacion.sql')
}

# --- 5. Publicaciones en los 3 y después suscripciones en los 3 -----
Write-Host "== Replicación: anillo Norte -> Centro -> Sur -> Norte; escritor de las globales: $escritor" -ForegroundColor Cyan
foreach ($n in $nodos) {
    Ejecutar-Psql $n.Contenedor '09_publicaciones.sql' @('-v', "escritor=$escritor", '-f', '/tmp/db/09_publicaciones.sql')
}
foreach ($n in $nodos) {
    $p = @('-v', "escritor=$escritor", '-v', "pass_replica=$env:PG_PASS_REPLICA")
    foreach ($h in $hosts) { $p += @('-v', $h) }
    $p += @('-f', '/tmp/db/10_suscripciones.sql')
    Ejecutar-Psql $n.Contenedor '10_suscripciones.sql' $p
}

# --- 5b. Catálogo de especies (A20): solo en el escritor de las globales;
#         la replicación lo lleva a los otros dos.
Write-Host "== Catálogo de especies (A20) en $pgEscritor" -ForegroundColor Cyan
Ejecutar-Psql $pgEscritor '11_catalogo_especies.sql' @('-f', '/tmp/db/11_catalogo_especies.sql')

# --- 6. Pruebas y evidencias -----------------------------------------
Write-Host '== Pruebas' -ForegroundColor Cyan
foreach ($n in $nodos) {
    $c = $n.Contenedor
    $evidencia = Join-Path $raiz "docs\evidencias\a9_pruebas_$($n.Nombre).txt"
    docker exec $c sh -c "psql -U postgres -d plantas -f /tmp/db/tests/a9_pruebas_fragmentacion.sql > /tmp/a9.txt 2>&1"
    docker cp "${c}:/tmp/a9.txt" $evidencia | Out-Null
    $ok = (Select-String -Path $evidencia -Pattern 'OK    ').Count
    $fallo = (Select-String -Path $evidencia -Pattern 'FALLO|ERROR').Count
    if ($fallo -gt 0 -or $ok -ne 22) { Fallar "A9 en $c : $ok OK y $fallo errores (revisa $evidencia)" }
    Write-Host "   A9  $c : $ok pruebas OK" -ForegroundColor Green
}

# A11 se corre una vez y se conecta a los 3 nodos.
$evidencia = Join-Path $raiz 'docs\evidencias\a11_pruebas_replicacion.txt'
$vars = "-v escritor=$escritor -v host_norte=$hostNorte -v host_centro=$hostCentro -v host_sur=$hostSur"
docker exec -e "PGPASSWORD=$env:POSTGRES_PASSWORD" pg-norte sh -c `
    "psql -U postgres -d plantas $vars -f /tmp/db/tests/a11_pruebas_replicacion.sql > /tmp/a11.txt 2>&1"
docker cp 'pg-norte:/tmp/a11.txt' $evidencia | Out-Null
$esperadas = if ($escritor -eq 'centro') { 27 } else { 28 }
$ok = (Select-String -Path $evidencia -Pattern 'OK    ').Count
$fallo = (Select-String -Path $evidencia -Pattern 'FALLO|ERROR').Count
if ($fallo -gt 0 -or $ok -ne $esperadas) { Fallar "A11: $ok de $esperadas OK y $fallo errores (revisa $evidencia)" }
Write-Host "   A11 entre los 3 nodos: $ok pruebas OK" -ForegroundColor Green

foreach ($n in $nodos) {
    $c = $n.Contenedor
    $evidencia = Join-Path $raiz "docs\evidencias\a20_catalogo_$($n.Nombre).txt"
    docker exec $c sh -c "psql -U postgres -d plantas -f /tmp/db/tests/a20_pruebas_catalogo.sql > /tmp/a20.txt 2>&1"
    docker cp "${c}:/tmp/a20.txt" $evidencia | Out-Null
    Revisar-Evidencia "A20 $c" $evidencia 10
}

# --- 7. MongoDB por región (A15): colección, validador, índices, TTL y
#        la cuenta plantas_api. Ninguna contraseña va en la línea de comandos.
Write-Host "== MongoDB por región (A15); las lecturas se guardan $ttlDias días" -ForegroundColor Cyan
foreach ($n in $nodos) {
    $m = $n.Mongo
    docker exec $m rm -rf /tmp/mongo | Out-Null
    docker cp (Join-Path $raiz 'db\mongo') "${m}:/tmp/" | Out-Null
    docker cp (Join-Path $raiz 'db\tests\a15_pruebas_mongo.js') "${m}:/tmp/mongo/" | Out-Null
    $salida = docker exec -e "REGION=$($n.Region)" -e MONGO_PASS_API -e MONGO_TTL_DIAS $m `
        mongosh --quiet --nodb /tmp/mongo/01_preparar_mongo.js 2>&1
    if ($LASTEXITCODE -ne 0) { $salida | ForEach-Object { Write-Host "   $_" }; Fallar "01_preparar_mongo.js falló en $m" }
    $evidencia = Join-Path $raiz "docs\evidencias\a15_mongo_$($n.Nombre).txt"
    docker exec -e "REGION=$($n.Region)" -e MONGO_PASS_API -e MONGO_TTL_DIAS $m `
        mongosh --quiet --nodb /tmp/mongo/a15_pruebas_mongo.js 2>&1 | Out-File -Encoding utf8 $evidencia
    Revisar-Evidencia "A15 $m" $evidencia 20
}

# --- 8. Datos sintéticos (A13), solo con -Datos -------------------------
if ($Datos) {
    # A16: muestra de monitoreo ANTES de cargar (base recién instalada).
    $monitorear = Join-Path $raiz 'db\monitoreo\monitorear.ps1'
    Write-Host '== Monitoreo (A16): muestra antes de cargar A13' -ForegroundColor Cyan
    & powershell -NoProfile -ExecutionPolicy Bypass -File $monitorear -Etiqueta antes_a13 | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar 'monitorear.ps1 falló en la muestra de antes' }

    $salidaA13 = Join-Path $raiz 'generados\a13'
    if (-not (Test-Path (Join-Path $salidaA13 'conteos.json'))) {
        Write-Host '== Generando los datos de A13 (semilla 2026)...' -ForegroundColor Cyan
        python (Join-Path $raiz 'db\generador\generar.py') --semilla 2026 --salida $salidaA13
        if ($LASTEXITCODE -ne 0) { Fallar 'el generador de A13 falló (¿tienes Python 3.10 o más nuevo?)' }
    } else {
        Write-Host "== Datos de A13 ya generados en $salidaA13 (bórralos para generarlos otra vez)" -ForegroundColor Cyan
    }

    # Cada nodo recibe solo los archivos de su región; el escritor, además, el directorio.
    foreach ($n in $nodos) {
        $c = $n.Contenedor; $r = $n.Region
        docker exec $c sh -c 'rm -rf /tmp/a13 && mkdir /tmp/a13' | Out-Null
        foreach ($t in 'usuario', 'planta', 'sensor', 'cuidado', 'alerta') {
            docker cp (Join-Path $salidaA13 "${t}_r$r.csv") "${c}:/tmp/a13/" | Out-Null
        }
        if ($c -eq $pgEscritor) { docker cp (Join-Path $salidaA13 'directorio_correo.csv') "${c}:/tmp/a13/" | Out-Null }
    }

    Write-Host "== Cargando el directorio en $pgEscritor" -ForegroundColor Cyan
    Ejecutar-Psql $pgEscritor '12_cargar_datos.sql (directorio)' @('-v', 'parte=directorio', '-f', '/tmp/db/12_cargar_datos.sql')
    foreach ($n in $nodos) {
        Write-Host "== Cargando la región $($n.Region) en $($n.Contenedor)" -ForegroundColor Cyan
        $salida = docker exec $n.Contenedor psql -U postgres -d plantas -q -t -v ON_ERROR_STOP=1 `
            -v parte=region -v "region=$($n.Region)" -f /tmp/db/12_cargar_datos.sql 2>&1
        if ($LASTEXITCODE -ne 0) { $salida | ForEach-Object { Write-Host "   $_" }; Fallar "12_cargar_datos.sql falló en $($n.Contenedor)" }
        $salida | Where-Object { $_ -match 'Región' } | ForEach-Object { Write-Host "  $_" }
    }
    foreach ($n in $nodos) {
        $c = $n.Contenedor
        $evidencia = Join-Path $raiz "docs\evidencias\a13_carga_$($n.Nombre).txt"
        docker exec $c sh -c "psql -U postgres -d plantas -f /tmp/db/tests/a13_pruebas_carga.sql > /tmp/a13.txt 2>&1"
        docker cp "${c}:/tmp/a13.txt" $evidencia | Out-Null
        Revisar-Evidencia "A13 $c" $evidencia 14
    }

    Write-Host '== Cargando las lecturas en el MongoDB de cada región (con la cuenta plantas_api)' -ForegroundColor Cyan
    foreach ($n in $nodos) {
        $m = $n.Mongo; $r = $n.Region
        docker exec $m sh -c 'rm -rf /tmp/a13 && mkdir /tmp/a13' | Out-Null
        docker cp (Join-Path $salidaA13 "lecturas_limpias_r$r.jsonl") "${m}:/tmp/a13/" | Out-Null
        $salida = docker exec -e "REGION=$r" -e MONGO_PASS_API -e "ARCHIVO=/tmp/a13/lecturas_limpias_r$r.jsonl" $m `
            mongosh --quiet --nodb /tmp/mongo/02_cargar_lecturas.js 2>&1
        if ($LASTEXITCODE -ne 0) { $salida | ForEach-Object { Write-Host "   $_" }; Fallar "02_cargar_lecturas.js falló en $m" }
        $salida | ForEach-Object { Write-Host "   $_" }
    }
    Copy-Item (Join-Path $salidaA13 'conteos.json') (Join-Path $raiz 'docs\evidencias\a13_conteos.json')
    Write-Host "   El CSV con errores para B8 está en $salidaA13\lecturas_sensores.csv" -ForegroundColor Green

    # A16: muestra DESPUÉS de la carga y reporte de crecimiento.
    Write-Host '== Monitoreo (A16): muestra después de cargar A13 y crecimiento' -ForegroundColor Cyan
    & powershell -NoProfile -ExecutionPolicy Bypass -File $monitorear -Etiqueta despues_a13 -Antes antes_a13 | Out-Null
    if ($LASTEXITCODE -ne 0) { Fallar 'monitorear.ps1 falló en la muestra de después' }
    Write-Host "   Reporte: docs\evidencias\a16_despues_a13.md" -ForegroundColor Green

    # A18: consultas frecuentes con la carga real (PostgreSQL y MongoDB).
    Write-Host '== Consultas con la carga real (A18)' -ForegroundColor Cyan
    foreach ($n in $nodos) {
        $c = $n.Contenedor
        $evidencia = Join-Path $raiz "docs\evidencias\a18_explain_$($n.Nombre).txt"
        docker exec $c sh -c "psql -U postgres -d plantas -v repeticiones=7 -f /tmp/db/tests/a18_explain_carga.sql > /tmp/a18.txt 2>&1"
        docker cp "${c}:/tmp/a18.txt" $evidencia | Out-Null
        if ((Select-String -Path $evidencia -Pattern 'ERROR').Count -gt 0) { Fallar "A18 falló en $c (revisa $evidencia)" }
        Write-Host "   A18 $c -> $evidencia" -ForegroundColor Green

        $m = $n.Mongo
        $evidencia = Join-Path $raiz "docs\evidencias\a18_mongo_$($n.Nombre).txt"
        docker cp (Join-Path $raiz 'db\tests\a18_explain_mongo.js') "${m}:/tmp/mongo/" | Out-Null
        docker exec -e "REGION=$($n.Region)" -e REPETICIONES=7 $m mongosh --quiet --nodb /tmp/mongo/a18_explain_mongo.js 2>&1 |
            Out-File -Encoding utf8 $evidencia
        if ((Select-String -Path $evidencia -Pattern 'ERROR').Count -gt 0) { Fallar "A18 falló en $m (revisa $evidencia)" }
        Write-Host "   A18 $m -> $evidencia" -ForegroundColor Green
    }
}

Write-Host ''
Write-Host 'Listo: 3 nodos instalados, cada uno con su región, la replicación funcionando y los 3 MongoDB preparados.' -ForegroundColor Green
Write-Host 'Conexión desde tu computadora: localhost:5441 (Norte), 5442 (Centro), 5443 (Sur).'
Write-Host 'MongoDB: localhost:27041 (Norte), 27042 (Centro), 27043 (Sur); base plantas, cuenta plantas_api.'
Write-Host 'Para apagar: docker compose -f db\lab\docker-compose.yml --env-file .env down'
