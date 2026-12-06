# Contenedor de seguridad del nodo.
#  - C10: SSH solo con llaves.
#  - C9: WireGuard, para unirse a la VPN en estrella con Azure al centro.
#  - C11: firewall con nftables (bloqueo por omisión).
# Se construye con la carpeta infra/ como contexto, para poder copiar la
# configuracion de infra/ssh (y despues infra/firewall e infra/ids).
# Imagen base oficial de Debian 12 (bookworm), version slim.
FROM debian:12-slim

# Solo instalamos lo necesario: el servidor SSH.
# --no-install-recommends evita paquetes extra (menos superficie de ataque).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        openssh-server \
        wireguard-tools iproute2 iputils-ping \
        nftables \
    && rm -rf /var/lib/apt/lists/*

# Usuario administrador del nodo. Nunca se entra como root.
# La contrasena "*" significa "no hay contrasena valida": nadie puede entrar
# con contrasena, pero la cuenta no queda bloqueada para entrar con llave.
RUN useradd --create-home --shell /bin/bash admin_nodo \
    && usermod --password '*' admin_nodo

# Carpetas que usa sshd:
#  - /run/sshd: la necesita sshd para arrancar.
#  - /etc/ssh/llaves_host: llaves propias del servidor (se generan al arrancar).
#  - /etc/ssh/authorized_keys: llaves publicas de quien puede entrar.
RUN mkdir -p /run/sshd /etc/ssh/llaves_host /etc/ssh/authorized_keys /etc/wireguard \
    && rm -f /etc/ssh/ssh_host_*

# Dentro de un contenedor no se puede escribir /proc/self/loginuid, y si
# pam_loginuid es obligatorio, sshd cierra la sesion justo despues de entrar.
RUN sed -i 's/^session\s\+required\s\+pam_loginuid.so/session optional pam_loginuid.so/' /etc/pam.d/sshd

# Nuestra configuracion reemplaza por completo la de Debian.
COPY ssh/sshd_config /etc/ssh/sshd_config
COPY docker/seguridad/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY firewall/nodo.nft /etc/nftables/nodo.nft

# Por si Git en Windows cambio los finales de linea a CRLF.
RUN sed -i 's/\r$//' /etc/ssh/sshd_config /usr/local/bin/entrypoint.sh /etc/nftables/nodo.nft \
    && chmod 644 /etc/ssh/sshd_config \
    && chmod 755 /usr/local/bin/entrypoint.sh

EXPOSE 22

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
