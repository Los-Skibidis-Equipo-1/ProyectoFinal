# Seguridad en Sistemas de Cómputo I

> **Estado: borrador generado con IA (ver `docs/bitacora-ia.md`).** La parte de **Andrea** (secciones 3.1 a 3.5) debe leerla, comprobar cada cifra y cada archivo citado, y reescribir las conclusiones (sección 4). La parte de **Chris** (sección 3.6) es solo una lista de hechos del repositorio: él la escribe con sus palabras. Los lineamientos no permiten entregar con IA las conclusiones ni el marco legal sin revisión.
>
> Este apartado cita `docs/seguridad/analisis-de-riesgos.md`, `docs/seguridad/aviso-de-privacidad.md` y la sección 6 de `docs/datos/requerimientos.md`, que llegan a `main` con el pull request de B20. Si ese pull request no está integrado, esas rutas todavía no existen.

## 1. Presentación

Este apartado reúne lo que se hizo en seguridad: el análisis de riesgos y el marco legal, la seguridad de la aplicación (contraseñas, sesiones, roles, entradas, criptografía), la prueba de hackeo ético y las comunicaciones seguras de la infraestructura (VPN, SSH, firewall, HTTPS y detección de intrusos). La seguridad de la aplicación es de Andrea; la de la infraestructura es de Chris.

## 2. Introducción

El sistema guarda datos personales (nombre, apellidos, correo y los hábitos de cuidado de cada persona) en tres nodos que están en computadoras distintas y en una máquina virtual de Azure. Eso tiene tres consecuencias que ordenaron el trabajo:

1. Quien llegue a la API o a un nodo puede llegar a datos personales, así que cada capa defiende la siguiente (firewall, VPN, TLS, roles, validación de entradas).
2. Los datos personales están sujetos a la ley mexicana de protección de datos en posesión de particulares, y por eso hay una clasificación de datos, un aviso de privacidad y una decisión sobre cómo se da de baja una cuenta (D-07).
3. Se usó IA para producir una parte del código y de la documentación; los lineamientos la tratan como código de un tercero, y eso es un riesgo y una obligación de verificación (ver `uso-de-ia.md`).

## 3. Contenido

### 3.1 Análisis de riesgos (B20)

`docs/seguridad/analisis-de-riesgos.md` sigue el esquema de los lineamientos: activos (A1 a A11), puntos de vulnerabilidad, amenazas y defensas, con las tres propiedades de confidencialidad, integridad y disponibilidad, y con **la IA como un factor de riesgo más** (incluye un incidente real: el token de una cuenta de prueba del laboratorio apareció en el registro de una herramienta de escaneo, se filtró antes de guardar la evidencia y se comprobó con búsqueda que no quedó en el repositorio). Cada fila dice dónde está la defensa y el riesgo que queda; el riesgo residual es un juicio del equipo, no una medición.

Los riesgos que el equipo reconoce abiertos son, entre otros: el token de sesión no se revoca y dura 7 días; el límite de intentos de inicio de sesión está en la memoria de un solo proceso; nombre, apellidos y correo no están cifrados en la base; la auditoría no cubre la tabla de cuidados; no hay un escáner de secretos en el CI.

### 3.2 Marco legal y privacidad (B20)

- `docs/datos/requerimientos.md`, sección 6: clasificación de cada dato personal, quién más lo ve (Azure como encargado del tratamiento), derechos de las personas y cancelación.
- `docs/seguridad/aviso-de-privacidad.md`: aviso simplificado e integral. Cada artículo de la ley que cita está en una tabla para confirmarlo contra el texto oficial; **esa confirmación es de Andrea** y mientras no se haga el apartado no se puede dar por terminado.
- **D-07 (`docs/registro-decisiones.md`), decisión aceptada por Andrea y Alexa el 2026-12-06:** la baja de una cuenta bloquea la cuenta 30 días y después borra los datos en cascada, libera el correo del directorio y depura la auditoría en los tres nodos reemplazando los datos por `{"depurado": fecha}` (la regla `ck_auditoria_datos` no deja vaciarla). Los respaldos son semanales y se guardan los últimos 4, y una lista global de bajas (sin datos personales) evita que una restauración «resucite» una cuenta. **La implementación es trabajo posterior**: hoy no hay ruta de baja en la API.

### 3.3 Seguridad de la aplicación (B6, B10, B11, B13, B15, B18, B19)

