# Hardening, IDS y captura de tráfico (C17)

## 1. Hardening de la VM de Azure (con Lynis antes y después)

1. `sudo bash infra/azure/lynis_resumen.sh antes` → `docs/evidencias/c17_lynis_antes.txt`.
2. `sudo bash infra/azure/hardening_vm.sh`.
3. `sudo bash infra/azure/lynis_resumen.sh despues` → `docs/evidencias/c17_lynis_despues.txt`.

### Resultado (2026-12-06, Lynis 3.0.9, Ubuntu 24.04)

| | Antes | Después |
|---|---|---|
| Índice de hardening | **70** / 100 | **80** / 100 |
| Pruebas hechas | 258 | 261 |
| Advertencias | 1 | 1 |
| Sugerencias | 39 | 32 |

- **La advertencia que queda (PKGS-7388) es un falso positivo.** Lynis 3.0.9 busca el repositorio de seguridad solo en los archivos `.list`. Ubuntu 24.04 usa el formato nuevo (`/etc/apt/sources.list.d/ubuntu.sources`), y ahí sí está `noble-security` (`docs/evidencias/c17_apt_security.txt`). No se agrega un repositorio duplicado solo para callar la advertencia.
- Las 32 sugerencias que quedan se aceptan por ahora. Por ejemplo, particiones separadas para `/tmp` y `/var`, que exigirían rehacer el disco de la VM, o un antimalware, que no cabe en 1 GiB. Están listadas en `c17_lynis_despues.txt`.

**Notas de operación:**
- Lynis busca su carpeta `db/` primero en la carpeta actual, y la raíz del repo tiene una `db/` (la de PostgreSQL). Por eso `lynis_resumen.sh` corre Lynis desde `/`. Si Lynis se corre a mano, que sea fuera del repo.
- `infra/azure/revertir_hardening.sh` quita lo que pone `hardening_vm.sh` (luego hay que hacer `sudo reboot` para que el kernel vuelva a sus valores). Se usó una vez para medir el "antes" de nuevo, y sirve si el hardening rompiera algo.

Lo que aplica `hardening_vm.sh` (entre paréntesis, la prueba de Lynis que atiende):

| Medida | Por qué |
|---|---|
| sysctl de red y kernel (KRNL-6000): sin redirecciones ICMP ni source routing, `log_martians`, `tcp_syncookies`, `kptr_restrict`, `dmesg_restrict`, `ptrace_scope`, sin `sysrq`, BPF solo para root | Menos formas de desviar tráfico, de leer el kernel o de depurar procesos ajenos |
| Módulos bloqueados (NETW-3200, FILE-6430): dccp, sctp, rds, tipc, cramfs, freevxfs, jffs2, hfs, hfsplus, usb-storage | La VM nunca los usa; si no se pueden cargar, sus fallas tampoco se pueden explotar |
| Sin volcados de memoria (KRNL-5820) | Un volcado de la API podría contener `JWT_SECRET` u otras llaves |
| Aviso legal en `/etc/issue` y `/etc/issue.net` (BANN-7126/7130) | Deja claro que el acceso no autorizado está prohibido y se registra |
| SSH extra (`20-skibidis-c17.conf`, SSH-7408): `ClientAliveInterval 300`, `ClientAliveCountMax 2`, `MaxSessions 2`, `TCPKeepAlive no`, sin reenvío de agente ni X11, `Banner` | Se cierran sesiones abandonadas y no hay funciones que no se usan. Se valida con `sshd -t` antes de recargar; si falla, se quita el archivo |
| `auditd` con reglas propias (ACCT-9628) | Registra quién lee o cambia los secretos (`/etc/skibidis/`), la configuración de SSH y fail2ban, los usuarios, sudo y el uso de Docker |
| `debsums` y `apt-show-versions` (PKGS-7370/7394) | Verificar que los archivos instalados no se alteraron e inventariar versiones |
| Quitar `telnet`, `ftp`, `rsh-client` y `talk` si estuvieran | Paquetes justos |

**Lo que NO se toca, a propósito:**
- `ip_forward` y `rp_filter`, que los usan Docker y la VPN;
- el NSG y `centro.nft` (C11 y C16) y fail2ban (C16);
- la configuración de SSH de C21, porque en sshd gana el primer valor leído y el archivo nuevo no puede aflojarla.

