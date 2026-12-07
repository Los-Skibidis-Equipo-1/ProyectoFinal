# Uso de IA

> **Estado: borrador generado con IA a partir de lo que consta en el repositorio** (`docs/bitacora-ia.md`, las evidencias y los pull requests). **Los tres integrantes deben leerlo, agregar lo que usaron y no quedó escrito, y aprobar su parte.** Las conclusiones de Alexa y de Chris (sección 7) son borradores en primera persona escritos con lo que consta en la bitácora: **cada quien las lee, las corrige y las aprueba o las reescribe con sus palabras**. Lo que está aquí es lo que se puede comprobar; no se agregó nada que no conste. Los lineamientos piden que este apartado diga **en qué se usó, qué funcionó, qué falló y cómo se verificó**.

## 1. Presentación

El equipo usó un asistente de IA (Claude) durante todo el desarrollo, con las reglas del apartado V de los lineamientos. La IA produjo borradores de código, pruebas, scripts, configuración y documentación; **las decisiones de diseño, la verificación y la responsabilidad de lo entregado son de cada integrante**. Cada uso que produjo algo integrado quedó en la bitácora, y los commits lo marcan con una línea «IA: …».

## 2. En qué se usó

Al 2026-12-06, `docs/bitacora-ia.md` tiene **92 filas**: 46 de Andrea, 23 de Alexa y 24 de Chris (una fila es de Alexa y de Andrea a la vez). De los 428 commits de `main`, 220 llevan la línea «IA: …» en su mensaje.

| Área | Qué se pidió a la IA | Nivel según los lineamientos |
|---|---|---|
| Base de datos (Alexa) | Esquema SQL, funciones y triggers, fragmentación y réplica, TLS, respaldos, datos sintéticos, monitoreo, mediciones | Con verificación |
| API y análisis en Python (Andrea) | Clases del dominio, JSON/CSV, limpieza con pandas, conexión a PostgreSQL y MongoDB, rutas de FastAPI, roles, CORS, criptografía, gráficas, Dockerfile y compose | Con verificación (la lógica, el SQL, las llaves y el código criptográfico) y libre (plantillas y comentarios) |
| App en Flutter (Chris) | Pantallas, navegación, formularios, MVVM, consumo de la API | Libre y con verificación |
| Infraestructura segura (Chris) | Reglas de firewall, SSH, VPN, proxy HTTPS, fail2ban | Con verificación |
| Seguridad y documentación (Andrea) | Hackeo ético (pruebas y escaneos), análisis de riesgos, marco legal, aviso de privacidad, este reporte | Con verificación; el análisis de riesgos y el marco legal **y las conclusiones se revisan y firman** por la persona antes de contar como entregados |

Qué **no** se hizo con IA: la defensa individual (se hace sin IA) y la aprobación de los pull requests (siempre la hace otra persona). Las llaves privadas de firma y las contraseñas se guardaron fuera del repositorio y no se pasaron a la IA.

## 3. Qué funcionó

- **Pruebas que dicen la verdad.** Para comprobar que las pruebas detectan errores, se **metieron fallas a propósito** en el código y se vio que las pruebas fallaran: 17 en B7, 17 en B8, 24 en B11, 26 en B14, 34 en B15 y 23 de 23 en B16 se detectaron (con las excepciones anotadas en la bitácora).
- **Probar contra el sistema real, no contra servicios falsos.** Al correr contra PostgreSQL y MongoDB de verdad aparecieron fallas que los servicios falsos no mostraban (ver sección 4). Las evidencias están en `docs/evidencias/`.
- **Un CI que de verdad bloquea.** El CI (`pip-audit`, `ruff`, `bandit` y `pytest` con cobertura mínima de 60 %) falló a propósito con 4000 funciones sin pruebas (28.02 %) y pasó con el código real (99.68 %); ver `docs/evidencias/b17_cobertura_falla.md`.
- **Revisión de dependencias.** Cada paquete e imagen de Docker se comprobó en su página oficial antes de usarlo (`docs/dependencias.md`), para no meter un paquete inventado o parecido.
- **Revisión por otra persona.** Todo cambio entró por un pull request aprobado por alguien distinto de quien lo escribió; las filas de la bitácora dicen qué revisó cada quien («Revisado por Andrea…» aparece en 23 filas).
- **La IA como segunda lectura del diseño.** En B19 la IA armó la tabla de 12 amenazas de la API y, al buscar la prueba de cada una, se halló que **no había límite de intentos de inicio de sesión** (hallazgo F-01), que se corrigió.

