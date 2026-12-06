# Análisis de riesgos del sistema (B20)

Responsable: Andrea Guadalupe Pérez Jiménez · Issue #40 · Borrador generado con IA, **pendiente de revisión y aprobación por Andrea, Alexa y Chris**. Ver `docs/bitacora-ia.md`.

Sigue el esquema de los lineamientos (sección «Seguridad en Sistemas de Cómputo I», punto 1): activos, puntos de vulnerabilidad, tipos de amenazas y esquemas de defensa, con la tríada **confidencialidad, integridad y disponibilidad** y con **la IA como factor de riesgo**. Cada defensa dice dónde está en el repositorio. Lo que todavía no está integrado a `main` o no se ha comprobado se marca así.

## 1. Qué hay que proteger (activos)

| Id | Activo | Por qué importa |
|---|---|---|
| A1 | Datos personales de las personas usuarias (tabla `usuario`, plantas, cuidados) | Es lo que la ley protege (ver `docs/datos/requerimientos.md`, sección 6) |
| A2 | Credenciales: hash de contraseñas, tokens de sesión | Quien las tenga se hace pasar por la persona |
| A3 | Llaves y secretos: HMAC del directorio y del respaldo, llave de los tokens, llave de cifrado de notas, llave de firma, llaves de WireGuard y SSH, certificados | Con ellas se rompe todo lo demás |
| A4 | Los tres nodos de base de datos (Norte, Centro, Sur) y MongoDB | Guardan A1 y A2 |
| A5 | La API y la VM de Azure | Es la única puerta de entrada a los datos |
| A6 | El túnel VPN entre los equipos y Azure | Es el único camino a los nodos |
| A7 | Respaldos cifrados | Son una copia completa de A1 |
| A8 | Bitácoras (accesos, auditoría) | Prueban qué pasó; también contienen datos personales |
| A9 | Lecturas de los sensores | Muestran hábitos (cuándo hay alguien en casa) |
| A10 | El repositorio y el CI | Quien lo controle controla lo que se despliega |
| A11 | La app (Flutter, Android, Windows o Linux, y web) | Es lo que tienen en las manos las personas |

## 2. Amenazas, vulnerabilidades y defensas

Riesgo residual: **alto** (puede causar daño serio y la defensa es débil o falta), **medio** (hay defensa pero con huecos conocidos), **bajo** (hay defensa comprobada y el daño sería limitado). Es un juicio del equipo y se revisa al aprobarlo; no es una medición.

### 2.1 Confidencialidad

