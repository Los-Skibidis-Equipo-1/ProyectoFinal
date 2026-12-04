# A14 · TLS y cifrado en reposo en la base

Responsable: Alexa Yalee Sánchez Tejeda (issue #14). IA: generado y revisado (Claude), ver `docs/bitacora-ia.md`.

**Listo cuando:** una conexión sin TLS es rechazada. Se comprueba en los 3 nodos reales de A10, por la VPN.

## Qué se hizo

| Pieza | Cómo queda |
|---|---|
| CA del equipo | Propia, EC P-256, válida 2 años. Su **llave privada vive solo en el volumen Docker `plantas-ca` de Alexa**. En el repo solo está su certificado público: `db/tls/ca.crt`. |
| Certificado de cada nodo | EC P-256, válido 1 año, con `subjectAltName = IP:<IP de la VPN>`. La **llave privada se crea dentro del contenedor** del nodo (`$PGDATA/tls/server.key`, permisos 600) y nunca sale de ahí. En el repo solo están la solicitud y el certificado: `db/tls/nodos/<nodo>.csr` y `.crt`. |
| PostgreSQL | `ssl = on` y `ssl_min_protocol_version = TLSv1.3`. Se configura con `ALTER SYSTEM`, así que queda guardado en el volumen del nodo. |
| `db/nodo/pg_hba.conf` | `hostnossl … reject` va antes que cualquier otra regla. Las reglas de la VPN pasan de `host` a `hostssl`. |
| Suscripciones entre nodos | `sslmode=verify-full sslrootcert=…/ca.crt`. Además de cifrar, comprueban que el certificado del otro nodo lo firmó la CA del equipo **y** que es de la IP a la que se conectan. Así, una máquina que se haga pasar por otro nodo no recibe la contraseña de replicación. |

Las suscripciones se cambian con `ALTER SUBSCRIPTION … CONNECTION`. Eso no crea slots en el otro nodo, así que la fase `activar` **sí se puede correr en las 3 computadoras al mismo tiempo**, a diferencia de la fase `suscribir` de A10.

### Por qué una CA propia y `verify-full`

Con `sslmode=require` la conexión ya va cifrada, pero el cliente no comprueba con quién habla. Dentro de la VPN el riesgo es bajo, pero `verify-full` cuesta lo mismo una vez que hay CA y cierra el ataque de intermediario (MITM).

Se eligió una CA propia, y no certificados públicos como Let's Encrypt, porque los nodos no tienen nombre de dominio: se identifican por su IP privada de la VPN.

## Cómo se instala (por fases)

Desde la raíz del repo, en la rama de A14, con `pg-nodo` (A10) y la VPN arriba:

```powershell
powershell -ExecutionPolicy Bypass -File db\tls\tls.ps1 -Fase <fase>
```

| # | Fase | Quién | Después |
|---|---|---|---|
| 1 | `ca` | **solo Alexa** | `git add db/tls/ca.crt`, commit y push |
| 2 | `solicitud` | los 3 (en cualquier orden) | cada quien sube su `db/tls/nodos/<nodo>.csr` |
| 3 | `firmar` | **solo Alexa**, después de `git pull` | sube los 3 `db/tls/nodos/*.crt` |
| 4 | `activar` | los 3, después de `git pull` (pueden ir a la vez) | esperar a que los 3 terminen |
| 5 | `probar` | los 3 | cada quien sube `docs/evidencias/a14_tls_<nodo>.txt` |

Mientras no hayan activado los 3, las suscripciones hacia un nodo que todavía no tiene TLS marcan error. Se ponen al día solas cuando ese nodo activa.

## Qué comprueba la fase `probar` (evidencia `a14_tls_<nodo>.txt`)

Desde cada nodo, hacia los 3 nodos por la VPN, con la cuenta `plantas_replica`:

1. `sslmode=disable` se **rechaza** (`pg_hba … no encryption`). Este es el criterio del issue.
2. `sslmode=verify-full` **entra**, y se anota la versión de TLS y el cifrado que se negoció.
3. Todas las suscripciones del nodo usan `verify-full`.
4. Las copias que salen del nodo hacia los otros van cifradas (`pg_stat_replication` unido con `pg_stat_ssl`).
5. Se revisa si el disco donde Docker guarda el volumen está cifrado (siguiente sección).

Antes de subirlo se probó la parte de criptografía y SQL (`tls.sh`) con tres PostgreSQL 16. La activación nodo por nodo no cortó la replicación. Una alta en Norte llegó cifrada a Centro. Las pruebas marcan FALLO si un nodo acepta conexiones sin TLS. `verify-full` rechaza tanto un nombre que no está en el certificado como un certificado de otra CA. Además, `firmar` se niega a firmar una solicitud cuyo nombre no es el del nodo, y `activar` se niega a usar el certificado de otro nodo.

## Cifrado en reposo

**PostgreSQL (la versión comunitaria) no cifra sus archivos de datos.** No tiene «TDE». Por eso el cifrado en reposo se resuelve por capas:

| Dónde están los datos | Cómo se cifran | Estado |
|---|---|---|
| Volumen de `pg-nodo` en cada computadora (Docker Desktop lo guarda en el disco de Windows) | BitLocker o «Cifrado de dispositivo» de Windows | Lo revisa la fase `probar` en cada computadora y queda en la evidencia |
| Disco de la VM de Azure (API y, después, el MongoDB del servidor) | Azure cifra los discos administrados por omisión (cifrado del lado del servidor con llaves de la plataforma) | Lo confirma Chris (C21) |
| Respaldos | Cifrados antes de salir del nodo | A17 |
| Contraseñas de usuarios | Nunca en claro: `password_hash` (A3) | Hecho |
| Correo en el directorio global | HMAC con `CORREO_HMAC_KEY` (A9/A11) | Hecho |

**Falta que lo decida el equipo:** el nombre y el correo de `usuario` están en claro dentro de la base. Cifrarlos por columna (por ejemplo con `pgcrypto`) protegería contra quien obtenga una copia de los archivos. Pero cambia cómo busca y valida la API (B9 a B11) y obliga a decidir dónde vive la llave. Esa decisión toca Seguridad y la parte legal (Andrea), así que **no la toma este issue**. Si el equipo la toma, se registra en `docs/registro-decisiones.md`.

**Si la evidencia dice «SIN cifrar»:** activar el cifrado del disco es decisión de quien es dueño de la computadora.

- En Windows 11 Home está en **Configuración → Privacidad y seguridad → Cifrado del dispositivo**.
- En Windows Pro está en **Panel de control → Cifrado de unidad BitLocker**.
- Antes de activarlo, **guarden la clave de recuperación** en su cuenta de Microsoft o impresa. Sin ella, si algo falla, se pierde todo el disco.

Lo que diga cada evidencia se reporta tal cual.

## Pendiente para otros issues

- **API (Andrea, D-02):** con `hostssl`, la API en Azure ya se conecta cifrada, porque `sslmode=prefer` de psycopg intenta TLS primero. Para que además verifique al servidor, agregar `sslmode=verify-full` y `sslrootcert` con `db/tls/ca.crt` en la conexión de `api/plantas/datos/postgres.py`.
- **MongoDB:** A15 está en el laboratorio. Cuando haya un MongoDB por región en los nodos reales, TLS para Mongo se hace igual, con la misma CA.
- **Renovación:** los certificados de los nodos vencen al año. Se renuevan repitiendo `solicitud`, `firmar` y `activar`.
- **Si se pierde el volumen `plantas-ca`:** se crea otra CA (`ca`) y se vuelven a firmar los 3 nodos.