## 4. Qué falló

Lo que falló, ya sea porque la IA lo entregó mal o incompleto o por el proceso del equipo, y cómo se descubrió (todo consta en la bitácora, en una evidencia o en un pull request):

| Qué falló | Cómo se descubrió | Qué se hizo |
|---|---|---|
| B8: la primera versión de la limpieza perdía una fila mala idéntica a una buena, y se usaba `pandas.read_csv` con un comportamiento distinto al esperado | Las pruebas de la propia limpieza | Se corrigió y se dejó de usar `read_csv` ahí |
| B7: dos de 17 fallas metidas a propósito se escapaban (mensajes de error que revelaban la ruta del servidor) | La verificación con fallas a propósito | Se agregó una prueba |
| B11: un texto con `\x00` o un *surrogate* suelto no se rechazaba y podía terminar en un error 500 | Al probar contra la base real | Se corrigió en el dominio |
| B15: la herramienta que metía fallas leía código viejo (bytecode) y daba resultados falsos | Resultados que no cuadraban | Se corrigió la herramienta |
| B9: una prueba de integración suponía una base vacía; con los 100 000 usuarios de A13 fallaron tres | Andrea corrió las pruebas contra el laboratorio de Alexa (14 pasaron y una falló, y antes fallaron otras dos) | Se corrigieron las pruebas |
| D-02: con réplica síncrona y suscriptores caídos, el `COMMIT` esperaba sin límite aunque la conexión tenía `statement_timeout` | Prueba con PostgreSQL 16 y suscriptores inexistentes | Se agregó un plazo de 5 s que cancela la consulta y responde 503 |
| B18: una prueba con un token de 50 000 caracteres falló en Windows por el límite de 32 767 caracteres de las variables de entorno | Andrea corrió las pruebas en Windows | Se acortaron los identificadores de las pruebas |
| A17: una variable de PowerShell mal escrita en `respaldo.ps1` | Revisión del script | Se corrigió |
| C2: la primera corrida del CI falló por `ruff format` | El CI (`docs/evidencias/c2_ruff_falla.png`) | Se corrigió y pasaron los 3 jobs (`c2_ci_verde.png`) |
| Después de integrar #128 y #130, el workflow de CI de `main` quedó con un job vacío y otro mezclado, y el CI de `main` salía en rojo | Al revisar la rama principal | Se arregló en #145 |
| La cadena de pull requests C13 → C14 → C15 se integró en el orden equivocado y C14 y C15 no llegaron a `main` | Al comparar `main` con las ramas | Se abrió #146 para llevarlos |
| Un escaneo de OWASP ZAP imprimió en su registro el token de una cuenta de prueba del laboratorio, y la IA lo vio | Al revisar la salida | Se filtró el registro antes de guardar la evidencia, se comprobó con búsqueda que el token no está en el repositorio y se borró el archivo temporal; es una cuenta sintética de un laboratorio local, sin datos reales (`docs/seguridad/analisis-de-riesgos.md`, tabla de la IA como riesgo) |
| La IA afirmó que los lineamientos prohibían redactar el análisis de riesgos con su ayuda; en realidad dicen que no se permite hacerlo **sin revisión** | Al releer el texto de los lineamientos | Se corrigió y por eso los borradores de este tipo llevan la marca «pendiente de revisión» hasta que su autor/a los aprueba |
| A10: al correr la fase `suscribir` en las tres computadoras a la vez, los tres nodos se trabaron en círculo (cada `CREATE SUBSCRIPTION` espera a que el nodo del que copia termine sus transacciones, y esa transacción era su propia suscripción) | Al instalar los nodos reales de Alexa, Andrea y Chris; el entorno de la IA no lo podía mostrar | Se cancelaron y se corrieron en orden Norte, Centro y Sur, y se documentó en el README y en el script que esa fase va una por una |
| A17: una variable de PowerShell mal escrita en `respaldo.ps1`, que la IA no pudo correr en su entorno | Al respaldar el nodo Norte en una computadora y restaurarlo en otra | Se corrigió (`c7efb9c`) y se repitió |
| A19: la primera corrida del ensayo de falla falló porque el `.env` de Alexa había regresado a una versión vieja (faltaba `MONGO_PASS_API`) | Al correr `ensayo_a12.ps1` | Se recuperó la versión buena desde el historial de OneDrive y se recrearon los contenedores; las dos corridas siguientes salieron completas (`docs/evidencias/a19_ensayos.md`) |
| C11: la primera versión de `nodo.nft` usaba `flush ruleset` y borraba el NAT del DNS interno de Docker; la VPN dejó de resolver el centro. También se borraron por error el README, el compose y el `.gitignore` del nodo | Al aplicar las reglas en vivo | Se reemplazó solo la tabla `inet filtro` y se restauraron los archivos |
| C16: al probar fail2ban, el responsable se bloqueó a sí mismo (en modo `aggressive` cada intento fallido de SSH cuenta doble) | Durante la prueba, al sacar la evidencia | Se desbloqueó con `az vm run-command` y quedó una nota en `docs/registro-seguridad.md` |
| C17: Lynis leía la carpeta `db/` del repositorio, Suricata entraba en bucle por montar reglas en `/etc/suricata` y faltaba la capacidad `KILL` para que sshd limpiara sus procesos | Al correr todo en la VM y en el nodo | Las tres se corrigieron y se explican en `docs/hardening-ids.md` |
| C18: `publicar_web.sh` fallaba con zips hechos en Windows | Al publicar la web en la VM | Se corrigió el script |
| C19: el documento de pruebas por plataforma quedó con el borrador de Andrea pegado al actualizar la rama, y `docs/distribucion-app.md` citaba archivos de ejemplo que no existen | Al revisar el documento | Chris lo limpió y reescribió las filas solo con las capturas que existen |

Además, varias cosas **no se pudieron probar** en el entorno de la IA y la bitácora lo dice: los scripts de PowerShell (A14, A17), las pruebas con PostgreSQL y MongoDB reales en B14 y B16 al principio, y el escaneo de la VM de Azure, que sigue pendiente. Esos puntos se probaron después en los equipos del equipo o siguen pendientes; no se dan por hechos.

## 5. Cómo se verificó

1. **Pruebas automáticas** de cada cambio y el CI en cada pull request. Al 2026-12-06, la suite de la API da 2935 pruebas pasadas y 92 saltadas (las de integración, que necesitan los nodos del laboratorio) y `ruff` limpio.
2. **Fallas metidas a propósito** para comprobar que las pruebas las detectan (sección 3).
3. **Ejecución en el laboratorio** con PostgreSQL 16, MongoDB 7 y los 100 000 usuarios sintéticos de A13, y escaneos con nmap y OWASP ZAP; la evidencia está en `docs/evidencias/`.
4. **Documentación oficial y fuentes**: cada paquete y cada imagen de Docker, en PyPI o Docker Hub; el catálogo de especies de Alexa cita su fuente (la tabla G837 de la Universidad de Nebraska).
5. **Revisión por otra persona** en cada pull request, y revisión de cada integrante de lo suyo antes de abrirlo (las filas «Revisado por …» de la bitácora).
6. **Registro de decisiones** (`docs/registro-decisiones.md`) con contexto, alternativas, decisión y justificación con datos medidos, escrito por quien decide.
7. **Lo que queda sin verificar** se anota en la bitácora y en el informe correspondiente como pendiente; no se rellena.

## 6. Reglas que se siguieron y límites de este registro

- Los lineamientos prohíben compartir con la IA datos personales reales, contraseñas, llaves y certificados del proyecto. Lo que consta es que la llave privada de firma y su contraseña se guardaron fuera del repositorio sin pasarlas a la IA (D-06) y que los datos son sintéticos. Hay dos excepciones declaradas: el token de una cuenta de prueba de un laboratorio local (sección 4) y un incidente de Alexa, en el que un comando de la IA mostró en el chat la contraseña de la cuenta de reportes de su nodo (`PG_PASS_REPORTES`); se declaró en la bitácora, se evaluó como riesgo bajo porque esa cuenta solo lee vistas enmascaradas y solo entra por la VPN con TLS, y queda pendiente cambiarla en los 3 nodos después de la entrega. **Cada integrante debe confirmar que esto es cierto en lo suyo.**
- La bitácora registra los usos que produjeron algo integrado o influyeron en una decisión, no cada consulta, como piden los lineamientos (5.3).
- Algunas filas se normalizaron al final (formato, repetidas por una unión de ramas) sin cambiar su contenido; quien quiera comprobarlo puede ver el historial de `docs/bitacora-ia.md`.

## 7. Conclusiones

