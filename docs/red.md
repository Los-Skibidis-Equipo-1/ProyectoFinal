Red e infraestructura en Azure

Responsable de infraestructura: Christopher Orlando Jáuregui Rangel (chrisorJR09). Este documento no contiene secretos: sin ids de suscripción o de inquilino, sin llaves, sin contraseñas y sin direcciones de las casas del equipo.

1. Esquema general
Tres nodos de datos (Norte, Centro y Sur), uno en la computadora de cada integrante, en contenedores Docker.
Un nodo remoto en Azure (VM Linux con Docker, C21) con la API, el proxy HTTPS, la web de Flutter y el centro de la VPN.
VPN WireGuard en estrella con Azure al centro (C9). Las computadoras se conectan hacia Azure, así que no se abre ningún puerto en las casas.
Plan B si Azure no está disponible: el mismo docker-compose.yml en un solo equipo (E3).
2. Cuenta de Azure (F7)
Dato	Valor
Tipo de suscripción	Azure for Students (USD 100 de crédito por 12 meses, sin tarjeta)
Titular	Christopher Jáuregui
Fecha de activación	2026-12-01
Región	Mexico Central 
Grupo de recursos	rg-skibidis-proyecto

Si los créditos se agotan, la suscripción se deshabilita y se pierde el acceso a la VM. Por eso existen el presupuesto y las reglas de uso de la sección 4.

3. Presupuesto y alertas
Dato	Valor
Nombre	presupuesto-proyecto
Ámbito	Suscripción Azure for Students
Monto y período	USD 100, anual
Alertas sobre costo real	25 %, 50 %, 75 % y 90 %
Alerta sobre costo previsto	100 %
Destinatarios	Los tres integrantes
4. Reglas de uso para cuidar el crédito
La VM se detiene y desasigna desde el portal cuando no se usa. Solo "apagar" desde Linux sigue cobrando el cómputo.
La VM tiene apagado automático diario configurado (se define en C21).
No se crean recursos fuera de rg-skibidis-proyecto.
Antes de crear un recurso nuevo se revisa su costo con la calculadora de precios de Azure y se avisa al equipo.
Las pruebas de penetración se hacen solo contra recursos del equipo y sin denegación de servicio, según las reglas de Microsoft.
5. Accesos (privilegio mínimo)
Persona	Rol	Ámbito	Para qué
Christopher Jáuregui	Propietario	Suscripción	Titular; administra accesos y presupuesto
Andrea Pérez	Colaborador	rg-skibidis-proyecto	Desplegar y administrar la API
Alexa Sánchez	Colaborador	rg-skibidis-proyecto	Conectar los nodos de datos y monitorear

El rol Colaborador permite crear y administrar recursos dentro del grupo, pero no asignar permisos ni administrar la suscripción.

6. VPN WireGuard en estrella (C9)
La VM de Azure es el centro de la estrella. Cada nodo (laptop) se conecta hacia ella por el puerto UDP 51820, así que no se abre ningún puerto en las casas del equipo. El tráfico entre dos nodos pasa por el centro.
Direcciones de la VPN (10.10.0.0/24)
Equipo	Responsable	IP en la VPN	Dónde corre WireGuard	AllowedIPs en el centro
Centro de la estrella (VM de Azure)	Chris	10.10.0.1	Contenedor vpn-centro (infra/docker/wireguard)	—
Nodo Norte	Andrea	10.10.0.2	Contenedor seguridad del nodo	10.10.0.2/32
Nodo Centro	Chris	10.10.0.3	Contenedor seguridad del nodo	10.10.0.3/32
Nodo Sur	Alexa	10.10.0.4	Contenedor seguridad del nodo	10.10.0.4/32

Los nodos usan AllowedIPs = 10.10.0.0/24 hacia el centro, así que todo el rango de la VPN viaja por Azure.
El centro tiene net.ipv4.ip_forward=1 para reenviar paquetes entre nodos. Por eso un ping de nodo a nodo llega con ttl=63 (un salto) y uno al centro con ttl=64.
Los nodos mantienen el túnel abierto con PersistentKeepalive = 25 a través del router de cada casa.
Endpoint de los nodos: skibidis-plantas.chilecentral.cloudapp.azure.com:51820.
Llave pública del centro: ydo/OZo8VXu5wMH+uOl7tI1+G8Fccb00aYUaeFkP7mw=.
Llaves
Cada equipo genera su par de llaves en su propia máquina y la privada nunca sale de ahí: en las laptops en $HOME\.wireguard\, en la VM en /etc/skibidis/ (permisos 700 y 600).
Solo se intercambian las llaves públicas. Ninguna llave privada está en el repositorio, en un chat ni en un archivo de evidencia (wg show imprime private key: (hidden)).
.gitignore y .dockerignore excluyen wg0.conf y privada.
Para quitar a un nodo de la VPN basta con borrar su bloque [Peer] en /etc/skibidis/wg0.conf y reiniciar vpn-centro.

Latencia medida (ping, 2026-12-02)
Desde → hacia	Tiempo de ida y vuelta aproximado
Centro → Azure	~155 ms
Sur → Azure	~180 ms
Sur → Centro (pasando por Azure)	~336 ms
Norte → Azure	(completar con c9_ping_3Zonas.txt)

Entre dos nodos el tráfico va a Chile y regresa, así que tarda más o menos el doble que hacia Azure. Es un dato para la réplica (A10) y para la escritura síncrona del directorio (D-01).

Operación
En la VM, el módulo wireguard se carga al arrancar (/etc/modules-load.d/wireguard.conf) y vpn-centro se levanta solo (restart: unless-stopped).
En cada nodo: $env:WG_CONF = "$HOME\.wireguard\wg0.conf" y docker compose up -d en infra/docker/seguridad. Para reiniciarlo sin perder la VPN: docker restart seguridad.
Pasos completos para cada integrante: infra/wireguard/README.md.
Evidencia: docs/evidencias/c9_ping_3Zonas.txt (ping de cada nodo a las cuatro IP y wg show).


7. VM de Azure (C21)
Dato	Valor
Nombre	vm-skibidis-azure
Región	Chile Central
Tamaño	Standard_B2ats_v2 (2 vCPU, 1 GiB de RAM, AMD x64) más 2 GiB de swap
Sistema	Ubuntu Server 24.04 LTS, disco SSD estándar de 30 GB
IP pública	Estática (SKU Standard). No se escribe en el repositorio
| Nombre DNS | `skibidis-plantas.chilecentral.cloudapp.azure.com` (para el certificado TLS y la configuración de la app) |
Administración	SSH solo con llave, usuario admin_azure (ver C10, infra/ssh/10-skibidis-azure.conf)
Contenedores	Docker Engine y Docker Compose desde el repositorio oficial de Docker
Actualizaciones	unattended-upgrades activo (parches de seguridad automáticos)
Huella SSH del servidor	SHA256:fSiIUf7jcEWpHkKqastAsoqtpxZ4qe/kulKiQaDFbbY (ED25519)

Cómo se creó y preparó: infra/azure/crear_vm.sh (Cloud Shell) e infra/azure/preparar_vm.sh (dentro de la VM).

Por qué Chile Central

La suscripción Azure for Students solo permite desplegar en brazilsouth, westus, norwayeast, belgiumcentral y chilecentral (política Allowed resource deployment regions; Mexico Central no está permitida). El 2026-12-01, West US y Brazil South no tenían capacidad para los tamaños B pequeños (SkuNotAvailable), y Noruega y Bélgica están en Europa. Chile Central fue la opción disponible más cercana. La latencia hacia los nodos del equipo se mide en C9 y A10.

Firewall de Azure (NSG vm-skibidis-azureNSG)
Regla	Prioridad	Puerto	Protocolo	Origen	Para qué
default-allow-ssh	1000	22	TCP	IP del administrador (/32)	Administración por SSH
permitir-https	1010	443	TCP	Cualquiera	API y web por HTTPS
permitir-wireguard	1020	51820	UDP	Cualquiera	Centro de la VPN (C9)
DenyAllInBound (por defecto)	65500	Todos	Todos	Cualquiera	Todo lo demás se bloquea

Si cambia la IP de quien administra, se actualiza la regla default-allow-ssh. Cuando exista la VPN (C9), el SSH de los demás integrantes entrará por el túnel y no se abrirá el puerto 22 a internet.

Apagado automático: no disponible

No se pudo configurar en esta suscripción (2026-12-01): sin región se intenta crear en la del grupo (Mexico Central, no permitida); en Chile Central el servicio de horarios (Microsoft.DevTestLab/schedules) no existe, y en otra región Azure responde que el horario debe estar en la región de la VM.

Regla del equipo: quien termine de usar la VM la desasigna desde Cloud Shell. Las alertas de presupuesto son el respaldo.

az vm deallocate -g rg-skibidis-proyecto -n vm-skibidis-azure   # apagar sin cobrar cómputo
az vm start      -g rg-skibidis-proyecto -n vm-skibidis-azure 


9. Firewall, NAT y ACL (C11)

Tres capas, de afuera hacia adentro. Si una falla, la siguiente sigue protegiendo:

Capa	Dónde	Qué hace	Evidencia
ACL de la nube	NSG de Azure (vm-skibidis-azureNSG)	Solo deja entrar 22/tcp desde la IP del administrador, 443/tcp y 51820/udp; lo demás lo descarta DenyAllInBound	docs/evidencias/c21_nsg.png
NAT	Docker en la VM y en cada nodo	Solo se publica lo necesario: en la VM, 51820/udp hacia vpn-centro (DNAT udp dpt:51820 to:172.18.0.2:51820); en los nodos, SSH solo en 127.0.0.1:2222. PostgreSQL no se publica en ningún equipo	docs/evidencias/c11_centro.txt
Firewall	nftables dentro de seguridad (cada nodo) y de vpn-centro (Azure)	Bloqueo por omisión (policy drop); solo se permite lo listado abajo. Se carga al arrancar el contenedor, antes de la VPN y de SSH	docs/evidencias/c11_escaneos_nodo.txt, c11_centro.txt

Reglas en infra/firewall/nodo.nft y infra/firewall/centro.nft; explicación y cómo cambiar una regla en infra/firewall/README.md.

Qué se permite
Contenedor	Entra	Desde
seguridad (nodo; pg-nodo comparte su red)	22/tcp	VPN (wg0) o SSH local (eth0, 127.0.0.1:2222)
	5432/tcp (PostgreSQL), 27017/tcp (MongoDB)	Solo VPN (wg0, 10.10.0.0/24)
	ping	Solo VPN
vpn-centro (Azure)	51820/udp	eth0 (lo que entra por el NAT de Docker)
	ping	VPN
vpn-centro, reenvío entre nodos (ACL)	ping, 5432, 27017 y 22	De un nodo a otro, dentro de 10.10.0.0/24

Todo lo demás se cuenta y se bloquea. Los contadores (counter ... comment "bloqueado ...") son la bitácora del firewall: docker exec seguridad nft list ruleset o sudo docker exec vpn-centro nft list ruleset.

La salida no se filtra: el nodo necesita salir hacia Azure, hacia los otros nodos y para actualizarse.

Resultados de los escaneos (nmap, 2026-12-03)

Nodo Centro, desde fuera de la VPN (otra máquina de la red de Docker, sin VPN):

Puerto	Estado
22/tcp	open
5432/tcp (PostgreSQL)	filtered
27017/tcp (MongoDB)	filtered

El contador de bloqueos subió a 4 paquetes, que son los intentos del escaneo.

Nodo Centro, desde dentro de la VPN (desde el nodo Sur): (completar con c11_escaneo_desde_sur.txt; se espera 5432 open).

VM de Azure, desde internet (fuera de la VPN):

Puerto	Estado	Motivo
22/tcp	open	Permitido solo para la IP del administrador; desde cualquier otra IP se ve filtered
51820/udp	open|filtered	WireGuard no responde a quien no tiene una llave válida
443/tcp	filtered	El NSG lo permite, pero todavía no hay proxy escuchando
80, 3389, 5432, 8000, 27017/tcp	filtered	Bloqueados por el NSG
Administrar la base sin abrir el puerto
powershell
docker exec -it pg-nodo psql -U postgres

docker exec no pasa por la red, así que el 5432 sigue cerrado para todo lo que no venga de la VPN.

## 10. HTTPS: proxy inverso y certificado (C12)

La única entrada pública al sistema es `https://skibidis-plantas.chilecentral.cloudapp.azure.com`. Un proxy inverso (Caddy) recibe el tráfico en el 443, presenta un certificado válido para ese nombre y le pasa las peticiones a la API.

```mermaid
flowchart LR
    U["App / navegador"] -- "HTTPS 443" --> NSG["NSG de Azure"]
    NSG --> FW["nftables de vpn-centro"]
    subgraph VM["VM de Azure (red compartida de vpn-centro)"]
        FW --> C["Caddy :443<br/>certificado Let's Encrypt"]
        C -- "/api/* → 127.0.0.1:8000" --> A["API (FastAPI/Uvicorn)"]
        A -- "VPN wg0" --> N["PostgreSQL de los nodos<br/>10.10.0.2 / .3 / .4"]
    end
```

