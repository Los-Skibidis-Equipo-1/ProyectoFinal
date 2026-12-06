# Hardening, IDS y captura de tráfico (C17)

## 1. Hardening de la VM de Azure (con Lynis antes y después)

1. `sudo bash infra/azure/lynis_resumen.sh antes` → `docs/evidencias/c17_lynis_antes.txt`.
2. `sudo bash infra/azure/hardening_vm.sh`.
3. `sudo bash infra/azure/lynis_resumen.sh despues` → `docs/evidencias/c17_lynis_despues.txt`.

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
- **Alertas:** `sudo docker exec ids-suricata tail /var/log/suricata/fast.log` (también en `eve.json`).
- **Prueba:** desde un nodo, `nmap -sS` y `nmap -sX` contra `10.10.0.1` → alertas 9100001 y 9100003 (`docs/evidencias/c17_ids_alertas.txt`).

## 3. Captura de tráfico: tcpdump

No se instala en la imagen de seguridad (paquetes justos): se usa un contenedor **temporal** (`nicolaka/netshoot`) que comparte la red del centro y se borra al terminar. La captura del escaneo queda en `docs/evidencias/c17_escaneo_wg0.pcap`, que se puede abrir en Wireshark, y su resumen en texto en `c17_escaneo_wg0.txt`.

## 4. Hardening del contenedor de seguridad (nodos)

| Medida | Antes | Después |
|---|---|---|
| Capacidades de Linux | Las ~14 que Docker da por defecto + `NET_ADMIN` | `cap_drop: ALL` y solo las necesarias (abajo) |
| Escalar privilegios | Posible con binarios setuid | `no-new-privileges:true` |
| `ping` | Necesitaba `NET_RAW` (paquetes crudos) | Sockets ICMP sin privilegios (`ping_group_range`); sin `NET_RAW` no se pueden fabricar paquetes |
| Login | `PermitRootLogin no`, solo llaves, usuario `admin_nodo` (C10) | Igual |
| Paquetes | `openssh-server`, `wireguard-tools`, `iproute2`, `iputils-ping`, `nftables` | Igual: nmap y tcpdump se usan en contenedores temporales, no en la imagen |

Capacidades que se quedan y por qué:
- `NET_ADMIN`: cargar `nodo.nft` y levantar `wg0`.
- `NET_BIND_SERVICE`: sshd escucha en el 22.
- `SETUID`, `SETGID` y `SYS_CHROOT`: sshd separa privilegios (cada sesión corre como `admin_nodo`, en un proceso aislado).
- `CHOWN`, `DAC_OVERRIDE` y `FOWNER`: el arranque copia `authorized_keys` a la carpeta de `admin_nodo` y le pone dueño y permisos.
- `AUDIT_WRITE`: sshd registra los inicios de sesión.

Se quitan, entre otras, `NET_RAW`, `MKNOD`, `SETFCAP`, `SETPCAP`, `FSETID` y `KILL`.

**sshd sigue corriendo como root dentro del contenedor:** lo necesita para separar privilegios y cambiar al usuario de cada sesión. Nadie entra como root (`PermitRootLogin no`), las sesiones corren como `admin_nodo`, y el root del contenedor ya no tiene las capacidades que quitamos.
