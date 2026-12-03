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

6. Pendiente
C9: VPN en estrella y tabla de direcciones IP de la VPN.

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
