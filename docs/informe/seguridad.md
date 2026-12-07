# Seguridad en Sistemas de Cómputo I

> **Estado: borrador generado con IA (ver `docs/bitacora-ia.md`).** La parte de **Andrea** (secciones 3.1 a 3.5 y su conclusión) debe leerla Andrea, comprobar cada cifra y cada archivo citado y aprobarla o reescribirla. La parte de **Chris** (sección 3.6 y su conclusión) se redactó con IA a partir de lo que consta en el repositorio y en su bitácora (C9 a C21); **Chris debe leerla, corregirla y aprobarla en el pull request**. Los lineamientos no permiten entregar con IA las conclusiones ni el marco legal sin revisión.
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

### 3.6 Infraestructura segura (parte de Chris)

> Redactada con IA a partir del repositorio; **Chris la confirma punto por punto**. Cada afirmación lleva el archivo donde se ve.

La red del sistema es una VPN en estrella: la máquina virtual de Azure está al centro y las computadoras de Andrea (Norte), Chris (Centro) y Alexa (Sur) se conectan hacia ella. Como cada computadora sale hacia Azure, **no se abre ningún puerto en las casas**, y toda la comunicación entre nodos y bases viaja dentro del túnel. Encima de eso, cada capa se defiende sola: el NSG de Azure, el firewall del centro y de cada nodo, SSH solo con llaves, HTTPS para la API y la web, y registro, bloqueo y detección de lo que falla.

| Tema | Qué consta | Evidencia |
|---|---|---|
| VPN WireGuard en estrella (C9, D-04) | WireGuard corre **dentro del contenedor de seguridad** de cada nodo (con `NET_ADMIN`) y el centro en su contenedor `vpn-centro` en la VM. Se probó antes que Docker Desktop permitía crear la interfaz (`WIREGUARD_OK`); los tres nodos se hacen ping entre sí y con el centro (`ttl=63` entre nodos, lo que confirma el paso por el centro). `PersistentKeepalive` de 25 s. Costo aceptado: ~336 ms de Sur a Centro, el doble que hacia Azure | `docs/evidencias/c9_ping_3Zonas.txt`, `docs/red.md` sección 6, `infra/wireguard/`, D-04 |
| SSH solo con llaves (C10) | `PasswordAuthentication no`, `MaxAuthTries 3`, `LoginGraceTime 30`, `AllowUsers admin_nodo`; en la VM, `10-skibidis-azure.conf`. El intento con contraseña, con `root` y con una llave ajena se rechaza, y la llave correcta entra | `docs/evidencias/c10_pruebas.txt`, `c10_azure_pruebas.txt`, `infra/ssh/` |
| Firewall, NAT y ACL (C11) | nftables con bloqueo por omisión en cada nodo (`nodo.nft`) y en el centro (`centro.nft`), que además hace de ACL entre nodos y de NAT del 51820/udp. Escaneos con nmap: desde fuera de la VPN el 5432 sale `filtered`; contra la VM desde internet, solo se ve el SSH (restringido) y la VPN | `docs/evidencias/c11_escaneos_nodo.txt`, `c11_centro.txt`, `docs/red.md` sección 9, `infra/firewall/` |
| HTTPS (C12, D-08) | Caddy con certificado de Let's Encrypt para `skibidis-plantas.chilecentral.cloudapp.azure.com`, validado por el 443 porque el 80 está cerrado (el desafío `http-01` falló como se esperaba y se obtuvo por `tls-alpn-01`). Emisor Let's Encrypt, vigente hasta 2027-03-04; HTTP plano no responde y HTTP al 443 recibe `400`. La app valida el certificado sin excepciones | `docs/evidencias/c12_https.txt`, `c12_app_valida_certificado.txt`, `docs/red.md` sección 10 |
| VM de Azure (C21) | NSG que abre solo 443/tcp, 51820/udp y el SSH limitado a la IP del responsable; swap y Docker; acceso solo con llave | `docs/evidencias/c21_nsg.png`, `c21_vm.txt` |
| Registro de eventos y fail2ban (C16) | Registro de SSH fallido (VM y nodos), de inicios de sesión fallidos en la API (401 de `POST /sesion`) y de lo que tira el firewall del centro. fail2ban bloquea 1 h tras 5 SSH fallidos o 10 inicios de sesión fallidos en 10 min; el de la API bloquea en el hook *forward* porque el 443 llega al contenedor por DNAT. Nunca bloquea a la VM ni a la VPN (`ignoreip`) | `docs/registro-seguridad.md`, `docs/evidencias/c16_*.txt`, `infra/fail2ban/` |
| Hardening (C17) | Hardening de la VM con Lynis: índice **70 → 80** de 100 (258 → 261 pruebas, 39 → 32 sugerencias); la única advertencia que queda es un falso positivo que se explica (Lynis 3.0.9 no lee el formato `ubuntu.sources`). En el contenedor de seguridad: `cap_drop: ALL` con solo las capacidades que sshd y nftables necesitan, `no-new-privileges` y sin `NET_RAW` | `docs/hardening-ids.md`, `docs/evidencias/c17_lynis_antes.txt`, `c17_lynis_despues.txt`, `c17_contenedor_capacidades.txt` |
| Detección de intrusos y análisis de tráfico (C17) | Suricata como IDS sobre `wg0` del centro, con 6 reglas propias (escaneos SYN, UDP, XMAS, NULL, FIN y barrido de ping; no se cargó Emerging Threats por la memoria de la VM). Con dos escaneos de nmap hechos a propósito desde el nodo de Chris, nmap no encontró ningún puerto abierto (el firewall lo tiró todo) y Suricata registró quién escaneó y cómo (sid 9100001 y 9100003). Captura con tcpdump en un contenedor temporal | `docs/hardening-ids.md`, `docs/evidencias/c17_ids_alertas.txt`, `c17_escaneo_wg0.pcap` y `c17_escaneo_wg0.txt` |
| TLS entre nodos de la base (A14, de Alexa) | TLS 1.3 verificado y conexiones sin TLS rechazadas | `docs/evidencias/a14_tls_*.txt` |

