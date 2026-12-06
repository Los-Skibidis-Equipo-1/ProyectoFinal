# Registro de eventos de seguridad y fail2ban (C16)

**Criterio:** un intento fallido de SSH queda registrado. Además se registran los inicios de sesión fallidos en la API y lo que bloquea el firewall, y fail2ban bloquea a quien insiste.

## Qué se registra y dónde

| Evento | Dónde queda | Cómo verlo |
|---|---|---|
| SSH fallido a la **VM** (usuario no permitido, llave no autorizada, cierre antes de autenticar) | journald (`ssh.service`), con `LogLevel VERBOSE` (C21) | `sudo journalctl -u ssh --since "15 min ago"` |
| SSH fallido a un **nodo** (contenedor `seguridad`) | salida de `sshd -D -e` → `docker logs`, con `LogLevel VERBOSE` (C10) | `docker logs seguridad --since 15m` |
| Inicio de sesión fallido en la **API** (`POST /sesion` → 401) | bitácora JSON de la API (B13) → journald (`tag: skibidis-api`) | `sudo journalctl -t skibidis-api --since "15 min ago"` |
| Paquete **bloqueado por el firewall del centro** (`centro.nft`) | log del kernel, prefijo `skibidis-centro-` (con límite de 6 por minuto) | `sudo journalctl -k --since "15 min ago" \| grep skibidis-centro` |
| **Bloqueos de fail2ban** | `/var/log/fail2ban.log` | `sudo fail2ban-client status <jail>` |

## fail2ban (VM de Azure)

Configuración en `infra/fail2ban/`; se instala con `sudo bash infra/azure/instalar_fail2ban.sh`.

| Jail | Detecta | Límite | Bloqueo |
|---|---|---|---|
| `sshd` (modo `aggressive`) | intentos fallidos de SSH | 5 en 10 min | 1 h, puerto 22 (hook **input**) |
| `skibidis-api-sesion` | `POST /sesion` con 401 (filtro propio) | 10 en 10 min | 1 h, puerto 443 (hook **forward**) |

- **Por qué forward para la API:** el 443 no lo atiende la VM; Docker lo reenvía al contenedor del centro (DNAT). Esos paquetes pasan por la cadena forward del kernel, no por input. Un bloqueo en input no los detendría.
- **Nunca se bloquea** a la VM ni a la VPN del equipo (`ignoreip = 127.0.0.1/8 ::1 10.10.0.0/24`).
- fail2ban usa su propia tabla de nftables (`f2b-table`), sin tocar las reglas de Docker ni de `centro.nft`.
- Capas: el **NSG** de Azure ya limita el SSH a la IP del responsable (C21). fail2ban es una segunda línea si esa regla cambia, y la principal para el 443, que es público.
- **Ojo al probar:** en modo `aggressive`, un solo intento fallido de SSH puede contar 2 veces (por ejemplo, `Invalid user …` y `Connection closed by invalid user …`). Con `maxretry = 5`, tres intentos seguidos bastan para bloquear la IP. Así pasó al sacar la evidencia: el responsable quedó bloqueado en el puerto 22, se comprobó el bloqueo (`Total banned: 1`) y se desbloqueó con `az vm run-command invoke … fail2ban-client set sshd unbanip <IP>`, que no necesita SSH. El 443 y la VPN siguieron funcionando.

## Nodos: "equivalente" a fail2ban

El SSH de los nodos se publica solo en `127.0.0.1:2222` y por la VPN (C10, C11), nunca a internet. Ahí la protección es:
- solo llaves (`AuthenticationMethods publickey`, `PasswordAuthentication no`);
- `MaxAuthTries 3` y `LoginGraceTime 30`;
- `AllowUsers admin_nodo`;
- el firewall `nodo.nft`.

Cada intento fallido queda en `docker logs seguridad`. Un fail2ban en cada nodo bloquearía casi siempre a `127.0.0.1` o a la propia VPN, que justamente no se quiere bloquear.

## Evidencias

- `docs/evidencias/c16_ssh_vm_fallido.txt`: intento con usuario no permitido y con llave no autorizada, en journald, y `fail2ban-client status sshd` contándolos.
- `docs/evidencias/c16_ssh_nodo_fallido.txt`: intento fallido al nodo en `docker logs seguridad`.
- `docs/evidencias/c16_api_sesion_fallida.txt`: inicios de sesión fallidos en la bitácora de la API y en `fail2ban-client status skibidis-api-sesion`.
- `docs/evidencias/c16_firewall_log.txt`: paquete bloqueado por `centro.nft` en el log del kernel.
- `docs/evidencias/c16_ban_prueba.txt`: bloqueo y desbloqueo de una IP de documentación (`203.0.113.10`) y la regla que crea fail2ban en nftables.

Todas con las IP públicas reales ocultas.
