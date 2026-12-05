# C9 - Centro de la VPN en estrella (corre en la VM de Azure).
# Se construye con la carpeta infra/ como contexto.
FROM debian:12-slim

# Herramientas de WireGuard y de red, y nftables para el firewall (C11).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        wireguard-tools iproute2 iputils-ping nftables \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /etc/wireguard

COPY docker/wireguard/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY firewall/centro.nft /etc/nftables/centro.nft
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh /etc/nftables/centro.nft \
    && chmod 755 /usr/local/bin/entrypoint.sh

EXPOSE 51820/udp
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
