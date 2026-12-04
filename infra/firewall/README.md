# Firewall de los nodos y del centro (C11)

Responsable: Christopher Orlando Jáuregui Rangel (chrisorJR09). Issue #52.

Tres capas, de afuera hacia adentro:

1. **NSG de Azure** (ACL de la nube): solo 22/tcp desde la IP del administrador, 443/tcp y 51820/udp hacia la VM. Ver `docs/red.md`.
2. **NAT de Docker:** solo se publica lo necesario. En la VM, 51820/udp hacia `vpn-centro`; en cada nodo, SSH solo en `127.0.0.1:2222`. PostgreSQL no se publica en ningún equipo.
3. **nftables dentro de los contenedores**, con bloqueo por omisión (`policy drop`):
   - `nodo.nft` (contenedor `seguridad`, compartido con `pg-nodo` y MongoDB);
   - `centro.nft` (contenedor `vpn-centro`), que además funciona como **ACL entre nodos**.

## Qué permite cada uno

| Contenedor | Entra | Desde | Lo demás |
|---|---|---|---|
| `seguridad` (nodo) | 22/tcp | VPN (`wg0`) o SSH local (`eth0`, 127.0.0.1:2222) | Se cuenta y se bloquea |
| | 5432/tcp (PostgreSQL), 27017/tcp (MongoDB) | **Solo VPN** (`wg0`, `10.10.0.0/24`) | |
| | ping | Solo VPN | |
| | 51820/udp (respuestas del centro) | `eth0` | |
| `vpn-centro` (Azure) | 51820/udp | `eth0` | Se cuenta y se bloquea |
| | ping | VPN | |
| `vpn-centro`, **reenvío entre nodos** | ping, 5432, 27017, 22 | De un nodo a otro, dentro de la VPN | Se cuenta y se bloquea |

La salida no se filtra (`policy accept`): el nodo necesita salir hacia Azure, hacia los otros nodos y para actualizarse.

El firewall se carga en el arranque del contenedor, **antes** de levantar la VPN y SSH, así que no hay un momento con los puertos abiertos.

Las reglas solo reemplazan la tabla `inet filtro`. No se usa `flush ruleset`, porque borraría las reglas NAT que Docker crea dentro de cada contenedor para su DNS interno (`127.0.0.11`): sin ellas el contenedor no resuelve nombres y la VPN no encuentra el centro.

## Cómo administrar la base sin abrir el puerto

```powershell
docker exec -it pg-nodo psql -U postgres
```

`docker exec` no pasa por la red, así que el firewall no lo bloquea y el 5432 sigue cerrado para todo lo que no venga de la VPN.

## Ver las reglas y los contadores

```powershell
docker exec seguridad nft list ruleset
```

```bash
sudo docker exec vpn-centro nft list ruleset
```

Las líneas `counter packets N bytes M comment "bloqueado ..."` muestran cuánto tráfico se ha rechazado. Es la bitácora del firewall.

## Cambiar una regla (por ejemplo, abrir un puerto nuevo solo por la VPN)

1. Agregar una línea en `nodo.nft`, antes del `counter` final:
   `iifname "wg0" ip saddr $VPN tcp dport 8080 accept comment "ejemplo"`
2. Probar en caliente: `docker cp nodo.nft seguridad:/tmp/` y `docker exec seguridad nft -c -f /tmp/nodo.nft` (revisa) y `docker exec seguridad nft -f /tmp/nodo.nft` (aplica).
3. Para que sea permanente: `docker compose up -d --build`.