| Control | Cómo está hecho | Dónde se ve |
|---|---|---|
| Contraseñas | scrypt con sal propia (N = 2^15, r = 8, p = 1); nunca se guarda ni se registra la contraseña | `api/plantas/seguridad/contrasenas.py` |
| Sesión | JWT HS256 de 7 días; el algoritmo lo fija el servidor; el mismo 401 para todo token malo | `seguridad/tokens.py`, D-03 |
| Identidad | La región y el usuario salen del token, nunca de la ruta ni del cuerpo | D-03, sección 1 |
| Roles | `usuario` y `admin`; en cada ruta de administración se vuelve a leer la cuenta; no hay ruta para cambiar roles | D-03, sección 2 |
| Entradas | Esquemas estrictos (sin conversión de tipos ni campos de más) contra inyección NoSQL; todo SQL con parámetros, vigilado por una prueba | D-02 y D-03; `tests/datos/test_sql_revision.py` |
| CORS | Solo el origen configurado, exacto y sin comodines; sin cookies | `web/cors.py`, D-03, sección 3 |
| Correo | El directorio de correos guarda solo el HMAC | `seguridad/correo.py` |
| Sensores | Credencial propia que solo sirve para mandar lecturas de ese sensor | `seguridad/dispositivos.py` |
| Bitácora | Una línea JSON por petición, sin contraseñas, tokens ni correo en claro | `docs/seguridad/bitacora-accesos.md` |
| Cifrado | Las notas de cuidados se cifran con AES-256-GCM antes de llegar a la base; el respaldo de la base se firma con Ed25519 | `seguridad/cifrado.py`, `seguridad/firmas.py`, D-06, `docs/seguridad/criptografia.md`, `docs/evidencias/b18_firma_respaldo.txt` |
| Límite de intentos | Al quinto fallo por correo en 5 minutos, 429 con `Retry-After` sin tocar la base | `seguridad/limitador.py`, `docs/seguridad/informe-hackeo-etico.md` (F-01) |
| Cabeceras | `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` y `Cross-Origin-Resource-Policy: same-origin` en toda respuesta | `web/aplicacion.py` (F-02) |

### 3.4 Hackeo ético (B19)

El informe completo es `docs/seguridad/informe-hackeo-etico.md`. Resumen de lo que consta:

- **Alcance:** solo infraestructura propia del equipo; la VM de Azure únicamente con la autorización por escrito de Chris, sin denegación de servicio y con intensidad baja.
- **Ronda 1 (revisión dirigida):** 12 amenazas comunes de una API, cada una con la prueba automática que la vigila. Resultado: 11 sin hallazgo y **F-01** (no había límite de intentos de inicio de sesión), que se corrigió con su prueba.
- **Ronda 2 en el laboratorio (2026-12-06):** nmap a todos los puertos de la API (solo 8000/tcp abierto), los siete puertos publicados en Windows escuchan solo en `127.0.0.1`, y OWASP ZAP sin y con sesión iniciada dio **0 fallas y 1 aviso**. Ese aviso es **F-02** (faltaba `Cross-Origin-Resource-Policy`), corregido con su prueba.
- **Lo que NO está hecho** (el equipo decidió el 2026-12-06 no hacerlos; constan como NO HECHOS en el informe y no se dan por hechos): el escaneo de la VM de Azure; repetir ZAP con una compilación que ya lleve la corrección de F-02; la prueba manual de IDOR con dos cuentas; los otros nodos de datos; y la declaración sobre las reglas de pruebas de penetración de Microsoft, que solo se escribe si es verdad.

> **Actualizar esta sección** cuando se haga la ronda en Azure: qué se escaneó, cuándo, quién autorizó y el resultado, tal como queda en las secciones 5.2, 5.3 y 6 del informe.

### 3.5 Integración continua y dependencias (parte de seguridad)

- El CI corre `pip-audit` (vulnerabilidades en dependencias), `bandit` (análisis estático de seguridad), `ruff` y las pruebas con cobertura mínima de 60 % (`.github/workflows/ci.yml`).
- Cada paquete e imagen de Docker se verificó en su fuente oficial y se anotó con su versión (`docs/dependencias.md`), para que no entre un paquete inventado por una IA.
- `main` está protegida: todo cambio entra por un pull request con la aprobación de otra persona, y nadie sube directo.

### 3.6 Infraestructura segura (parte de Chris: lista de hechos, no redacción)

> **Chris: escribe esta sección con tus palabras y confirma cada punto.** Lo siguiente es lo que el repositorio muestra, con su evidencia.

