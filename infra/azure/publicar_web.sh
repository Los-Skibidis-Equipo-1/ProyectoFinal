#!/usr/bin/env bash
# C18 · Publica la web de Flutter en la VM, detrás de Caddy (HTTPS).
#
# Uso (en la VM, desde la raíz del repo), después de subir el zip con scp:
#   sudo bash infra/azure/publicar_web.sh ~/skibidis-plantas-web-v1.0.0.zip
#
# Caddy monta /opt/skibidis-web (solo lectura) y sirve /opt/skibidis-web/actual.
# El cambio de versión es un "mv" de carpeta: nunca se ve una web a medias.
# La versión anterior queda en /opt/skibidis-web/anterior (para regresar:
#   sudo mv /opt/skibidis-web/actual /opt/skibidis-web/fallida && \
#   sudo mv /opt/skibidis-web/anterior /opt/skibidis-web/actual)
set -euo pipefail

zip="${1:-}"
if [[ -z "$zip" || ! -f "$zip" ]]; then
  echo "Uso: sudo bash $0 RUTA/skibidis-plantas-web-vX.Y.Z.zip" >&2
  exit 1
fi
if [[ $EUID -ne 0 ]]; then
  echo "Córrelo con sudo." >&2
  exit 1
fi
command -v unzip >/dev/null || { apt-get update -qq; apt-get install -y -qq unzip; }

base=/opt/skibidis-web
mkdir -p "$base"
nueva="$(mktemp -d "$base/nueva.XXXX")"
# El Compress-Archive de Windows PowerShell 5.1 guarda las rutas con "\".
# unzip las corrige solo, pero avisa y termina con código 1 (aviso). Solo un
# código mayor a 1 es un error de verdad.
set +e
unzip -q "$zip" -d "$nueva"
codigo=$?
set -e
if (( codigo > 1 )); then
  echo "ERROR: unzip falló (código $codigo). No se publicó nada." >&2
  rm -rf "$nueva"
  exit 1
fi

if [[ ! -f "$nueva/index.html" ]]; then
  echo "ERROR: el zip no trae index.html en la raíz. No se publicó nada." >&2
  rm -rf "$nueva"
  exit 1
fi
# Solo lectura para todos; dueño root. Caddy no necesita escribir aquí.
chown -R root:root "$nueva"
find "$nueva" -type d -exec chmod 755 {} +
find "$nueva" -type f -exec chmod 644 {} +

rm -rf "$base/anterior"
[[ -d "$base/actual" ]] && mv "$base/actual" "$base/anterior"
mv "$nueva" "$base/actual"

echo "Publicada: $(basename "$zip") -> $base/actual"
echo "Archivos: $(find "$base/actual" -type f | wc -l)"
