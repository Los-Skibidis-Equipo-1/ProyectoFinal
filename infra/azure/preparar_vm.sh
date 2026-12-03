#!/usr/bin/env bash
# C21 - Preparación de la VM de Azure: actualizaciones, swap y Docker.
# Se ejecuta DENTRO de la VM como admin_azure:  bash preparar_vm.sh
# El endurecimiento de SSH está en infra/ssh/10-skibidis-azure.conf (C10).
set -euo pipefail

echo "== 1. Actualizaciones del sistema"
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get upgrade -y

echo "== 2. Swap de 2 GiB (la VM solo tiene 1 GiB de RAM)"
if ! sudo swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab > /dev/null
fi
# Usar la swap solo cuando de verdad haga falta.
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-skibidis-swap.conf > /dev/null
sudo sysctl --system > /dev/null

echo "== 3. Docker Engine desde el repositorio oficial de Docker"
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
# Nota: admin_azure NO se agrega al grupo docker (equivale a root); se usa sudo.

echo "== 4. Actualizaciones de seguridad automáticas"
sudo apt-get install -y unattended-upgrades
systemctl is-enabled unattended-upgrades

echo "== 5. Verificación"
lsb_release -ds
echo "vCPU: $(nproc)"
free -h
sudo swapon --show
sudo docker version --format 'Docker {{.Server.Version}}'
sudo docker compose version
sudo docker run --rm hello-world | head -n 3
echo "== Listo"