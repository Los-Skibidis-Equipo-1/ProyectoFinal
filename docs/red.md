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
C21: crear la VM, su NSG (solo 443/tcp, el puerto UDP de WireGuard y SSH restringido) y el apagado automático.
C10 (parte Azure): SSH solo con llaves en la VM, sin contraseña ni root.
C9: VPN en estrella y tabla de direcciones IP de la VPN.