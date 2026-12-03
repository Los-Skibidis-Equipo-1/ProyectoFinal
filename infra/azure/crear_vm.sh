#!/usr/bin/env bash
# C21 - Creación de la VM de Azure (registro reproducible de lo que se hizo).
# Se ejecuta en Azure Cloud Shell (Bash). No contiene IPs, ids ni llaves.
#
# Antes de correrlo:
#   1) Copiar la llave PÚBLICA a Cloud Shell:  echo "ssh-ed25519 AAAA... chris-azure" > ~/skibidis_azure.pub
#   2) Definir la IP pública de quien administra:  export MI_IP=x.x.x.x
set -euo pipefail

RG=rg-skibidis-proyecto
VM=vm-skibidis-azure
NSG=${VM}NSG
# Regiones permitidas por la política "Allowed resource deployment regions" de la
# suscripción: brazilsouth, westus, norwayeast, belgiumcentral, chilecentral.
# West US y Brazil South no tenían capacidad para tamaños B pequeños (2026-12-01).
REGION=chilecentral
TAMANO=Standard_B2ats_v2   # 2 vCPU, 1 GiB, AMD x64

# 1. VM: Ubuntu 24.04 LTS, solo llave SSH, disco SSD estándar, IP pública estática.
az vm create -g "$RG" -n "$VM" -l "$REGION" \
  --image Ubuntu2404 --size "$TAMANO" \
  --admin-username admin_azure --authentication-type ssh \
  --ssh-key-values ~/skibidis_azure.pub \
  --storage-sku StandardSSD_LRS --public-ip-sku Standard \
  --nsg-rule SSH \
  --os-disk-delete-option Delete --nic-delete-option Delete -o table

# 2. NSG: SSH solo desde la IP de quien administra; 443/TCP y 51820/UDP abiertos.
#    Todo lo demás lo bloquea la regla por defecto DenyAllInBound.
az network nsg rule update -g "$RG" --nsg-name "$NSG" -n default-allow-ssh \
  --source-address-prefixes "${MI_IP}/32"
az network nsg rule create -g "$RG" --nsg-name "$NSG" -n permitir-https \
  --priority 1010 --direction Inbound --access Allow --protocol Tcp \
  --destination-port-ranges 443 --source-address-prefixes "*"
az network nsg rule create -g "$RG" --nsg-name "$NSG" -n permitir-wireguard \
  --priority 1020 --direction Inbound --access Allow --protocol Udp \
  --destination-port-ranges 51820 --source-address-prefixes "*"

# 3. Apagado automático: NO es posible en esta suscripción (probado 2026-12-01).
#    - Sin -l se crea en la región del grupo (mexicocentral): RequestDisallowedByAzure.
#    - Con -l chilecentral: LocationNotAvailableForResourceType (Microsoft.DevTestLab/schedules
#      no existe en Chile Central).
#    - Con -l westus: InvalidScheduleLocation (el horario debe estar en la región de la VM).
#    Regla del equipo: desasignar la VM al terminar cada sesión y usar las alertas
#    de presupuesto como respaldo:
#      az vm deallocate -g "$RG" -n "$VM"     # apagar sin cobrar cómputo
#      az vm start      -g "$RG" -n "$VM"     # volver a prender

# 4. Huella de la llave del servidor, para comprobarla en la primera conexión.
az vm run-command invoke -g "$RG" -n "$VM" --command-id RunShellScript \
  --scripts "ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub"