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


## 8. Plan B: el sistema fuera de Azure (E3)

Responsable: Andrea (con apoyo de Chris para la web y el proxy). Se usa si los créditos de Azure se agotan, si la VM no responde o si Azure no está disponible el día de la evaluación. La idea: **todo el sistema en una sola computadora del equipo con el mismo `docker-compose.yml`**, sin VPN ni Azure.

### 8.1 Cómo saber si hay que activarlo

Antes de la evaluación (la víspera y otra vez el mismo día), una persona del equipo revisa:

1. **Gasto y créditos.** Portal de Azure, con la cuenta de Chris (titular), en **Cost Management + Billing** (Administración de costos y facturación). Ahí se ve el saldo de créditos de Azure for Students y, en **Cost analysis**, lo gastado. La ruta exacta del portal cambia; si no la encuentras, busca «Cost Management» en la barra de búsqueda de arriba.
2. **Presupuesto.** `presupuesto-proyecto` (USD 100 anual) manda alertas al 25, 50, 75 y 90 % del gasto real. Si llegó la de 90 %, activar el plan B.
3. **La VM.** En el portal, la VM `vm-skibidis-azure` debe estar en **Running**, y debe responder `https://skibidis-plantas.chilecentral.cloudapp.azure.com/api/salud` con `{"estado":"ok"}` (así se comprobó en C12).
4. Si la VM está desasignada para ahorrar crédito, se inicia con `az vm start -g rg-skibidis-proyecto -n vm-skibidis-azure` **solo** el tiempo que dure la prueba (regla de la sección 4).

**Se activa el plan B si:** el saldo no alcanza para el día de la evaluación, la suscripción aparece deshabilitada, la VM no inicia o no responde en 10 minutos, o la red del lugar de la evaluación bloquea Azure.

### 8.2 Qué computadora y qué hace falta

- **La computadora de quien presenta** (o la de Andrea, que ya tiene el laboratorio probado). Windows con Docker Desktop abierto, Git, PowerShell y Python 3.10 o más nuevo (requisitos completos: `README.md` y `docs/despliegue.md`).
- El repositorio clonado en su última versión de `main` y un `.env` propio (**nunca se copia el `.env` de otra persona por un chat**: cada quien crea el suyo o se entrega en persona).
- Con este plan **los tres nodos corren juntos en esa computadora** (`db/lab/`), no en las tres de cada integrante: no se usa VPN, y por eso la API los ve por el nombre de sus contenedores (`pg-norte`, etc.) y no por las IP de la VPN (`10.10.0.x`).

### 8.3 Pasos (desde la carpeta del repositorio, en PowerShell)

1. `git pull` en `main`. **Abre una terminal de PowerShell nueva** (cierra la anterior): si en esa terminal ya cargaste las variables del `.env` (por ejemplo, con las «ayudas» de `docs/evidencias/a12_guion.md`), Docker Compose usa esos valores viejos y no los del archivo. Después: `powershell -ExecutionPolicy Bypass -File db\lab\crear_env.ps1`, que crea el `.env` o, si ya existe, le agrega lo que falta. **Lee lo que imprime:** si dice que una variable «está vacía o con el valor de ejemplo», cámbiala a mano en `.env` (la API no arranca con `JWT_SECRET` de ejemplo y se queda en `Restarting`). No basta con copiar `.env.example` solo cuando no existe `.env`: uno viejo puede no tener `NODO_*_HOST` ni `MONGO_*_HOST`, y el script se los agrega. (`DISPOSITIVO_HMAC_KEY` es opcional: sin ella la API arranca, pero la ruta de lecturas de sensores queda apagada.) Los hosts se quedan como en `.env.example` (`NODO_NORTE_HOST=pg-norte`, `MONGO_NORTE_HOST=mongo-norte`, etc.). Cómo crear cada llave: `docs/despliegue.md`, sección 2.
2. Nodos de datos con los datos de demostración: `powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1 -Datos` (unos 8 minutos la primera vez).
3. La API: `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --build`. Si después cambias algo en el `.env`, hay que recrear el contenedor, porque conserva los valores con los que se creó: `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --force-recreate`.
4. Comprobar: espera a que `docker ps --filter name=plantas-api` diga `(healthy)` (hasta unos 30 segundos; antes de eso `Invoke-RestMethod` responde «The underlying connection was closed») y luego `Invoke-RestMethod http://127.0.0.1:8000/salud`. Si el contenedor dice `Restarting`, mira `docker logs --tail 30 plantas-api` (el contenedor se llama `plantas-api`, no `api`) y la tabla de errores de `docs/despliegue.md`.
5. **La web de Flutter y el proxy HTTPS (Chris): sin probar en el plan B.** La app existe (`app/README.md`) y el proxy con Caddy de C12 está en la sección 10, pero Chris todavía no ha comprobado cómo se sirven fuera de Azure. Hasta que lo anote aquí, el plan B cubre la API y los datos.
6. **La app en un celular:** apuntar la app a la dirección de esta computadora en la red (`ipconfig`, la IPv4 del Wi-Fi) y el puerto 8000. Para que el celular llegue, poner `API_ENLACE=0.0.0.0` en el `.env` y volver a ejecutar el paso 3. **Esto expone la API a toda la red local**: hacerlo solo en una red de confianza, con el perfil de red de Windows en **Privada** y sin abrir el puerto en el router. Al terminar, volver a `127.0.0.1` y repetir el paso 3.
7. Apagar al terminar: los dos comandos `down` de `docs/despliegue.md`, sección 2, paso 6.

### 8.4 Qué cambia respecto a Azure (para decirlo con honestidad)

| Con Azure | Con el plan B |
|---|---|
| Los 3 nodos en 3 computadoras, unidos por VPN | Los 3 nodos en una sola computadora |
| HTTPS con certificado en un nombre DNS público | HTTP en la red local (hasta que exista el proxy de C12) |
| Replicación entre computadoras (latencia de ~155 a ~336 ms) | Replicación local (sin latencia de red real) |
| Cualquiera puede llegar a la API por Internet | Solo quien está en la misma red |

No se pierde ninguna función: la API, la base fragmentada, la replicación y MongoDB son los mismos contenedores. Lo que no se puede demostrar con el plan B es la VPN entre computadoras ni el despliegue en la nube; para eso hay que mostrar las evidencias (`docs/evidencias/c9_ping_3Zonas.txt` y las de A14).

### 8.5 Cómo avisar a los profesores del cambio de dirección

Cuando se active el plan B, **antes** de la evaluación (o al empezar, si pasa ese día), una persona del equipo avisa por el medio que usa cada profesor (correo institucional o el grupo de la materia). El mensaje debe decir, en pocas líneas:

1. Que el sistema se presentará desde un equipo del equipo y no desde Azure, y **por qué** (créditos agotados, VM sin respuesta, etc.).
2. **La dirección nueva** de la API y de la web (si se publicará en la red local, que se necesita estar en la misma red).
3. Qué no podrá verse en vivo (VPN entre computadoras, HTTPS) y **dónde están las evidencias** (carpeta `docs/evidencias/` del repositorio).
4. A quién contactar si algo no abre.

El texto lo escribe y firma quien lo envía; no lleva contraseñas, tokens ni direcciones de las casas del equipo.

### 8.6 Registro de la prueba del plan B

El criterio de E3 pide **probarlo una vez** levantando el sistema fuera de Azure. Lo probó una persona distinta de quien escribió estos pasos, siguiéndolos en orden:

| Dato | Valor |
|---|---|
| Fecha y hora | 2026-12-06, de 13:04 (`git pull`) a 13:22 |
| Quién lo probó y en qué computadora | Alexa, en su computadora (Windows con Docker Desktop), sin Azure ni VPN: los 3 nodos de `db/lab/` y la API en la misma máquina |
| ¿Respondió `/salud`? | Sí, `{"estado":"ok"}`, después de corregir los puntos 1 a 3 de abajo |
| ¿Se pudo iniciar sesión con un usuario de prueba desde la app o con `Invoke-RestMethod`? | Sí, con `Invoke-RestMethod`: `POST /registro` creó la cuenta «Prueba Plan B» (región 1), `POST /sesion` devolvió el token y `GET /yo` devolvió el perfil. No se probó desde la app |
| Tiempo total desde el `git pull` | 18 minutos (incluye los ~8 minutos de `iniciar_lab.ps1 -Datos` y el tiempo de encontrar los problemas de abajo) |
| Pasos que no funcionaron como están escritos | Ver la lista de abajo |

