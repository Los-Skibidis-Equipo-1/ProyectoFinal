#!/usr/bin/env bash
# C16 · Instala y configura fail2ban y el registro del firewall en la VM.
#
# Uso (en la VM, desde la raíz del repo):
#   sudo bash infra/azure/instalar_fail2ban.sh
#
# Se puede correr varias veces: deja todo igual.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Córrelo con sudo." >&2
  exit 1
fi

echo "== 1. Instalar fail2ban"
apt-get update -qq
apt-get install -y -qq fail2ban

echo "== 2. Copiar la configuración del equipo"
install -m 644 infra/fail2ban/jail.d/skibidis.local \
  /etc/fail2ban/jail.d/skibidis.local
install -m 644 infra/fail2ban/filter.d/skibidis-api-sesion.conf \
  /etc/fail2ban/filter.d/skibidis-api-sesion.conf

echo "== 3. Permitir que el firewall del centro registre lo que bloquea"
# centro.nft corre dentro del contenedor (otro espacio de red). Por defecto
# el kernel solo registra (nf_log) lo del espacio de red principal; esto lo
# permite también para los contenedores.
modprobe nf_log_syslog || true
echo nf_log_syslog > /etc/modules-load.d/skibidis-nflog.conf
echo 'net.netfilter.nf_log_all_netns = 1' \
  > /etc/sysctl.d/60-skibidis-nflog.conf
sysctl -q --system

echo "== 4. Revisar la configuración antes de arrancar"
fail2ban-client -t

echo "== 5. Arrancar fail2ban (y al reiniciar la VM)"
systemctl enable --now fail2ban
systemctl restart fail2ban
sleep 2

echo "== 6. Estado"
fail2ban-client status
fail2ban-client status sshd
fail2ban-client status skibidis-api-sesion
