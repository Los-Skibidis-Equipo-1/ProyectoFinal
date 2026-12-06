#!/usr/bin/env bash
# C17 · Quita el hardening de hardening_vm.sh para poder medir con Lynis el
# estado ANTES. Solo se usa si el "antes" no se pudo medir a tiempo.
#
# Uso (en la VM, desde la raíz del repo):
#   sudo bash infra/azure/revertir_hardening.sh
#   sudo reboot        # los valores del kernel vuelven a los de fábrica
#
# No toca Docker, la VPN, la API, centro.nft ni fail2ban (C16).
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Córrelo con sudo." >&2
  exit 1
fi

echo "== Quitando archivos del hardening"
rm -fv /etc/sysctl.d/70-skibidis-hardening.conf \
       /etc/modprobe.d/skibidis-hardening.conf \
       /etc/security/limits.d/60-skibidis-sin-core.conf \
       /etc/systemd/coredump.conf.d/skibidis.conf \
       /etc/audit/rules.d/skibidis.rules

echo "== Aviso legal de fábrica"
printf 'Ubuntu 24.04 LTS \\n \\l\n\n' > /etc/issue
echo 'Ubuntu 24.04 LTS' > /etc/issue.net

echo "== SSH sin los ajustes de C17"
rm -fv /etc/ssh/sshd_config.d/20-skibidis-c17.conf
sshd -t && systemctl reload ssh

echo "== Quitando auditd, debsums y apt-show-versions"
apt-get purge -y -qq auditd debsums apt-show-versions || true
apt-get autoremove -y -qq || true

echo
echo "Listo. Ahora: sudo reboot   (los contenedores vuelven solos al arrancar)"