| Tema | Qué consta | Evidencia |
|---|---|---|
| VPN WireGuard en estrella (C9) | Azure al centro; las computadoras se conectan hacia Azure, así que no se abre ningún puerto en las casas; `PersistentKeepalive` de 25 s | `docs/red.md` sección 6, `infra/wireguard/` |
| SSH solo con llaves (C10) | `PasswordAuthentication no`, `MaxAuthTries 3`, `AllowUsers admin_nodo`; el intento con contraseña y con `root` se rechaza | `docs/evidencias/c10_pruebas.txt`, `infra/ssh/` |
| Firewall, NAT y ACL (C11) | nftables con bloqueo por omisión en cada nodo y en el centro; escaneo de nmap contra el nodo | `docs/evidencias/c11_*.txt`, `docs/red.md` sección 9, `infra/firewall/` |
| HTTPS (C12) | Caddy con certificado de Let's Encrypt para el nombre público de la VM; HTTP plano no responde; la app valida el certificado sin excepciones | `docs/evidencias/c12_https.txt`, `docs/red.md` sección 10 |
| VM de Azure (C21) | NSG con SSH limitado a la IP del responsable | `docs/evidencias/c21_nsg.png`, `c21_vm.txt` |
| Registro de eventos y fail2ban (C16) | Bloqueo de 1 h tras 5 SSH fallidos o 10 inicios de sesión fallidos en 10 min; bitácora de eventos | `docs/registro-seguridad.md`, `docs/evidencias/c16_*.txt` |
| Hardening e IDS (C17) | Hardening de la VM (índice de Lynis de 70 a 80; la advertencia que queda es un falso positivo explicado), contenedor de seguridad con `cap_drop: ALL` y capacidades mínimas, Suricata como IDS sobre `wg0` y captura con tcpdump | `docs/hardening-ids.md`, `docs/evidencias/c17_*` |
| TLS entre nodos de la base (A14, de Alexa) | TLS verificado y conexiones sin TLS rechazadas | `docs/evidencias/a14_tls_*.txt` |

## 4. Conclusiones

**Parte de Andrea (aplicación, riesgos, marco legal y hackeo ético).** Lo que está comprobado: las defensas de la API (contraseñas con scrypt, sesión con JWT, roles, validación estricta de entradas, CORS exacto, cifrado de las notas con AES-256-GCM, firma del respaldo, límite de intentos y cabeceras de seguridad) tienen una prueba automática que las vigila, y el escaneo con nmap y OWASP ZAP en el laboratorio dio 0 fallas y 1 aviso, corregido. La revisión dirigida de la ronda 1 encontró que no había límite de intentos de inicio de sesión (F-01) y la ronda 2 una cabecera que faltaba (F-02); los dos hallazgos están corregidos y con su prueba.

Lo que solo está decidido y no implementado: la baja de cuenta (D-07), que bloquea 30 días, borra en cascada y depura la auditoría; hoy la API no tiene ruta de baja. Los riesgos que el equipo acepta abiertos están en `docs/seguridad/analisis-de-riesgos.md`: el token no se revoca y dura 7 días, el límite de intentos vive en un solo proceso, nombre y correo no están cifrados en la base y no hay un escáner de secretos en el CI.

Lo que falta probar: la ronda del hackeo ético contra la VM de Azure (necesita la autorización por escrito de Chris), repetir ZAP con una compilación que ya lleve F-02 y la prueba de IDOR con dos cuentas. El marco legal (clasificación de datos y aviso de privacidad) está redactado, pero cada artículo citado debe confirmarse contra el texto oficial de la ley, y esa confirmación la hago yo.

En seguridad, el uso de IA enseñó una regla práctica: lo que genera una IA sobre seguridad hay que comprobarlo, porque un escaneo imprimió un token de una cuenta de prueba y la IA llegó a afirmar algo equivocado sobre los lineamientos; en los dos casos lo detectó una revisión y no la propia IA.

**Parte de Chris (infraestructura).** (Chris)

## 5. Bibliografía

> Chris: deja solo lo que consultaste de infraestructura (nmap, WireGuard, OpenSSH, nftables, Caddy, fail2ban) y comprueba que cada dirección abre.

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes.
- Ley Federal de Protección de Datos Personales en Posesión de los Particulares, texto vigente (consultar el PDF oficial y anotar la fecha de consulta; hoy está en la tabla de verificación de `docs/seguridad/aviso-de-privacidad.md`).
- OWASP API Security Top 10 (lista usada para la ronda 1 del hackeo ético).
- Microsoft, «Penetration Testing Rules of Engagement» (`microsoft.com/msrc/pentest-rules-of-engagement`), citada en el informe de hackeo ético.
- Documentación oficial de nmap, OWASP ZAP, WireGuard, OpenSSH, nftables, Caddy y fail2ban, según lo que consta en `docs/dependencias.md` y `docs/red.md`.
- Documentos del propio repositorio: `docs/registro-decisiones.md` (D-03, D-06 y D-07), `docs/seguridad/criptografia.md`, `docs/seguridad/informe-hackeo-etico.md`, `docs/seguridad/analisis-de-riesgos.md`.