## 2. IDS: Suricata en la VPN

- **Dónde:** contenedor `ids-suricata` en la VM, con `network_mode: "service:wireguard"`, escuchando **`wg0` del centro**: todo el tráfico de la VPN, ya descifrado.
- **Por qué ahí:** el NSG de Azure tira casi todo lo que llega de internet antes de la VM, así que un escaneo desde fuera apenas toca 2 o 3 puertos. La VPN es la red interna de los nodos y de las bases. Suricata ve los paquetes **antes** que `centro.nft`, así que detecta el escaneo aunque el firewall lo tire.
- **Reglas:** solo las del equipo (`infra/suricata/skibidis.rules`, sid 9100001–9100006):
  - SYN masivo (`-sS`/`-sT`);
  - UDP masivo (`-sU`);
  - XMAS (`-sX`), NULL (`-sN`) y FIN (`-sF`);
  - barrido de ping (`-sn`).

  No se carga el conjunto completo de Emerging Threats porque usa cientos de MB y la VM tiene 1 GiB. Para un IDS con más cobertura habría que subir el tamaño de la VM.
- **Las reglas se montan en `/reglas/`, no en `/etc/suricata/rules/`.** Al arrancar, la imagen `jasonish/suricata` cambia el dueño de todo `/etc/suricata`. Con un archivo de solo lectura eso falla, y el contenedor se reinicia en bucle.
- **Alertas:** `sudo docker exec ids-suricata tail /var/log/suricata/fast.log` (también en `eve.json`).
- **Comprobar que cargó las reglas:** `sudo docker exec ids-suricata grep -i "rules successfully loaded" /var/log/suricata/suricata.log` → `6 rules successfully loaded, 0 rules failed`.

### Prueba (2026-12-06)

Desde el nodo de Chris (`10.10.0.3`), a propósito:
- `nmap -Pn -sS -T4 -p 1-1000 10.10.0.1`;
- `nmap -Pn -sX -T4 -p 1-100 10.10.0.1`.

| Escaneo | Lo que vio nmap | Lo que vio Suricata |
|---|---|---|
| `-sS` | 1000 puertos `filtered` | Alertas **sid 9100001** (escaneo de puertos TCP) desde `10.10.0.3` hacia `10.10.0.1`, una cada ~10 s mientras duró |
| `-sX` | 100 puertos `open\|filtered` | Una alerta **sid 9100003** (XMAS) por cada paquete, desde `10.10.0.3` |

**El firewall y el IDS se complementan.** `centro.nft` tiró todo el escaneo (nmap no encontró ningún puerto abierto), pero Suricata ve `wg0` antes de ese filtro y registró quién escaneó y cómo. Evidencias: `c17_ids_alertas.txt` (el `fast.log`), `c17_escaneo_wg0.pcap` y `c17_escaneo_wg0.txt`.

### Observaciones y ajustes pendientes

- **Falso positivo de 9100001 entre nodos.** Hubo alertas de `10.10.0.3` hacia `10.10.0.2:5432` que no eran escaneo: la primera llegó antes de la prueba. Eran reintentos de conexión entre las bases de dos nodos, mientras ese túnel estaba inestable. Además, el centro **reenvía** el tráfico entre nodos: cada paquete entra y sale por `wg0` y Suricata lo cuenta dos veces (se ve en el pcap: cada SYN aparece duplicado). Con eso, unos 10 reintentos ya llegan al umbral de 20. **Ajuste propuesto:** excluir el 5432 entre nodos de la VPN, o subir el umbral a 40 para el tráfico reenviado.
- **Ruido de XMAS, NULL y FIN.** Estas reglas alertan por paquete (unas 200 líneas para 100 puertos). **Ajuste propuesto:** agregarles `threshold: type limit, track by_src, count 1, seconds 60;`, para tener una alerta por IP por minuto.
- No se aplicaron todavía para que la evidencia corresponda a las reglas con las que se hizo la prueba.

## 3. Captura de tráfico: tcpdump

