#!/usr/bin/env bash
# C17 · Hardening de la VM de Azure (Ubuntu 24.04).
#
# Uso (en la VM, desde la raíz del repo, DESPUÉS de "lynis_resumen.sh antes"):
#   sudo bash infra/azure/hardening_vm.sh
#
# Se puede correr varias veces. No toca nada que necesiten Docker, la VPN ni la
# API: NO cambia ip_forward ni rp_filter (Docker y WireGuard los usan), ni el
# firewall del NSG o de centro.nft, ni fail2ban (C16).
#
# IMPORTANTE: deja abierta tu sesión SSH actual mientras corre. Si al final
# no puedes abrir una sesión NUEVA, todavía tienes la vieja para arreglarlo.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Córrelo con sudo." >&2
  exit 1
fi

echo "== 1. Kernel y red (sysctl)"
cat > /etc/sysctl.d/70-skibidis-hardening.conf <<'EOF'
# C17 · Hardening del kernel y de la red (Lynis KRNL-6000).
# Redirecciones ICMP y source routing: un atacante en la red podría desviar
# tráfico; un servidor no los necesita.
net.ipv4.conf.all.accept_redirects = 0
net.ipv4.conf.default.accept_redirects = 0
net.ipv6.conf.all.accept_redirects = 0
net.ipv6.conf.default.accept_redirects = 0
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.default.send_redirects = 0
net.ipv4.conf.all.accept_source_route = 0
net.ipv4.conf.default.accept_source_route = 0
# Registrar paquetes con origen imposible y defenderse de SYN flood.
net.ipv4.conf.all.log_martians = 1
net.ipv4.conf.default.log_martians = 1
net.ipv4.icmp_echo_ignore_broadcasts = 1
net.ipv4.tcp_syncookies = 1
# Ocultar direcciones del kernel y su log a usuarios sin privilegios.
kernel.kptr_restrict = 2
kernel.dmesg_restrict = 1
# Sin teclas mágicas, sin depurar procesos ajenos, sin volcados de memoria
# de programas con setuid.
kernel.sysrq = 0
kernel.yama.ptrace_scope = 1
fs.suid_dumpable = 0
# Protecciones de archivos en carpetas compartidas (/tmp).
fs.protected_fifos = 2
fs.protected_regular = 2
# BPF solo para root, y su compilador endurecido.
kernel.unprivileged_bpf_disabled = 1
net.core.bpf_jit_harden = 2
EOF
sysctl -q --system

echo "== 2. Protocolos y sistemas de archivos que no se usan (NETW-3200, FILE-6430)"
cat > /etc/modprobe.d/skibidis-hardening.conf <<'EOF'
# C17 · Módulos que esta VM nunca necesita. "install ... /bin/false" impide
# cargarlos aunque alguien lo intente (menos superficie de ataque).
install dccp /bin/false
install sctp /bin/false
install rds /bin/false
install tipc /bin/false
install cramfs /bin/false
install freevxfs /bin/false
install jffs2 /bin/false
install hfs /bin/false
install hfsplus /bin/false
install usb-storage /bin/false
EOF

echo "== 3. Sin volcados de memoria (KRNL-5820)"
# Un volcado puede contener secretos (por ejemplo, el JWT_SECRET de la API).
echo '* hard core 0' > /etc/security/limits.d/60-skibidis-sin-core.conf
mkdir -p /etc/systemd/coredump.conf.d
printf '[Coredump]\nStorage=none\nProcessSizeMax=0\n' \
  > /etc/systemd/coredump.conf.d/skibidis.conf

echo "== 4. Aviso legal (BANN-7126, BANN-7130)"
aviso='Acceso solo para personal autorizado del equipo Los Skibidis.
Toda la actividad se registra y se revisa.'
echo "$aviso" > /etc/issue
echo "$aviso" > /etc/issue.net

echo "== 5. SSH: ajustes extra (SSH-7408)"
install -m 644 infra/ssh/20-skibidis-c17-azure.conf \
  /etc/ssh/sshd_config.d/20-skibidis-c17.conf
if sshd -t; then
  systemctl reload ssh
  echo "   sshd -t correcto; SSH recargado."
else
  echo "   ERROR en la configuración de SSH: se quita el archivo nuevo." >&2
  rm -f /etc/ssh/sshd_config.d/20-skibidis-c17.conf
  exit 1
fi

echo "== 6. Paquetes: auditoría y herramientas que sugiere Lynis"
apt-get update -qq
# auditd: registro de auditoría del kernel (ACCT-9628).
# debsums: verifica que los archivos instalados no se hayan alterado (PKGS-7370).
# apt-show-versions: inventario de versiones de paquetes (PKGS-7394).
apt-get install -y -qq auditd debsums apt-show-versions
# Clientes inseguros que no deben estar en un servidor (si estuvieran).
for paquete in telnet ftp rsh-client talk; do
  if dpkg -s "$paquete" >/dev/null 2>&1; then
    apt-get purge -y -qq "$paquete"
    echo "   quitado: $paquete"
  fi
done

echo "== 7. Reglas de auditoría (quién toca los secretos y la configuración)"
cat > /etc/audit/rules.d/skibidis.rules <<'EOF'
# C17 · Vigilar los archivos sensibles de la VM.
# Secretos de la VPN y de la API (lectura, escritura y cambio de permisos).
-w /etc/skibidis/ -p rwa -k skibidis-secretos
# Configuración de SSH y de fail2ban.
-w /etc/ssh/ -p wa -k ssh-config
-w /etc/fail2ban/ -p wa -k fail2ban-config
# Usuarios, grupos y sudo.
-w /etc/passwd -p wa -k identidad
-w /etc/shadow -p wa -k identidad
-w /etc/group -p wa -k identidad
-w /etc/sudoers -p wa -k sudoers
-w /etc/sudoers.d/ -p wa -k sudoers
# Uso de Docker (quién levanta o cambia contenedores).
-w /usr/bin/docker -p x -k docker
EOF
systemctl enable --now auditd
augenrules --load >/dev/null
echo "   Reglas activas: $(auditctl -l | wc -l)"

echo
echo "Listo. Ahora, SIN cerrar esta sesión, abre otra terminal y comprueba que"
echo "puedes entrar por SSH. Luego corre: sudo bash infra/azure/lynis_resumen.sh despues"