**Fallas y límites de esta parte, dichos como constan:**

- La primera versión de `nodo.nft` usaba `flush ruleset` y borraba el NAT del DNS interno de Docker; la VPN dejó de resolver el centro. Se corrigió reemplazando solo la tabla `inet filtro` (bitácora, C11).
- Al probar fail2ban, el responsable se bloqueó a sí mismo: en modo `aggressive` un intento fallido de SSH puede contar doble. Se desbloqueó desde el portal con `az vm run-command` y quedó una nota en `docs/registro-seguridad.md`.
- En C17, Lynis leía la carpeta `db/` del repositorio, Suricata entraba en bucle por montar reglas en `/etc/suricata` y faltaba la capacidad `KILL` para que sshd limpiara sus procesos; las tres se corrigieron (`docs/hardening-ids.md`).
- Suricata dio un **falso positivo** de escaneo entre los nodos Centro y Norte (reintentos de conexión de las bases mientras el túnel estaba inestable) y cuenta dos veces el tráfico que el centro reenvía; las reglas de XMAS, NULL y FIN alertan por paquete. El ajuste propuesto (`threshold` de una alerta por IP por minuto) **no se aplicó** para que la evidencia corresponda a las reglas con las que se hizo la prueba.
- `sshd` sigue corriendo como root dentro del contenedor de seguridad porque lo necesita para separar privilegios; nadie entra como root y las sesiones corren como `admin_nodo`.
- El hardening de la VM deja 32 sugerencias de Lynis aceptadas (por ejemplo, particiones separadas para `/tmp` y `/var`, o un antimalware, que no cabe en 1 GiB).
- La VM tiene 1 GiB de RAM; por eso el IDS solo carga las reglas propias.

## 4. Conclusiones

**Parte de Andrea (aplicación, riesgos, marco legal y hackeo ético).** Lo que está comprobado: las defensas de la API (contraseñas con scrypt, sesión con JWT, roles, validación estricta de entradas, CORS exacto, cifrado de las notas con AES-256-GCM, firma del respaldo, límite de intentos y cabeceras de seguridad) tienen una prueba automática que las vigila, y el escaneo con nmap y OWASP ZAP en el laboratorio dio 0 fallas y 1 aviso, corregido. La revisión dirigida de la ronda 1 encontró que no había límite de intentos de inicio de sesión (F-01) y la ronda 2 una cabecera que faltaba (F-02); los dos hallazgos están corregidos y con su prueba.

