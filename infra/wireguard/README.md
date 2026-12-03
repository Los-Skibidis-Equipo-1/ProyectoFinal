# VPN WireGuard en estrella (C9)

Responsable: Christopher Orlando Jáuregui Rangel (chrisorJR09). Issue #50.

La VM de Azure es el centro. Cada nodo (laptop) se conecta **hacia** ella por el puerto UDP 51820, así que no se abre ningún puerto en las casas. El tráfico entre nodos (por ejemplo Norte ↔ Sur) pasa por el centro.

| Equipo | Quién | IP en la VPN | Dónde corre WireGuard |
|---|---|---|---|
| Centro de la estrella | VM de Azure | `10.10.0.1` | Contenedor `vpn-centro` (`infra/docker/wireguard`) |
| Norte | Andrea | `10.10.0.2` | Contenedor de seguridad del nodo (`infra/docker/seguridad`) |
| Centro | Chris | `10.10.0.3` | Contenedor de seguridad del nodo |
| Sur | Alexa | `10.10.0.4` | Contenedor de seguridad del nodo |

Reglas: las llaves **privadas** nunca se suben al repositorio ni se pegan en un chat. Solo se comparten las **públicas**.

## Para cada integrante (una sola vez)

En PowerShell, desde `infra/docker/seguridad`:

```powershell
# 1. Construir la imagen del contenedor de seguridad
docker compose build

# 2. Generar el par de llaves de tu nodo en $HOME\.wireguard (fuera del repo)
New-Item -ItemType Directory -Force $HOME\.wireguard | Out-Null
docker run --rm -v "${HOME}\.wireguard:/llaves" skibidis/seguridad:c9 sh -c "umask 077; wg genkey > /llaves/privada; wg pubkey < /llaves/privada > /llaves/publica"

# 3. Mandarle a Chris SOLO tu llave pública
Get-Content $HOME\.wireguard\publica
```

Cuando Chris te pase la llave pública del centro:

1. Copia `infra/wireguard/nodo.conf.ejemplo` a `$HOME\.wireguard\wg0.conf`.
2. Cambia `10.10.0.X` por tu IP, `LLAVE_PRIVADA_DE_TU_NODO` por el contenido de `$HOME\.wireguard\privada` y `LLAVE_PUBLICA_DEL_CENTRO` por la que te pasó Chris.
3. Levanta el contenedor con la VPN:

```powershell
$env:WG_CONF = "$HOME\.wireguard\wg0.conf"
docker compose up -d --build
docker logs seguridad
docker exec seguridad ping -c 3 10.10.0.1
```

## Pruebas (criterio de terminado)

Desde cada nodo:

```powershell
docker exec seguridad sh -c "for ip in 10.10.0.1 10.10.0.2 10.10.0.3 10.10.0.4; do ping -c 2 -W 2 `$ip; done"
docker exec seguridad wg show wg0
```

`wg show` imprime llaves **públicas** y el último *handshake*; nunca imprime la privada.

## Centro en la VM de Azure (lo hace Chris)

```bash
# En la VM, con el repositorio clonado
sudo modprobe wireguard
echo wireguard | sudo tee /etc/modules-load.d/wireguard.conf
sudo mkdir -p /etc/skibidis && sudo chmod 700 /etc/skibidis
# Llaves del centro, generadas dentro de la VM (la privada nunca sale de ahí)
cd infra/wireguard/azure
sudo docker compose build
sudo docker run --rm -v /etc/skibidis:/llaves skibidis/vpn-centro:c9 sh -c "umask 077; wg genkey > /llaves/privada; wg pubkey < /llaves/privada > /llaves/publica"
# Crear /etc/skibidis/wg0.conf a partir de centro-azure.conf.ejemplo, con permisos 600
sudo WG_CONF=/etc/skibidis/wg0.conf docker compose up -d
sudo docker logs vpn-centro
```

Para agregar un nodo nuevo se añade su bloque `[Peer]` en `/etc/skibidis/wg0.conf` y se reinicia el contenedor (`sudo docker restart vpn-centro`).
