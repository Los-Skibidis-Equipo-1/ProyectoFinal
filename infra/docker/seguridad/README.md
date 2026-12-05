# Contenedor de seguridad del nodo (C10: SSH solo con llaves)

Responsable: Christopher Orlando Jáuregui Rangel (chrisorJR09). Issue #51.

Cada nodo de datos (Norte, Centro y Sur) lleva un contenedor Linux de seguridad. En C10 ese contenedor ofrece **administración remota solo por SSH con llaves**:

- Usuario único permitido: `admin_nodo` (sin contraseña válida). `root` no puede entrar.
- Autenticación: solo llave pública (`AuthenticationMethods publickey`). Contraseña e interactiva apagadas.
- Límites: 3 intentos por conexión, 30 s para autenticarse, sesiones inactivas cerradas a los 10 min.
- Reenvíos (X11, agente, TCP, túnel) apagados.
- Bitácora de accesos con `LogLevel VERBOSE` (registra la huella de la llave usada), visible con `docker logs seguridad`.
- Llave del servidor ed25519 propia de cada nodo, generada al primer arranque y guardada en un volumen.

Este contenedor también levanta la VPN WireGuard (C9, ver `infra/wireguard/README.md`) y carga el firewall nftables al arrancar (C11, ver `infra/firewall/README.md`). fail2ban, el IDS y Lynis se agregan en C16 y C17.

## Dónde está cada archivo

| Archivo | Qué es |
|---|---|
| `infra/docker/seguridad/Dockerfile` | Imagen del contenedor (contexto de construcción: `infra/`) |
| `infra/docker/seguridad/entrypoint.sh` | Arranque: llave del servidor, llaves autorizadas y `sshd` |
| `infra/docker/seguridad/compose.yml` | Prueba local del contenedor |
| `infra/ssh/sshd_config` | Configuración de SSH solo con llaves |
| `infra/.gitattributes` | Finales de línea LF para todo lo de `infra/` |

Las reglas de firewall irán en `infra/firewall/`, el IDS en `infra/ids/` y WireGuard en `infra/wireguard/`, y el `Dockerfile` las copiará desde ahí.

## Requisitos

- Docker Desktop con contenedores Linux (WSL2).
- Cliente OpenSSH de Windows (`ssh -V` en PowerShell).
- Un par de llaves ed25519 **fuera del repositorio**, por ejemplo `$HOME\.ssh\skibidis_c10`.

## Puesta en marcha (PowerShell, desde `infra/docker/seguridad`)

```powershell
# 1. Copiar SOLO la llave pública como authorized_keys (está en .gitignore)
Copy-Item $HOME\.ssh\skibidis_c10.pub .\authorized_keys

# 2. Construir y arrancar
docker compose up -d --build

# 3. Ver la huella del servidor y que sshd arrancó
docker logs seguridad
```

Para autorizar a más personas, cada quien pone su llave **pública** en una línea de `authorized_keys` y se reinicia el contenedor con `docker compose restart`.

## Pruebas (evidencia en `docs/evidencias/c10_pruebas.txt`)

| # | Prueba | Comando | Resultado esperado |
|---|---|---|---|
| 1 | Entrar con la llave | `ssh -i $HOME\.ssh\skibidis_c10 -p 2222 admin_nodo@127.0.0.1 "whoami; hostname"` | `admin_nodo` y `nodo-seguridad` |
| 2 | Contraseña rechazada | `ssh -p 2222 -o PubkeyAuthentication=no -o PreferredAuthentications=password,keyboard-interactive admin_nodo@127.0.0.1` | `Permission denied (publickey)` |
| 3 | root rechazado | `ssh -i $HOME\.ssh\skibidis_c10 -p 2222 root@127.0.0.1` | `Permission denied (publickey)` |
| 4 | Llave no autorizada | `ssh-keygen -t ed25519 -f $env:TEMP\otra` (Enter dos veces, sin frase) y luego `ssh -i $env:TEMP\otra -p 2222 admin_nodo@127.0.0.1` | `Permission denied (publickey)` |
| 5 | Configuración efectiva | `docker exec seguridad sshd -T` | Entre las líneas: `passwordauthentication no`, `permitrootlogin no`, `authenticationmethods publickey`, `maxauthtries 3` |
| 6 | Bitácora de accesos | `docker logs seguridad` | Líneas `Accepted publickey for admin_nodo` y los rechazos de las pruebas 2 a 4 |
| 7 | Puerto solo local | `docker port seguridad` | `22/tcp -> 127.0.0.1:2222` |

La primera vez que te conectes, SSH muestra la huella del servidor: compárala con la que imprime `docker logs seguridad` antes de escribir `yes`.

## Problemas comunes

- `exec /usr/local/bin/entrypoint.sh: no such file or directory`: el archivo quedó con finales de línea de Windows. El `.gitattributes` lo evita; si pasa, vuelve a construir con `docker compose build --no-cache`.
- `ERROR: no hay llaves publicas`: falta `authorized_keys` en esta carpeta.
- `REMOTE HOST IDENTIFICATION HAS CHANGED`: borraste el volumen y el servidor tiene llave nueva. Quita la línea vieja con `ssh-keygen -R "[127.0.0.1]:2222"`.