Lo que solo está decidido y no implementado: la baja de cuenta (D-07), que bloquea 30 días, borra en cascada y depura la auditoría; hoy la API no tiene ruta de baja. Los riesgos que el equipo acepta abiertos están en `docs/seguridad/analisis-de-riesgos.md`: el token no se revoca y dura 7 días, el límite de intentos vive en un solo proceso, nombre y correo no están cifrados en la base y no hay un escáner de secretos en el CI.

Lo que falta probar: la ronda del hackeo ético contra la VM de Azure (necesita la autorización por escrito de Chris), repetir ZAP con una compilación que ya lleve F-02 y la prueba de IDOR con dos cuentas. El marco legal (clasificación de datos y aviso de privacidad) está redactado, pero cada artículo citado debe confirmarse contra el texto oficial de la ley, y esa confirmación la hago yo.

En seguridad, el uso de IA enseñó una regla práctica: lo que genera una IA sobre seguridad hay que comprobarlo, porque un escaneo imprimió un token de una cuenta de prueba y la IA llegó a afirmar algo equivocado sobre los lineamientos; en los dos casos lo detectó una revisión y no la propia IA.

**Parte de Chris (infraestructura).** > Borrador en primera persona escrito con base en su bitácora (C9 a C21); **Chris debe leerlo, corregirlo y aprobarlo o reescribirlo con sus palabras.**

Lo que está comprobado: los nodos se hablan solo por una VPN en estrella y no hay ningún puerto abierto en las casas; el SSH solo acepta llaves y se probó que la contraseña, `root` y una llave ajena se rechazan; el firewall bloquea por omisión en cada nodo y en el centro, y un escaneo con nmap desde fuera solo ve lo que debe; la API y la web se sirven por HTTPS con un certificado de Let's Encrypt que la app valida sin excepciones y HTTP plano no responde; fail2ban registra y bloquea intentos fallidos de SSH y de inicio de sesión; el hardening de la VM subió el índice de Lynis de 70 a 80; y Suricata detectó dos escaneos que hicimos a propósito mientras el firewall los tiraba, así que los dos controles se complementan.

Lo que aprendí es que casi toda falla de infraestructura vino de un detalle que la IA no podía ver desde fuera. El `flush ruleset` que borró el NAT de Docker, el modo `aggressive` de fail2ban que me bloqueó a mí, Lynis leyendo la carpeta `db/` del repositorio, Suricata en bucle por el dueño de `/etc/suricata` y la capacidad `KILL` que faltaba para que sshd limpiara sus procesos aparecieron al probar en la VM y en mi nodo, no al leer lo que la IA generó. Por eso en cada punto guardé la salida real como evidencia.

Lo que falta o es débil: el escaneo de hackeo ético contra la VM de Azure no se hizo (el equipo decidió no hacerlo y consta como no hecho en el informe); Suricata tiene un falso positivo conocido y su ajuste está propuesto, no aplicado; la VM tiene 1 GiB de RAM, así que el IDS solo carga reglas propias; y la prueba de fallas de la VPN (E1) se dejó sin ejecutar. Con más recursos usaría el conjunto completo de reglas del IDS en una VM más grande.

## 5. Bibliografía

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes.
- Ley Federal de Protección de Datos Personales en Posesión de los Particulares, texto vigente (consultar el PDF oficial y anotar la fecha de consulta; hoy está en la tabla de verificación de `docs/seguridad/aviso-de-privacidad.md`).
- OWASP API Security Top 10 (lista usada para la ronda 1 del hackeo ético).
- Microsoft, «Penetration Testing Rules of Engagement» (`microsoft.com/msrc/pentest-rules-of-engagement`), citada en el informe de hackeo ético.
- Documentación oficial de las herramientas de seguridad y de infraestructura, según lo que consta en `docs/dependencias.md` y `docs/red.md`: nmap (`https://nmap.org/`), OWASP ZAP (`https://www.zaproxy.org/`), WireGuard (`https://www.wireguard.com/`), OpenSSH (`https://www.openssh.com/`), nftables (`https://wiki.nftables.org/`), Caddy (`https://caddyserver.com/docs/`), Let's Encrypt (`https://letsencrypt.org/docs/`), fail2ban (`https://github.com/fail2ban/fail2ban`), Lynis (`https://cisofy.com/lynis/`) y Suricata (`https://suricata.io/`).
- Documentos del propio repositorio: `docs/registro-decisiones.md` (D-03, D-06 y D-07), `docs/seguridad/criptografia.md`, `docs/seguridad/informe-hackeo-etico.md`, `docs/seguridad/analisis-de-riesgos.md`.
