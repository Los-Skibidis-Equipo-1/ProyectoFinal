# T4 · Guion de la demostración

Estado: **BORRADOR para que el equipo lo ensaye y lo ajuste.** Los tiempos son una propuesta de 20 minutos en total; hay que cambiarlos al tiempo que den los profesores y repartir los bloques entre las tres personas. Todo lo que se dice sale de este repositorio; cada cifra tiene su archivo. Lo que no se probó se dice como no probado.

Quién presenta qué (propuesta, cada quien su componente): **Alexa** bloques 3 y 4 (datos y falla en vivo), **Andrea** bloques 5 y 6 (API y seguridad), **Chris** bloques 2 y 7 (infraestructura y app). El bloque 1 y el cierre, entre los tres.

## 0. Antes de empezar (lista de comprobación, 15 minutos antes)

| Qué | Cómo se comprueba | Si falla |
|---|---|---|
| Docker Desktop abierto | `docker ps` responde | Abrirlo y esperar |
| `.env` completo, sin valores de ejemplo | `Select-String -Path .env -Pattern '^[A-Z_]+=cambiar_'` no devuelve nada | `db\lab\crear_env.ps1` y cambiar a mano lo que avise (`docs/despliegue.md`) |
| Laboratorio de 3 nodos recién instalado | `powershell -ExecutionPolicy Bypass -File db\lab\iniciar_lab.ps1` termina sin `ERROR` (A9 y A11 en OK) | Leer el mensaje: dice qué falta |
| API del laboratorio arriba | `docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml up -d --build`, esperar `(healthy)` y `Invoke-RestMethod http://127.0.0.1:8000/salud` da `ok` | `docker logs plantas-api --tail 40` |
| VM de Azure encendida | `az vm get-instance-view -g rg-skibidis-proyecto -n vm-skibidis-azure --query "instanceView.statuses[1].displayStatus"` dice `VM running`, y `https://skibidis-plantas.chilecentral.cloudapp.azure.com/` abre | `az vm start -g rg-skibidis-proyecto -n vm-skibidis-azure` |
| VPN con los 3 nodos | `docker exec seguridad wg show wg0` con handshake reciente (solo si se va a mostrar la VPN real) | `docs/red.md`, sección 11 |
| Cuenta de prueba creada en la web y en la app | Iniciar sesión en cada plataforma | Registrar una cuenta nueva con datos inventados |

## 1. Qué es el sistema (1,5 min, los tres)

- Sistema casero de registro y cuidado de plantas, con sensores opcionales, de alcance nacional. Es el proyecto integrador de las cuatro materias.
- Tres tipos de datos y tres lugares: **PostgreSQL por región** (usuarios, plantas, cuidados, alertas), **MongoDB por región** (lecturas de sensores) y una **API en Python** entre ellos y la app.
- Una sola base de código de Flutter en **tres plataformas**: Android, Windows y web.
- Cada quien defiende su componente: Alexa los datos y los nodos, Andrea la API y la seguridad de la aplicación, Chris la app y la infraestructura.

## 2. Arquitectura (2 min, Chris)

- Tres nodos de datos (Norte, Centro, Sur), uno en la computadora de cada integrante, en contenedores. Un nodo remoto en **Azure** (VM `vm-skibidis-azure`, región Chile Central) con la API, el proxy HTTPS (Caddy), la web y el centro de la VPN (`docs/red.md`, secciones 1, 6 y 7).
- **VPN WireGuard en estrella** con Azure al centro: las computadoras se conectan hacia Azure y no se abre ningún puerto en las casas (`docs/red.md`, sección 6). Latencia medida (2026-12-02): ~155 ms de Centro a Azure y ~336 ms de Sur a Centro pasando por Azure.
- Tres capas de firewall: NSG de Azure, NAT de Docker y nftables dentro de cada contenedor de seguridad (`docs/red.md`, sección 9).
- **Plan B** si Azure no está disponible: el mismo `docker-compose.yml` en un solo equipo (`docs/red.md`, sección 8).