**Lo que no funcionó a la primera:**

1. **Paso 1, un `.env` que ya existía pero estaba viejo.** Como ya había `.env`, no se copió de `.env.example`, pero le faltaban `NODO_*_HOST`, `MONGO_*_HOST` y `DISPOSITIVO_HMAC_KEY`, y `JWT_SECRET` tenía el valor de ejemplo. Con eso la API queda en `Restarting` (`Configuración inválida en JWT_SECRET: sigue con el valor de ejemplo`). **Antes del paso 3 hay que comparar el `.env` propio con `.env.example`**, no solo crearlo si no existe.
2. **Paso 3, cambiar el `.env` después de levantar la API no basta.** El contenedor conserva los valores con los que se creó. Hay que recrearlo: `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --force-recreate`.
3. **Usar una terminal nueva.** Si en esa terminal ya se habían cargado las variables del `.env` (por ejemplo, con las «ayudas» del guion de A12, `docs/evidencias/a12_guion.md`), Docker Compose usa esos valores viejos antes que los del archivo, porque las variables de la terminal tienen prioridad. Se resolvió cerrando la terminal («Kill Terminal») y abriendo otra.
4. **El contenedor se llama `plantas-api`, no `api`.** Para revisar el error: `docker logs --tail 30 plantas-api`.
5. **`/salud` tarda unos 30 segundos en responder** después de levantar la API (estado `health: starting`). Antes de eso, `Invoke-RestMethod` dice «The underlying connection was closed». Hay que esperar y repetir.

**No se probó:** el paso 5 (la web y el proxy HTTPS; el propio paso dice que está sin probar) ni el paso 6 (la app en un celular, que expone la API a la red local).

**Ajuste de los pasos (Andrea, 2026-12-06):** los puntos 1 y 3 quedaron en el paso 1 de la sección 8.3, el punto 2 en el paso 3 y los puntos 4 y 5 en el paso 4. **Los pasos corregidos no se volvieron a probar de principio a fin**: se corrigieron con lo que Alexa encontró y con la tabla de errores de `docs/despliegue.md`.

**Qué falta para dar E3 por probado del todo:**

- Seguir la sección 8.3 corregida una vez más, de preferencia por una persona que no la haya leído.
- Paso 5 (la web de Flutter y el proxy HTTPS fuera de Azure): Chris, o declarar que el plan B cubre la API y los datos.
- Paso 6 (la app en un celular): probarlo o declararlo sin probar.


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


## 11. Si la VPN no conecta: síntoma, diagnóstico y solución (E1)

Esta sección se escribió a partir de lo que ya consta en este documento, en `infra/wireguard/README.md`, en `infra/firewall/` y en las evidencias de `docs/evidencias/` (C9, C11). La columna «Respaldo» dice de dónde sale cada fila. Lo marcado **no probado** es una causa que se deduce de la configuración, pero nadie la ha provocado todavía a propósito; no se presenta como comprobada.

### 11.1 Cómo se ve la VPN cuando está bien

En un nodo: `docker exec seguridad wg show wg0` debe mostrar al centro como peer, con `endpoint` hacia la VM, `allowed ips: 10.10.0.0/24`, `latest handshake` de hace menos de un par de minutos y `persistent keepalive: every 25 seconds`. Un ping al centro (`10.10.0.1`) responde con `ttl=64` y uno a otro nodo con `ttl=63` (un salto por el centro). Ejemplo real: `docs/evidencias/c9_ping_3Zonas.txt`.

### 11.2 Tabla de fallas

| Síntoma | Causas probables | Cómo diagnosticar | Qué hacer | Respaldo |
|---|---|---|---|---|
| `wg show` no muestra `latest handshake` (o es de hace más de unos minutos) y el ping a `10.10.0.1` no responde | La VM está **desasignada** (apagada desde el portal o con `az vm deallocate`) | `az vm get-instance-view -g rg-skibidis-proyecto -n vm-skibidis-azure --query "instanceView.statuses[1].displayStatus"` debe decir `VM running` | `az vm start -g rg-skibidis-proyecto -n vm-skibidis-azure` y esperar un minuto | Sección 7 (regla de desasignar). **No probado** como falla de VPN |
| Igual que arriba, con la VM encendida | El contenedor `vpn-centro` no está arriba, o el módulo `wireguard` no cargó | En la VM: `sudo docker ps` (debe verse `vpn-centro` en `Up`) y `lsmod \| grep wireguard` | `sudo docker compose up -d` en `infra/wireguard/azure`; `vpn-centro` tiene `restart: unless-stopped` y el módulo se carga al arrancar (`/etc/modules-load.d/wireguard.conf`) | Sección 6, «Operación». **No probado** |
| Igual, desde una red de casa, pero otros nodos sí conectan | La red de esa casa bloquea UDP saliente al 51820 | Desde ese nodo, `nmap -sU -p 51820 skibidis-plantas.chilecentral.cloudapp.azure.com` (desde afuera de la VPN el puerto sale `open\|filtered`: WireGuard no responde sin llave) y comparar con otra red | Probar con otra red (por ejemplo el celular como punto de acceso); el NSG ya permite 51820/udp de cualquier origen (`permitir-wireguard`, prioridad 1020) | Sección 7 (NSG) y sección 9 (escaneo de la VM). **No probado** desde una red que bloquee |
| `wg show` sin handshake y la VM y el contenedor están bien | El `Endpoint` o la llave pública del centro quedaron mal copiados en el `wg0.conf` del nodo | Comparar `Endpoint` con `skibidis-plantas.chilecentral.cloudapp.azure.com:51820` y la llave pública con la de la sección 6 | Corregir `wg0.conf` y `docker restart seguridad` y después `docker restart pg-nodo` (PostgreSQL comparte la red de `seguridad` con `network_mode: container:seguridad`; el segundo reinicio es una precaución **no probada**) | Sección 6. **No probado** |
| Hay handshake con el centro, pero el ping a otro nodo no responde | El nodo destino está apagado o sin handshake; o falta su `[Peer]` con `AllowedIPs = 10.10.0.x/32` en el centro; o el centro perdió `ip_forward` | En la VM: `sudo docker exec vpn-centro wg show` (¿aparece el peer del destino con handshake?); `sudo docker exec vpn-centro sysctl net.ipv4.ip_forward` debe dar `1`; `sudo docker exec vpn-centro nft list ruleset` (los contadores de bloqueo) | Encender el nodo destino; revisar el bloque `[Peer]` en `/etc/skibidis/wg0.conf` y reiniciar `vpn-centro`; el reenvío permitido entre nodos es ping, 5432, 27017 y 22 | Sección 6 (AllowedIPs, `ip_forward`) y sección 9 (ACL de reenvío). **No probado** |
| `Connection refused` o `filtered` al 5432 o al 27017 de otro nodo | Quien consulta **no está dentro de la VPN**: el firewall de cada nodo solo deja entrar a esos puertos por `wg0` | `docker exec seguridad wg show wg0` en quien consulta; el escaneo desde fuera de la VPN da `5432` y `27017` en `filtered` | Conectar primero el nodo a la VPN; no abrir el puerto en el firewall | Sección 9. **Comprobado** desde fuera de la VPN: `docs/evidencias/c11_escaneos_nodo.txt` y `c11_centro.txt` |
| El túnel funciona un rato y luego se cae sin que nadie lo toque | El router de la casa cierra el hueco de UDP por inactividad; falta `PersistentKeepalive = 25` | `wg show` debe decir `persistent keepalive: every 25 seconds` | Poner `PersistentKeepalive = 25` en el `[Peer]` del nodo y `docker restart seguridad` y después `docker restart pg-nodo` (PostgreSQL comparte la red de `seguridad` con `network_mode: container:seguridad`; el segundo reinicio es una precaución **no probada**) | Sección 6 y `docs/evidencias/c9_ping_3Zonas.txt` (con keepalive el handshake se renueva). **No probado** sin keepalive |
| `docker compose up` en `infra/docker/seguridad` no encuentra `wg0.conf` o `seguridad` arranca sin túnel | No se definió `WG_CONF` y el compose busca `./wg0.conf` | `echo $env:WG_CONF` en PowerShell | `$env:WG_CONF = "$HOME\.wireguard\wg0.conf"` y volver a levantar | `infra/docker/seguridad/compose.yml` y sección 6. **No probado** |
| No puedes entrar por SSH a la VM | El NSG solo deja el 22/tcp a la IP del administrador (/32) y esa IP cambió | Probar desde otra red; `nmap -p 22` da `filtered` desde una IP no autorizada | Quien administre actualiza la regla `default-allow-ssh` con su IP actual | Sección 7 (NSG). Desde una IP no autorizada se espera `filtered` (sección 9) |

### 11.3 Prueba de una falla provocada a propósito (PENDIENTE, la hace Chris o Andrea en su propio nodo)

El criterio de E1 pide provocar **al menos un fallo a propósito** y comprobar que el diagnóstico y la solución de la tabla funcionan. Nadie lo ha hecho todavía; no se llena con suposiciones.

**Qué se provoca:** se baja la interfaz `wg0` del contenedor `seguridad` de un nodo, que corresponde a la fila «`wg show` sin handshake y el ping al centro no responde». **Se recupera sin reiniciar el contenedor**, porque `docker restart seguridad` cambia la red que comparte `pg-nodo` (`db/nodo/compose.yml`, `network_mode: container:seguridad`) y podría dejar a PostgreSQL sin red; por eso se usa `wg-quick down` y `wg-quick up` dentro del contenedor, con el mismo `wg0.conf` con el que arrancó. Esto último **no se ha probado**: si algo no funciona como aquí se escribe, esa es la anotación más valiosa.

**Antes de empezar:** avisar al equipo y hacerlo en un momento en que nadie esté corriendo A12, A19 ni pruebas de replicación, porque mientras `wg0` está caída el nodo no recibe ni manda tráfico por la VPN (la réplica se pone al día sola al volver; mantener la falla en menos de un minuto). No se toca el firewall ni la VM.

**Comandos** (PowerShell, desde `infra\docker\seguridad`, el mismo estilo que `docs/evidencias/c9_ping_3Zonas.txt`):

```powershell
Start-Transcript -Path ..\..\..\docs\evidencias\e1_falla_provocada.txt
Get-Date
# 0. Antes: debe haber handshake reciente y ping al centro
docker exec seguridad sh -c "ping -c 3 -W 2 10.10.0.1"
docker exec seguridad wg show wg0
# 1. Provocar la falla
Get-Date
docker exec seguridad wg-quick down wg0
docker exec seguridad sh -c "ping -c 3 -W 2 10.10.0.1"
docker exec seguridad ip -brief address show wg0
docker exec seguridad wg show
# 2. Diagnosticar y recuperar (lo que dice la tabla 11.2)
Get-Date
docker exec seguridad wg-quick up wg0
Start-Sleep -Seconds 5
docker exec seguridad sh -c "ping -c 3 -W 2 10.10.0.1"
docker exec seguridad wg show wg0
Get-Date
Stop-Transcript
```

Opcional, si quien lo hace tiene SSH a la VM: durante el paso 1, `sudo docker exec vpn-centro wg show` para ver que el centro ya no renueva el handshake de ese nodo.

Al terminar, hacer `git add docs/evidencias/e1_falla_provocada.txt` y revisar que el archivo no tenga llaves (`wg show` solo imprime llaves públicas). Se anota aquí:

| Dato | Valor |
|---|---|
| Fecha y hora | PENDIENTE |
| Quién lo hizo y en qué nodo | PENDIENTE |
| Qué se provocó, con el comando exacto | PENDIENTE |
| Qué se vio (ping, `wg show`, handshake) | PENDIENTE |
| Qué se hizo para recuperarlo y cuánto tardó | PENDIENTE |
| ¿`pg-nodo` siguió sano al terminar? (`docker ps` y `docker exec pg-nodo pg_isready`) | PENDIENTE |
| Evidencia (archivo en `docs/evidencias/`) | PENDIENTE |
