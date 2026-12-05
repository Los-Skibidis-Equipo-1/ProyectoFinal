# A10 · Nodo de PostgreSQL en cada computadora (por la VPN)

Responsable: Alexa Yalee Sánchez Tejeda (issue #10). Diseño en `docs/registro-decisiones.md` (D-01).
IA: generado y revisado (Claude). Ver `docs/bitacora-ia.md`.

Cada integrante corre **un nodo** en su computadora. PostgreSQL comparte la red del contenedor `seguridad` (donde está la VPN de C9), así que escucha en la IP de la VPN y no se abre ningún puerto en la casa.

| Nodo | Quién | IP en la VPN | Región |
|---|---|---|---|
| Norte | Andrea | 10.10.0.2 | 1 |
| Centro | Chris | 10.10.0.3 | 2 |
| Sur | Alexa | 10.10.0.4 | 3 |

El anillo de copias es Norte → Centro → Sur → Norte, y el nodo escritor de las tablas globales es el de `ESCRITOR_GLOBALES` (por ahora `norte`; se confirma con la latencia que mide la fase `probar`, D-01 §4).

## Antes de empezar (cada quien)

1. **La VPN debe estar arriba.** En PowerShell:
   ```powershell
   docker exec seguridad sh -c "for ip in 10.10.0.1 10.10.0.2 10.10.0.3 10.10.0.4; do ping -c 2 -W 2 `$ip; done"
   ```
   Las 4 IP deben responder. Si no, sigue `infra/wireguard/README.md`.
2. **Tu `.env`** (en la raíz del repo; no se sube) debe tener:
   ```
   NODO_LOCAL=sur                  # norte, centro o sur: el de TU computadora
   POSTGRES_PASSWORD=...           # la de tu nodo (puede ser distinta en cada uno)
   PG_PASS_ADMIN=...               # estas 4: IGUALES en los 3 nodos
   PG_PASS_API=...
   PG_PASS_REPORTES=...
   PG_PASS_REPLICA=...
   ESCRITOR_GLOBALES=norte         # el mismo en los 3
   ```
   Las 4 contraseñas compartidas las acuerda el equipo **en privado** (no en el repo, no en un chat con IA, no en GitHub).
3. Estar en la rama actualizada: `git checkout main` y `git pull`.

## Instalación (por fases, los 3 a la vez)

Cada fase se corre en las **3 computadoras** antes de pasar a la siguiente. Avísense por el chat del equipo al terminar cada una.

> **La fase 3 (`suscribir`) va UNA POR UNA, en orden: Norte, luego Centro, luego Sur.** Cada quien empieza cuando el anterior ya vio «suscripciones creadas». Si se corre en las 3 a la vez, se traban en círculo: para crear una suscripción, el nodo del que se copia espera a que terminen sus operaciones en curso, y esa operación es su propia suscripción, que espera al siguiente nodo del anillo. Las otras tres fases sí se pueden correr al mismo tiempo.

| Fase | Comando (raíz del repo) | Qué hace | Debe terminar con |
|---|---|---|---|
| 1 | `powershell -ExecutionPolicy Bypass -File db\nodo\instalar_nodo.ps1 -Fase base` | Levanta `pg-nodo` e instala del 00 al 08 | «base instalada; este nodo atiende la región N» |
| 2 | `... -Fase publicar` | Publica tu región (y las globales si eres el escritor) | La lista de publicaciones |
| 3 | `... -Fase suscribir` | Se suscribe por la VPN a la región del nodo anterior y a las globales | «suscripciones creadas» |
| 4 | `... -Fase probar` | Comprueba que los 3 nodos responden por la VPN, el estado de la replicación, las pruebas de A9 y la latencia a Azure | «Listo: los 3 nodos responden por la VPN» |

La fase 4 deja la evidencia en `docs/evidencias/a10_nodo_<nodo>.txt`. Cada quien sube la suya.

## Si algo falla

| Mensaje | Qué revisar |
|---|---|
| «el contenedor 'seguridad' no está corriendo» | Levanta la VPN: `infra/wireguard/README.md` |
| «la VPN no llega al centro» | La VM de Azure apagada o la VPN caída: avisar a Chris |
| `X no responde` en la fase 4 | Ese nodo no ha corrido la fase 1, o su VPN está caída |
| `password authentication failed` | Las 4 contraseñas compartidas no son iguales en los 3 `.env` |
| La fase 3 se queda en «Suscribiendo por la VPN» | Se corrió en dos o más nodos a la vez. En otra terminal: `docker exec pg-nodo psql -U postgres -d plantas -c "SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE query ILIKE 'CREATE SUBSCRIPTION%' AND pid <> pg_backend_pid()"` en los nodos trabados y repetir la fase en orden |
| Una suscripción «sin proceso» | El nodo del que copia está apagado; al encenderlo se pone al día solo |

## TLS (A14)

Después de A14 el nodo **solo acepta conexiones cifradas** (`hostssl` en `pg_hba.conf`) y las suscripciones verifican el certificado del otro nodo (`verify-full`). Cómo se instala y se prueba: `db/tls/README.md`. Si se reinstala un nodo desde cero, hay que repetir sus fases `solicitud` y `activar` de A14 (la llave privada vive en el volumen del nodo).

## Para apagar y volver a encender

- Apagar el nodo: `docker stop pg-nodo` (los datos se conservan en el volumen).
- Encenderlo: primero `seguridad` (la VPN) y después `docker start pg-nodo`. Las suscripciones se ponen al día solas.
- Reinstalar desde cero: correr otra vez las 4 fases en los 3 equipos.