## 3. Cómo se reparten y se replican los datos (2,5 min, Alexa)

- Tablas fragmentadas por región con `PARTITION BY LIST (region_id)` y tablas globales replicadas en los 3 nodos. Réplica en anillo Norte → Centro → Sur → Norte y quórum de 2 de 3 (`docs/registro-decisiones.md`, D-01).
- El correo no se guarda en claro en el catálogo global: el directorio guarda un HMAC-SHA256 y la región (`D-01`; `docs/datos/requerimientos.md`).
- La falla es **manual con script** (`db/failover/promover.sh`) y no automática, y se explica por qué (D-01 §3: equipos en casa, Wi-Fi y VPN por Azure; una elección automática mal calibrada promueve por cortes falsos).

## 4. Prueba de falla en vivo (5 min, Alexa)

Seguir `docs/evidencias/a12_guion.md`, paso por paso, y explicar cada uno. Resumen de lo que se muestra:

1. **Pérdida de nodo.** Se apaga Centro (`docker stop pg-centro`); `promover.sh centro` pide el quórum y Sur pasa a atender la región 2; Sur ya escribe esa región; Centro regresa y `reincorporar.sh` lo deja como copia con lo escrito durante la caída.
2. **Partición de red.** Se aísla Centro sin apagarlo (`docker network disconnect plantas-lab pg-centro`). Si el tercer nodo todavía lo ve, `promover.sh` **se niega**; cuando ya no lo ve, promueve. Lo que se escribió en el nodo aislado se descarta al reincorporarlo: no hubo dos primarios.
3. **Tiempos medidos** en el ensayo (`docs/evidencias/a19_ensayos.md`, dos corridas seguidas sin errores, 2,8 y 2,9 min): promoción por pérdida de nodo 29 s; reincorporación 3 s; promoción durante la partición entre 25 y 33 s. La región caída vuelve a aceptar escrituras en menos de 35 s.
4. **Lo que se pierde** y se dice: lo que el nodo caído confirmó y no alcanzó a replicar (replicación asíncrona; D-01 §8, RPO > 0). El directorio de correos no, porque es síncrono (`ANY 1`).

**Si algo se traba:** correr `powershell -ExecutionPolicy Bypass -File db\lab\ensayo_a12.ps1` (unos 3 minutos) y mostrar que termina en «ENSAYO DE A12 COMPLETO»; las evidencias de los ensayos están en `docs/evidencias/a19_ensayo_1.txt` y `a19_ensayo_2.txt`.

## 5. La API y la seguridad de la aplicación (4 min, Andrea)

- **API en FastAPI** con 16 rutas y 18 operaciones (`docs/openapi.json`, que se genera desde el código). Capas: dominio, seguridad, datos, análisis, servicios y web (`docs/arquitectura/solid.md`). Consultas parametrizadas (DB-API 2.0), pymongo y pandas.
- **Contraseñas con scrypt** (N=2^15, r=8, p=1) y **sesiones con JWT** (HS256, 7 días de vigencia, **no se revocan**: es un límite conocido). Límite de intentos: 5 por 300 s, **en memoria** (se reinicia al reiniciar la API).
- **Notas de cuidado cifradas con AES-256-GCM** y **respaldo firmado con Ed25519** (`docs/registro-decisiones.md`, D-06 y `docs/seguridad/criptografia.md`).
- **Cuentas de base con privilegio mínimo** (`db/06_roles.sql`): la API no puede borrar tablas ni tocar la auditoría; las gráficas solo leen vistas enmascaradas.
- **Aviso de privacidad y baja de cuenta** (`docs/seguridad/aviso-de-privacidad.md`; D-07: bloqueo de 30 días y borrado en cascada; **la implementación es trabajo posterior**, no está en esta entrega).
- **Hackeo ético** (`docs/seguridad/informe-hackeo-etico.md`): ronda 1 con revisión de código, y ronda 2 en el laboratorio con nmap y ZAP (0 fallas y 1 aviso, F-02, ya corregido). **No se hizo** la ronda contra la VM de Azure, ni repetir ZAP con la corrección, ni la prueba de IDOR con dos cuentas; el informe lo dice.

