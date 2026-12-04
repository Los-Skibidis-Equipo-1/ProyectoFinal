#!/bin/sh
# Arranque del contenedor de seguridad (C10: SSH, C9: WireGuard, C11: firewall).
set -eu

LLAVE_HOST=/etc/ssh/llaves_host/ssh_host_ed25519_key
ORIGEN_LLAVES=/tmp/authorized_keys_src
DESTINO_LLAVES=/etc/ssh/authorized_keys/admin_nodo

# 1. Llave del servidor: se crea solo la primera vez y se guarda en un volumen.
#    Asi cada nodo tiene su propia identidad y no cambia al reiniciar.
if [ ! -f "$LLAVE_HOST" ]; then
    echo "[seguridad] Generando llave ed25519 del servidor..."
    ssh-keygen -q -t ed25519 -N "" -f "$LLAVE_HOST"
fi
chmod 600 "$LLAVE_HOST"
echo "[seguridad] Huella de este servidor (compara al conectarte por primera vez):"
ssh-keygen -l -f "$LLAVE_HOST.pub"

# 2. Llaves publicas autorizadas. El archivo montado desde Windows trae
#    permisos que sshd rechaza (StrictModes), asi que se copia con los correctos.
if [ ! -f "$ORIGEN_LLAVES" ] || [ ! -s "$ORIGEN_LLAVES" ]; then
    echo "[seguridad] ERROR: no hay un archivo de llaves publicas en $ORIGEN_LLAVES (revisa authorized_keys o SSH_AUTHORIZED_KEYS)" >&2
    exit 1
fi
tr -d '\r' < "$ORIGEN_LLAVES" > "$DESTINO_LLAVES"
chown root:root "$DESTINO_LLAVES"
chmod 644 "$DESTINO_LLAVES"
echo "[seguridad] Llaves autorizadas para admin_nodo:"
ssh-keygen -l -f "$DESTINO_LLAVES"

# 3. Firewall (C11): se carga ANTES de levantar la VPN y SSH, para que
#    nunca haya un momento con los puertos abiertos.
nft -f /etc/nftables/nodo.nft
echo "[seguridad] Firewall cargado (bloqueo por omisión)."

# 4. VPN (C9). Si se monto una configuracion de WireGuard, se levanta wg0.
#    La configuracion trae la llave privada: se copia con permisos 600 y
#    nunca se imprime.
ORIGEN_WG=/tmp/wg0.conf.src
if [ -f "$ORIGEN_WG" ] && [ -s "$ORIGEN_WG" ]; then
    umask 077
    tr -d '\r' < "$ORIGEN_WG" > /etc/wireguard/wg0.conf
    umask 022
    echo "[seguridad] Levantando la VPN (wg0)..."
    wg-quick up wg0
    ip -brief address show wg0
else
    echo "[seguridad] Sin configuracion de WireGuard: la VPN no se levanta."
fi

# 5. Revisar que la configuracion de SSH sea valida antes de arrancar.
/usr/sbin/sshd -t

# 6. Arrancar sshd en primer plano (-D) y mandar la bitacora a docker logs (-e).
echo "[seguridad] sshd listo."
exec /usr/sbin/sshd -D -e
