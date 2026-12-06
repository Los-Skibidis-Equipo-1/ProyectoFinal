#!/bin/sh
# C9 - Arranque del centro de la VPN.
set -eu

ORIGEN=/tmp/wg0.conf.src
if [ ! -s "$ORIGEN" ]; then
    echo "[vpn] ERROR: falta la configuracion de WireGuard en $ORIGEN" >&2
    exit 1
fi

# La configuracion trae la llave privada del centro: permisos 600, nunca se imprime.
umask 077
tr -d '\r' < "$ORIGEN" > /etc/wireguard/wg0.conf
umask 022

# El centro reenvia paquetes entre nodos (Norte <-> Sur pasa por aqui).
# net.ipv4.ip_forward=1 se activa desde compose.yml (sysctls).
echo "[vpn] ip_forward = $(cat /proc/sys/net/ipv4/ip_forward)"

# Firewall (C11) antes de levantar la VPN.
nft -f /etc/nftables/centro.nft
echo "[vpn] Firewall cargado (bloqueo por omisión y ACL entre nodos)."

wg-quick up wg0
echo "[vpn] Centro de la VPN arriba:"
ip -brief address show wg0
wg show wg0 | grep -v 'private key' || true

# Al detener el contenedor se baja la interfaz de forma ordenada.
trap 'echo "[vpn] Bajando wg0"; wg-quick down wg0; exit 0' TERM INT
while true; do sleep 3600 & wait $!; done