| Amenaza | Activos | Vulnerabilidad | Defensa (dónde está) | Residual |
|---|---|---|---|---|
| Alguien lee datos personales por la red | A1, A2 | Tráfico sin cifrar | TLS verificado en PostgreSQL y rechazo de conexiones sin TLS (`docs/evidencias/a14_tls_*.txt`); HTTPS con certificado en la API (C12, `docs/red.md` sección 10); VPN WireGuard entre nodos (`infra/wireguard`) | Bajo |
| Alguien se mete por un puerto expuesto | A4, A5 | Servicios abiertos de más | Firewall y ACL (`infra/firewall`, C11); en el laboratorio solo escucha 8000 y todo en `127.0.0.1` (`docs/evidencias/b19_escaneo_laboratorio.txt`). **Falta** escanear la VM de Azure (B19, ronda 2) | Medio |
| Robo de contraseñas de la base | A2 | Contraseñas en claro | scrypt con sal; nunca se guarda la contraseña (`docs/datos/requerimientos.md`, sección 6); la auditoría no copia `password_hash` (`db/05_triggers.sql`) | Bajo |
| Adivinar contraseñas por fuerza bruta | A2 | Intentos ilimitados | Límite por correo con 429 y `Retry-After` (B19, F-01; PR #142, aún sin integrar); la bitácora registra los fallos (`docs/seguridad/bitacora-accesos.md`) | Medio (el límite está en memoria de un solo proceso) |
| Ver o cambiar datos de otra persona (IDOR) | A1 | La API confía en lo que manda el cliente | La persona y la región salen del token, nunca de la URL ni del cuerpo; lo ajeno responde 404 (D-03; `docs/seguridad/informe-hackeo-etico.md`, sección 3). **Falta** una prueba manual con dos cuentas | Medio |
| Un token robado se sigue usando | A2 | El token dura 7 días y **no se revoca** (D-03) | Rutas de administración vuelven a leer la cuenta en la base; el resto no. Una opción es acortar la vida del token | **Alto** si el token se filtra |
| Filtración de la base o de un respaldo | A1, A7 | Datos legibles en disco | Cifrado en reposo (A14); respaldo cifrado y con HMAC (A17); el correo del directorio solo es un HMAC; notas cifradas con AES-256-GCM (B18, PR #130, aún sin integrar) | Medio (nombre, apellidos y correo siguen legibles para quien tenga acceso a la base) |
| La auditoría y las bitácoras guardan de más | A8 | Copias con datos personales y sin plazo | La auditoría es local y de acceso administrativo; la bitácora de accesos no guarda contraseñas, tokens ni el correo en claro. La depuración de la auditoría está decidida en D-07 y **aún no está implementada** | Medio |
| Llaves o secretos en el repositorio | A3, A10 | Se suben por error | `.gitignore` y `.dockerignore` excluyen `.env`, llaves y respaldos; `crear_env.ps1` genera secretos aleatorios; no se guardan en git. **Falta** un escáner de secretos en el CI | Medio |
| Entrar a los nodos por SSH | A4, A5 | Contraseñas o llaves débiles | SSH solo con llave (`infra/ssh`, C10) | Bajo |

### 2.2 Integridad

| Amenaza | Activos | Vulnerabilidad | Defensa (dónde está) | Residual |
|---|---|---|---|---|
| Inyección SQL o de operadores de MongoDB | A1, A4, A9 | Entradas que llegan a una consulta | Validación de entradas y consultas parametrizadas (D-02, D-03); en MongoDB los filtros se arman solo con UUID y fechas ya validados (`docs/datos/lecturas-mongodb.md`); ZAP con 0 fallas en el laboratorio, incluidas las rutas con sesión (B19, PR #142, aún sin integrar) | Bajo |
| Alguien modifica un respaldo | A7 | Se restaura un archivo alterado | HMAC del respaldo (A17); firma Ed25519 del archivo (B18, PR #130, aún sin integrar) | Medio mientras no se integre B18 |
| Datos incoherentes o repetidos | A1, A4 | Fallas a la mitad de una operación | Llaves foráneas y `CHECK`, el correo único por directorio con replicación síncrona (D-01, sección 6), lecturas idempotentes | Bajo |
| Nadie sabe quién cambió algo | A1, A8 | Cambios sin rastro | Auditoría por disparador en `usuario`, `planta` y `especie` (A6). **No** se audita `cuidado` | Medio |
| Código malicioso entra al repositorio | A10 | Se integra sin revisar | Todo cambio pasa por un pull request revisado por otra persona; el CI corre pruebas, `pip-audit`, `bandit` y `ruff`, con cobertura mínima de 60 % (B17) | Medio (la revisión humana es el control más débil si se hace con prisa) |

### 2.3 Disponibilidad

| Amenaza | Activos | Vulnerabilidad | Defensa (dónde está) | Residual |
|---|---|---|---|---|
| Cae un nodo de base de datos | A4 | Un solo nodo por región | Replicación y cambio de escritor (D-01); prueba de falla en vivo (A19, pendiente) | Medio |
| Caen los dos suscriptores del directorio | A4 | El registro espera confirmación síncrona | La API responde 503 en registro y baja, y el login y todo lo demás siguen funcionando (D-01) | Medio, es una decisión consciente |
| La VPN no conecta | A6 | Una sola ruta a los nodos | E1 (issue #75, pendiente) | Medio |
| Se agotan los créditos de Azure o cae la VM | A5 | Dependencia de un solo proveedor | Plan B de la API en una computadora del equipo (E3, issue #77; probar una vez) | Medio |
| Abuso que satura la API | A5 | Peticiones sin límite | Límite de intentos de sesión (F-01); límite de tamaño de cuerpo (413). **Falta** un límite general por cliente | Medio |
| Perder los datos | A1, A7 | Un solo equipo con la copia | Respaldo cifrado cruzado entre computadoras (A17); **falta** probar la restauración periódicamente y fijar el plazo de rotación | Medio |

## 3. La IA como factor de riesgo

Los lineamientos piden considerarla de forma explícita. En este proyecto la IA escribió una parte importante del código y de los documentos, y eso introduce riesgos propios:

| Riesgo | Cómo se manifestaría | Defensa en el proyecto | Residual |
|---|---|---|---|
| **Fuga de datos o secretos a la IA** | Pegar contraseñas, llaves, tokens o datos reales en una conversación | Prohibido por los lineamientos (sección 5.2). En el proyecto se usan datos sintéticos y los secretos se generan en la computadora de cada persona. Aun así pasó un caso menor: un token de la cuenta de prueba del laboratorio apareció en una salida pegada a la IA; era de una cuenta de prueba y de un laboratorio, pero se limpió de la evidencia y se borró el archivo que lo traía | Medio: depende de la disciplina de las personas |
| **Código con fallas de seguridad o que parece correcto y no lo es** | Una consulta sin parametrizar, una comparación de claves que filtra información, un cifrado mal usado | Lo de «con verificación» (SQL, cripto, firewall, TLS) lleva pruebas, bitácora y revisión de otra persona; pruebas que fallan si se quita el control (por ejemplo las de F-01); `bandit` y `pip-audit` en el CI | Medio |
| **Dependencias inventadas o con trampas** | La IA recomienda un paquete que no existe o uno parecido con código malicioso | Cada dependencia se verifica en la página oficial y se anota en `docs/dependencias.md`; las imágenes de Docker se confirmaron como «Docker Official Image» (B21, PR #133, aún sin integrar) | Bajo a medio |
| **Decisiones de diseño delegadas** | El equipo adopta una arquitectura sin entenderla | Las decisiones de diseño se documentan en `docs/registro-decisiones.md` con alternativas; B20 lo redactó la IA como borrador y lo revisan y aprueban los tres; cada integrante debe poder explicarlo sin la IA (validación del dominio) | Medio: es el riesgo que más depende de las personas |
| **Documentos con afirmaciones falsas** | La IA escribe que algo está probado cuando no | Las secciones «no se probó» y «PENDIENTE» son obligatorias en las entregas; la bitácora anota qué se aceptó, qué se modificó y cómo se verificó | Medio |
| **La IA con acceso a la computadora o al repositorio** | Una herramienta con permisos hace un cambio no deseado | Todo cambio llega por rama y pull request; nadie sube directo a `main`; los secretos no están en el repositorio | Bajo a medio |

## 4. Riesgos que quedan y quién los atiende

| Riesgo alto o medio sin resolver | Quién | Dónde se registra |
|---|---|---|
| Token sin revocación (7 días) | Andrea | D-03, sección «Sin revocación»; decidir si se acorta |
| Baja de cuenta inexistente y auditoría sin plazo | Andrea y Alexa | D-07 |
| Escaneo de la VM de Azure | Andrea, con la autorización de Chris | B19, sección 5.2 |
| IDOR con dos cuentas de prueba | Andrea | B19, sección 4 |
| Falta de un escáner de secretos en el CI | Chris (C2) | Propuesta, aún sin issue |
| Falta un límite general de peticiones por cliente | Andrea | Propuesta, aún sin issue |
| Falla en vivo y restauración de respaldos | Alexa | A19 |
| VPN y plan B | Chris y Andrea | E1 (#75) y E3 (#77) |
| Detección de intrusos y endurecimiento de Linux | Chris | C17 (#58, pendiente) |

## 5. Qué no cubre este análisis

- No hay una medición de probabilidad ni de impacto: la columna de riesgo residual es un juicio.
- No se evaluó la aplicación en los tres sistemas operativos más allá de lo que ya hizo cada issue.
- Los controles marcados «aún sin integrar» (B18, B19) valen solo cuando sus pull requests estén en `main`.
