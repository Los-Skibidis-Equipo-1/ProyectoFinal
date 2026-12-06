# C18 · Construye los tres entregables de la app con la API de Azure.
#
# Uso (en PowerShell, desde la raíz del repo):
#   powershell -ExecutionPolicy Bypass -File app\scripts\construir_entregables.ps1 -Version 1.0.0
#
# Deja en dist\v<Version>\ (carpeta ignorada por git):
#   skibidis-plantas-v<Version>.apk              APK de Android (firmado con la llave del equipo)
#   skibidis-plantas-windows-v<Version>.zip      App nativa de Windows (exe + DLL + data)
#   skibidis-plantas-web-v<Version>.zip          Web, para publicar en la VM (publicar_web.sh)
#   SHA256SUMS.txt                               Huella de cada archivo, para verificar la descarga
param(
  [Parameter(Mandatory = $true)][string]$Version
)
$ErrorActionPreference = "Stop"

function Paso($texto) { Write-Host "`n== $texto" -ForegroundColor Cyan }
function Correr {
  # Corre un comando externo y se detiene si falla (PowerShell no lo hace solo).
  & $args[0] $args[1..($args.Length - 1)]
  if ($LASTEXITCODE -ne 0) { throw "Falló: $($args -join ' ')" }
}

$raiz = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$app = Join-Path $raiz "app"
$config = "config/azure.json"
Set-Location $app
if (-not (Test-Path $config)) { throw "Falta app\$config (la dirección de la API de Azure)." }

$salida = Join-Path $raiz "dist\v$Version"
if (Test-Path $salida) { Remove-Item -Recurse -Force $salida }
New-Item -ItemType Directory -Path $salida | Out-Null

Paso "Flutter"
Correr flutter --version
Correr flutter pub get

Paso "Android (APK release)"
Correr flutter build apk --release "--dart-define-from-file=$config"
Copy-Item "build\app\outputs\flutter-apk\app-release.apk" "$salida\skibidis-plantas-v$Version.apk"

Paso "Windows (app nativa)"
Correr flutter build windows --release "--dart-define-from-file=$config"
$win = "build\windows\x64\runner\Release"
# Las DLL de Visual C++ van junto al .exe, para que corra en una compu que no
# tenga instalado el "Visual C++ Redistributable".
foreach ($dll in "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll") {
  Copy-Item "$env:WINDIR\System32\$dll" $win -Force
}
Compress-Archive -Path "$win\*" -DestinationPath "$salida\skibidis-plantas-windows-v$Version.zip"

Paso "Web"
# --no-web-resources-cdn: CanvasKit se sirve desde nuestro servidor y no desde
# un CDN de Google (no depende de un tercero el día de la evaluación).
Correr flutter build web --release --no-web-resources-cdn "--dart-define-from-file=$config"
Compress-Archive -Path "build\web\*" -DestinationPath "$salida\skibidis-plantas-web-v$Version.zip"

Paso "Huellas SHA-256"
Get-ChildItem $salida -File | Where-Object Name -ne "SHA256SUMS.txt" | ForEach-Object {
  "{0}  {1}" -f (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
} | Set-Content -Encoding ascii "$salida\SHA256SUMS.txt"

Get-Content "$salida\SHA256SUMS.txt"
Write-Host "`nListo: $salida" -ForegroundColor Green