### Cómo está armado

| Pieza | Dónde | Detalle |
|---|---|---|
| Proxy | Contenedor `proxy-https` (imagen oficial `caddy:2`), configuración en `infra/caddy/Caddyfile` | Comparte la red de `vpn-centro`; escucha en 443 |
| API | Contenedor `api` (`api/Dockerfile`, `python:3.12-slim`) | Comparte la red de `vpn-centro`; escucha **solo** en `127.0.0.1:8000`, corre sin root |
| Rutas | Caddy | `https://<dominio>/api/...` va a la API (Caddy quita el `/api`; Uvicorn usa `--root-path /api`). Lo demás queda para la web de Flutter (C15) |
| Secretos | `/etc/skibidis/api.env` y `/etc/skibidis/proxy.env` en la VM (permisos 600) | Plantillas sin valores en `infra/wireguard/azure/*.env.ejemplo` |
| Firewall | `infra/firewall/centro.nft` | Nueva regla: `tcp dport 443 accept` |
| Compose | `infra/wireguard/azure/compose.yml` | `vpn-centro`, `api` y `proxy-https`; solo se publican 443/tcp y 51820/udp |

### Certificado

- **Nombre:** `skibidis-plantas.chilecentral.cloudapp.azure.com` (el DNS que Azure da a la IP pública de la VM).
- **Emisor:** Let's Encrypt. Vigencia de 90 días; Caddy lo renueva solo unos 30 días antes de vencer.
- **Validación sin abrir el 80:** Let's Encrypt intentó primero el desafío `http-01` por el puerto 80 y falló (el NSG lo bloquea); Caddy lo completó por el 443 con el desafío `tls-alpn-01`.
- **Respaldo:** si Let's Encrypt rechazara la emisión (por ejemplo, por el límite de certificados del dominio compartido `cloudapp.azure.com`), Caddy intenta con ZeroSSL.
- Los clientes (Android, Windows y navegadores) confían en este emisor sin configurar nada; la app no necesita excepciones.

### Qué se comprobó (2026-12-04, `docs/evidencias/c12_https.txt`)

| Prueba | Resultado |
|---|---|
| `https://<dominio>/` sin ignorar errores de certificado | `200`, con TLS 1.3 y HTTP/2 |
| Certificado | `CN = skibidis-plantas.chilecentral.cloudapp.azure.com`, emisor Let's Encrypt, vigente |
| `http://<dominio>/` (puerto 80) | Sin conexión (bloqueado por el NSG) |
| HTTP sin cifrar al 443 | `Client sent an HTTP request to an HTTPS server.` (400) |
| `https://<dominio>/api/salud` | `{"estado":"ok"}`, `200` |
| Bitácora de la API | Registra cada petición con la IP real del cliente (`--proxy-headers`) |

Cabeceras que agrega Caddy a todas las respuestas: `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy: no-referrer`.

### Observación de seguridad

Segundos después de emitirse el certificado llegaron visitas de IPs desconocidas de otros países. Todos los certificados públicos se registran en listas abiertas (*Certificate Transparency*) y hay programas que visitan cada dominio nuevo. Por eso solo se exponen el 443 y el 51820, y la API solo es alcanzable a través de Caddy.

### Operación

```bash
# En la VM, desde ~/ProyectoFinal/infra/wireguard/azure
sudo docker compose up -d --build          # levantar o actualizar todo
sudo docker compose up -d --build api      # solo la API (por ejemplo, tras cambios de Andrea)
sudo docker logs --tail 30 api             # bitácora de la API
sudo docker logs --tail 30 proxy-https     # bitácora de Caddy y del certificado
```

Recrear `vpn-centro` corta la VPN unos segundos para los tres nodos.

**Cierre de C12: la app valida el certificado sin excepciones.**
- La app de Flutter (C13) se conecta a `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api` con el cliente `http` estándar, que valida el certificado con las autoridades del sistema. El código no tiene `badCertificateCallback` ni `HttpOverrides`.
- Se probó contra la API real en Windows (`c13_lista_api_windows.png`) y en Android (C14).
- El certificado es de Let's Encrypt para el nombre público de la VM: el CN y el SAN coinciden. Caddy lo renueva automáticamente.
- HTTP plano no responde: el NSG no abre el 80 y Caddy solo escucha en 443, así que no hay ningún servicio sin cifrar.
- Evidencia: `docs/evidencias/c12_app_valida_certificado.txt`.