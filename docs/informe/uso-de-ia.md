# Uso de IA

> **Estado: borrador generado con IA a partir de lo que consta en el repositorio** (`docs/bitacora-ia.md`, las evidencias y los pull requests). **Los tres integrantes deben leerlo, agregar lo que usaron y no quedó escrito, y firmar su parte.** Lo que está aquí es lo que se puede comprobar; no se agregó nada que no conste. Los lineamientos piden que este apartado diga **en qué se usó, qué funcionó, qué falló y cómo se verificó**.

## 1. Presentación

El equipo usó un asistente de IA (Claude) durante todo el desarrollo, como permiten los lineamientos (apartado V). La IA produjo borradores de código, pruebas, scripts, configuración y documentación; **las decisiones de diseño, la verificación y la responsabilidad de lo entregado son de cada integrante**. Cada uso que produjo algo integrado quedó en la bitácora, y los commits lo marcan con una línea «IA: …».

## 2. En qué se usó

Al 2026-12-06, `docs/bitacora-ia.md` tiene **80 filas**: 37 de Andrea, 21 de Alexa y 22 de Chris. De los 381 commits de `main`, 203 llevan la línea «IA: …» en su mensaje.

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
- **Revisión por otra persona.** Todo cambio entró por un pull request aprobado por alguien distinto de quien lo escribió; las filas de la bitácora dicen qué revisó cada quien («Revisado por Andrea…» aparece en 29 filas).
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

**Alexa.** (Alexa)

**Chris.** (Chris)

Lo que sigue sin verificarse está dicho en la sección 4 y en los informes (la ronda de Azure, el IDOR con dos cuentas y el seguimiento del README por otra persona).

## 8. Bibliografía

- Lineamientos del Proyecto Integrador, 7.º semestre, agosto–diciembre 2026, Universidad Autónoma de Aguascalientes, apartado V (uso de IA).
- `docs/bitacora-ia.md`, `docs/registro-decisiones.md`, `docs/dependencias.md` y `docs/evidencias/` del repositorio.