**Andrea.** La IA me ahorró tiempo al escribir código, pruebas, scripts y documentos, pero los errores que más importaron los encontraron las pruebas contra el sistema real, el escaneo y la revisión de otra persona, no la IA: el `COMMIT` sin límite, el `\x00` que daba un 500, la falta de límite de intentos de inicio de sesión y el CI roto en `main`. También se equivocó en cosas concretas, por ejemplo al afirmar algo sobre los lineamientos que no decían, y en dos ocasiones un dato sensible de laboratorio terminó visible en una conversación (el token de una cuenta de prueba en mi caso); por eso ahora filtro lo que sale de las herramientas antes de guardarlo y reviso con una búsqueda que no quedó nada en el repositorio.

Lo que haría distinto: ordenar mejor los pull requests desde el principio, porque encadenar uno sobre otro dejó fuera de `main` a C14 y C15 y hubo que corregirlo después. Lo que sí puedo hacer sin ayuda de la IA es explicar y modificar mi componente y diagnosticar una falla en la API.

**Alexa.** > Borrador en primera persona escrito con la bitácora (A1 a A20); Alexa lo aprueba o lo reescribe.

En la base de datos la IA me ahorró escribir SQL, scripts del laboratorio y documentación, pero las decisiones fueron del equipo y se apoyaron en datos medidos: la llave de fragmentación (D-01), los índices con la carga de 100 000 registros (D-05) y el costo de elegir consistencia sobre disponibilidad en la prueba de falla. Lo que más pesó fue correr todo en los nodos reales, porque ahí aparecieron cosas que el entorno de la IA no podía mostrar: al correr la fase `suscribir` en las tres computadoras a la vez los nodos se trabaron en círculo y la fase quedó documentada para correrse una por una; el script de respaldo tenía una variable de PowerShell mal escrita que solo salió al respaldar en mi computadora y restaurar en la de Andrea; y la primera corrida del ensayo de A19 falló porque mi `.env` había regresado a una versión vieja.

También me equivoqué con un secreto: un comando de la IA mostró en el chat el valor de `PG_PASS_REPORTES` porque lo confundió con un dato no secreto. Lo declaré en la bitácora, evalué el riesgo como bajo (la cuenta solo lee vistas enmascaradas y solo entra por la VPN con TLS) y desde entonces la IA solo me muestra el largo de las claves. Queda pendiente cambiar esa contraseña en los tres nodos después de la entrega, y MongoDB en los nodos reales, que hoy está solo en el laboratorio.

Lo que puedo hacer sin la IA es explicar mi componente y modificarlo: por qué la región es la llave, cómo se evita que haya dos primarios, qué costo tiene la réplica síncrona del directorio y cómo se lee el plan de ejecución de una consulta.

**Chris.** > Borrador en primera persona escrito con la bitácora (C1 a C21); Chris lo aprueba o lo reescribe.

En la app y en la infraestructura, la IA me ahorró escribir pantallas, formularios, Dockerfiles, reglas y guiones, pero no conocía el sistema real y lo que generó tuvo que compararse con él. En la app, los tipos de espacio, los tipos de alerta y la regla del próximo riego salieron distintos de los `CHECK` de la base y de `fn_proximo_riego`, y los corregí contra `db/01_esquema.sql` y `db/04_funciones.sql`. En la infraestructura, la primera versión del firewall con `flush ruleset` borró el NAT del DNS interno de Docker; al probar fail2ban me bloqueé a mí mismo; en C17 Lynis leía la carpeta `db/` del repositorio, Suricata entraba en bucle por el dueño de `/etc/suricata` y faltaba la capacidad `KILL` para sshd; y `publicar_web.sh` fallaba con zips hechos en Windows. Nada de eso lo vio la IA al escribirlo: salió al probar en la VM, en mi nodo y en el teléfono.

Las pruebas en las tres plataformas (C19) encontraron lo que las pruebas automáticas con una API falsa no podían ver: el registro respondía 503 porque un nodo de datos estaba fuera de la VPN. La llave de firma del APK y sus contraseñas no pasaron por la IA. Lo que queda pendiente es guardar el token cifrado en el dispositivo, las notificaciones opcionales (C20) y el escaneo de la VM de Azure, que el equipo decidió no hacer. Lo que puedo hacer sin la IA es explicar y modificar la app (capas, navegación, almacenamiento local) y el firewall, la VPN y el SSH de mi nodo.

Lo que sigue sin verificarse está dicho en la sección 4 y en los informes (la ronda de Azure, el IDOR con dos cuentas y el seguimiento del README por otra persona).

## 8. Bibliografía

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes, apartado V (uso de IA).
- `docs/bitacora-ia.md`, `docs/registro-decisiones.md`, `docs/dependencias.md` y `docs/evidencias/` del repositorio.