No se instala en la imagen de seguridad (paquetes justos): se usa un contenedor **temporal** (`nicolaka/netshoot`) que comparte la red del centro y se borra al terminar. La captura del escaneo queda en `docs/evidencias/c17_escaneo_wg0.pcap`, que se puede abrir en Wireshark, y su resumen en texto en `c17_escaneo_wg0.txt`.

## 4. Hardening del contenedor de seguridad (nodos)

| Medida | Antes | Después |
|---|---|---|
| Capacidades de Linux | Las ~14 que Docker da por defecto + `NET_ADMIN` | `cap_drop: ALL` y solo las necesarias (abajo) |
| Escalar privilegios | Posible con binarios setuid | `no-new-privileges:true` |
| `ping` y paquetes crudos | `NET_RAW` disponible: se podían fabricar paquetes (spoofing, escaneos desde el contenedor) | Sin `NET_RAW`. El `ping` de la imagen ya no corre (ver abajo); `ping_group_range` deja disponibles los sockets ICMP sin privilegios |
| Login | `PermitRootLogin no`, solo llaves, usuario `admin_nodo` (C10) | Igual |
| Paquetes | `openssh-server`, `wireguard-tools`, `iproute2`, `iputils-ping`, `nftables` | Igual: nmap y tcpdump se usan en contenedores temporales, no en la imagen |

Capacidades que se quedan y por qué:
- `NET_ADMIN`: cargar `nodo.nft` y levantar `wg0`.
- `NET_BIND_SERVICE`: sshd escucha en el 22.
- `SETUID`, `SETGID` y `SYS_CHROOT`: sshd separa privilegios (cada sesión corre como `admin_nodo`, en un proceso aislado).
- `CHOWN`, `DAC_OVERRIDE` y `FOWNER`: el arranque copia `authorized_keys` a la carpeta de `admin_nodo` y le pone dueño y permisos.
- `AUDIT_WRITE`: sshd registra los inicios de sesión.
- `KILL`: cuando una conexión termina, sshd (root) cierra su proceso hijo, que corre como otro usuario. Sin esta capacidad, el log mostraba `cleanup_exit: kill(...): Operation not permitted`, y cada conexión fallida dejaría un proceso huérfano. Si se juntan, se llena `MaxStartups` y el SSH deja de aceptar conexiones.

Se quitan, entre otras, `NET_RAW`, `MKNOD`, `SETFCAP`, `SETPCAP`, `FSETID` y `SYS_ADMIN`.

### Verificación (2026-12-06, nodo de Chris)

- `seguridad` y `pg-nodo` `Up`, `pg-nodo` `healthy`, handshake de WireGuard reciente.
- `ssh -p 2222 ... admin_nodo@127.0.0.1 "id"` → `uid=1000(admin_nodo)`.
- Antes y después de `CapEff`/`NoNewPrivs`: `docs/evidencias/c17_contenedor_capacidades.txt`.

**`ping` dentro de `seguridad` ya no funciona, a propósito.** El binario de la imagen pide la capacidad `cap_net_raw`. Con `NET_RAW` quitada y `no-new-privileges`, el kernel no lo deja ejecutar (`exec /usr/bin/ping: operation not permitted`). Para diagnosticar la VPN desde un nodo se usa un contenedor temporal que comparte su red:

```
docker run --rm --network container:seguridad nicolaka/netshoot ping -c 2 10.10.0.1
```

### Para el equipo, después del merge

Cada quien recrea su nodo, **primero `seguridad` y luego `pg-nodo`**, porque `pg-nodo` usa la red de `seguridad`. Desde la raíz del repo:

```
docker compose -f infra\docker\seguridad\compose.yml up -d --force-recreate
docker compose --env-file .env -f db\nodo\compose.yml up -d --force-recreate
```

`$env:WG_CONF` debe apuntar a su `wg0.conf`. Si no, Docker crea una carpeta vacía en su lugar y la VPN no levanta.

**sshd sigue corriendo como root dentro del contenedor:** lo necesita para separar privilegios y cambiar al usuario de cada sesión. Nadie entra como root (`PermitRootLogin no`), las sesiones corren como `admin_nodo`, y el root del contenedor ya no tiene las capacidades que quitamos.