## 6. Calidad y proceso (1,5 min, Andrea)

- Integración continua en cada cambio: `ruff`, `bandit`, `pip-audit`, pruebas con cobertura mínima de 60 % que **hace fallar el CI** si baja (`docs/evidencias/b17_cobertura_falla.md`), `flutter analyze` y `flutter test`.
- En `main`: 2935 pruebas de Python pasadas y 92 saltadas por diseño (necesitan las bases reales); en B17 el CI dio 99,68 % de cobertura (`docs/informe/python.md`).
- Bitácora de IA, registro de decisiones (D-01 a D-14) y revisión cruzada: todo cambio entra por un pull request aprobado por otra persona.

## 7. La app y la infraestructura de seguridad (3 min, Chris)

- **App en las tres plataformas** desde una sola base de código: web en `https://skibidis-plantas.chilecentral.cloudapp.azure.com/`, APK firmado con la llave del equipo y zip de Windows, en la Release v1.0.0 (`docs/distribucion-app.md`). Mostrar: iniciar sesión, lista de plantas, detalle, registrar un riego, **qué pasa sin red** (aviso y datos guardados) y el escaneo de etiqueta con su alternativa sin cámara (`docs/pruebas-plataformas.md`).
- **Hardening con Lynis** en la VM: índice de 70 a 80 sobre 100 (`docs/hardening-ids.md`, `docs/evidencias/c17_lynis_*.txt`), IDS Suricata con alerta de un escaneo hecho a propósito (`c17_ids_alertas.txt`), fail2ban para SSH y para `POST /sesion` con 401 (`c16_*`) y contenedor con `cap_drop: ALL`.
- **HTTPS** con certificado de Let's Encrypt y la app que valida el certificado (`docs/evidencias/c12_*`).

## 8. Cierre (30 s, los tres)

Qué quedó hecho, qué quedó declarado como no hecho (ronda de Azure, IDOR, baja de cuenta sin implementar, C20 de notificaciones) y dónde está cada evidencia.

## 9. Preguntas que conviene tener ensayadas

| Pregunta probable | Dónde está la respuesta |
|---|---|
| ¿Por qué fragmentar por región y no por usuario? | D-01 §1 a §4 |
| ¿Qué pasa si cae el nodo que escribe las tablas globales? | D-01 §10 |
| ¿Por qué el failover es manual? | D-01 §3 |
| ¿Qué evita tener dos primarios? | `a12_guion.md`, «Qué responder si preguntan» |
| ¿Por qué scrypt y no bcrypt? ¿Qué parámetros? | `docs/seguridad/criptografia.md` |
| ¿Por qué el límite de intentos es por correo y no por IP? | `docs/seguridad/informe-hackeo-etico.md`, sección 7 |
| ¿Qué datos personales guardan y con qué base legal? | `docs/datos/requerimientos.md` sección 6 y `aviso-de-privacidad.md` |
| ¿Qué le pasa a los datos de una persona que da de baja su cuenta? | D-07 (y que no está implementado) |
| ¿Por qué no probaron Azure con nmap y ZAP? | `informe-hackeo-etico.md`, sección 5.2: lo decidió el equipo y se declara |
| ¿Qué falla si Azure se cae? | Plan B, `docs/red.md` sección 8 |

## 10. Qué falta para dar este guion por ensayado

- [ ] Los tres lo corren completo, con el tiempo de los profesores, **dos veces seguidas sin intervención** (criterio de T4).
- [ ] Repartir los bloques de verdad y marcar cuántos minutos toma cada uno.
- [ ] Probar la demo de la app en Android con red (hoy `docs/pruebas-plataformas.md` dice que no hay capturas).
- [ ] Revisión de otra persona en el pull request.
