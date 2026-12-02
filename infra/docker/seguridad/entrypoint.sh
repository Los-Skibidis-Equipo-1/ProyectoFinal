#!/bin/sh
# C10 - Arranque del contenedor de seguridad.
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
if [ ! -s "$ORIGEN_LLAVES" ]; then
    echo "[seguridad] ERROR: no hay llaves publicas en $ORIGEN_LLAVES" >&2
    exit 1
fi
tr -d '\r' < "$ORIGEN_LLAVES" > "$DESTINO_LLAVES"
chown root:root "$DESTINO_LLAVES"
chmod 644 "$DESTINO_LLAVES"
echo "[seguridad] Llaves autorizadas para admin_nodo:"
ssh-keygen -l -f "$DESTINO_LLAVES"

# 3. Revisar que la configuracion sea valida antes de arrancar.
/usr/sbin/sshd -t

# 4. Arrancar sshd en primer plano (-D) y mandar la bitacora a docker logs (-e).
echo "[seguridad] sshd listo."
exec /usr/sbin/sshd -D -e
