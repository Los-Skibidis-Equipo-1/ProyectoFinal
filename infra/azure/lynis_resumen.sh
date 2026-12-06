#!/usr/bin/env bash
# C17 · Corre Lynis en la VM y guarda un resumen (sin IP públicas).
#
# Uso (en la VM, desde la raíz del repo):
#   sudo bash infra/azure/lynis_resumen.sh antes     # ANTES del hardening
#   sudo bash infra/azure/lynis_resumen.sh despues   # DESPUÉS del hardening
#
# Deja ~/c17_lynis_<etapa>.txt con el índice de hardening, las advertencias y
# las sugerencias. El reporte completo de Lynis (/var/log/lynis-report-*.dat)
# NO se sube al repo: trae datos de la máquina (IP, usuarios, paquetes).
set -euo pipefail

etapa="${1:-}"
if [[ "$etapa" != "antes" && "$etapa" != "despues" ]]; then
  echo "Uso: sudo bash $0 antes|despues" >&2
  exit 1
fi
if [[ $EUID -ne 0 ]]; then
  echo "Córrelo con sudo." >&2
  exit 1
fi

command -v lynis >/dev/null || { apt-get update -qq; apt-get install -y -qq lynis; }

usuario="${SUDO_USER:-root}"
destino="$(getent passwd "$usuario" | cut -d: -f6)/c17_lynis_${etapa}.txt"
reporte="/var/log/lynis-report-${etapa}.dat"
bitacora="/var/log/lynis-${etapa}.log"
salida="/var/log/lynis-${etapa}-salida.txt"
rm -f "$reporte"

# Lynis busca su carpeta "db" en la carpeta actual antes que en la del sistema,
# y la raíz del repo tiene una carpeta db/ (la de PostgreSQL). Por eso se corre
# desde /, para que use la de /usr/share/lynis.
cd /

echo "Corriendo Lynis $(lynis show version 2>/dev/null) (tarda 1 o 2 minutos)..."
# Se guarda la salida en un archivo: si Lynis falla, se muestra el error en
# vez de seguir con un resumen vacío.
lynis audit system --no-colors --quick \
  --report-file "$reporte" --log-file "$bitacora" >"$salida" 2>&1 || true

if [[ ! -s "$reporte" ]]; then
  echo "ERROR: Lynis no generó el reporte ($reporte). Últimas líneas:" >&2
  tail -n 25 "$salida" >&2
  exit 1
fi

# Tapa toda IP que no sea de la VPN, local o de documentación.
ocultar() {
  perl -pe 's/\b(?!10\.10\.|127\.|203\.0\.113\.)\d{1,3}(?:\.\d{1,3}){3}\b/x.x.x.x/g'
}

valor() { grep -m1 "^$1=" "$reporte" | cut -d= -f2-; }

{
  echo "== Lynis en la VM de Azure: ${etapa^^} del hardening (C17)"
  echo "Fecha:            $(date '+%Y-%m-%d %H:%M %Z')"
  echo "Lynis:            $(valor lynis_version)"
  echo "Sistema:          $(valor os_name) $(valor os_version)"
  echo "Pruebas hechas:   $(valor lynis_tests_done)"
  echo "ÍNDICE DE HARDENING: $(valor hardening_index) / 100"
  echo "Advertencias:     $(grep -c '^warning\[\]=' "$reporte" || true)"
  echo "Sugerencias:      $(grep -c '^suggestion\[\]=' "$reporte" || true)"
  echo
  echo "== Advertencias (prueba | descripción)"
  grep '^warning\[\]=' "$reporte" | cut -d= -f2- | cut -d'|' -f1,2 || true
  echo
  echo "== Sugerencias (prueba | descripción)"
  grep '^suggestion\[\]=' "$reporte" | cut -d= -f2- | cut -d'|' -f1,2 || true
} | ocultar > "$destino"

chown "$usuario" "$destino"
echo
head -n 9 "$destino"
echo
echo "Resumen completo en: $destino"
