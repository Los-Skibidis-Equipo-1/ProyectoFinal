# Registro de decisiones

Aquí anotamos las decisiones grandes del proyecto, con el motivo y los datos que usamos. Si una decisión cambia, no se borra: se agrega una nueva y la vieja queda marcada como reemplazada.

---

## D-01: Cómo se reparte y se replica la base de datos

- **Fecha:** 2026-11-27
- **Tarea:** A8 (Closes #8)
- **Hecha por:** Alexa y Andrea
- **Revisa:** Chris
- **Estado:** aceptada. Quedan mediciones y pruebas pendientes (sección 12); solo pueden cambiar cuál nodo escribe las tablas globales o, con A13, A16 y A18, el diseño de regiones.

### 1. Contexto

El sistema es de alcance nacional y guarda datos personales (nombre, correo, plantas y hábitos de cada persona). Con una sola base central pasarían tres cosas:

- Si cae ese servidor, cae todo el país.
- Todos los usuarios pagan la distancia al mismo servidor.
- Los datos personales de todo el país quedan juntos en un solo lugar.

Fragmentar por región resuelve esto: los datos de cada usuario viven cerca de él, una caída solo afecta a una región y cada nodo solo guarda los datos personales de su zona. Además es lo que piden los lineamientos (fragmentación y replicación entre nodos).

Tenemos tres equipos, así que son tres nodos y tres regiones: Norte, Centro y Sur.

### 2. Llave de fragmentación

Decidimos fragmentar con `PARTITION BY LIST (region_id)`, usando la **opción B** de regiones (reajustadas). Mueve Jalisco, Colima, Nayarit, Aguascalientes y San Luis Potosí a Norte y Puebla a Sur; Veracruz se queda en Sur.

Con el Censo 2020 (cifras en `db/02_datos_base.sql`) queda así:

| Región | Estados | Población | % |
|---|---|---|---|
| Norte | 15 | 44,757,715 | 35.5 |
| Centro | 8 | 45,883,947 | 36.4 |
| Sur | 9 | 35,372,362 | 28.1 |

La suma da 126,014,024, que es el total nacional del Censo 2020. Las cifras por estado todavía hay que revisarlas una por una contra INEGI (sección 12).

**Alternativas que descartamos**

- **Opción A, regiones geográficas sin reajustar** (la B sin mover los 6 estados). Con las cifras del archivo queda en 24.0 % Norte, 53.2 % Centro y 22.8 % Sur. Es la más fácil de explicar, pero Centro cargaría con más de la mitad del país y su nodo sería el cuello de botella.
- **Fragmentar por hash de `usuario_id`.** Reparte perfecto, pero se pierde la localidad: las consultas por región (Q10 y Q12 de A1) tendrían que preguntarle a los tres nodos, ya no se puede explicar con un mapa y no ayuda con la protección de datos por zona. Además obligaba a rehacer A3 a A7 y las 97 pruebas, porque todas las llaves y particiones están pensadas para `region_id`.

**Por qué B**

- **Flexibilidad.** La región de cada estado es un dato (columna `estado.region_id`), no algo fijo en el código. Si más adelante hay que mover un estado, se cambia esa columna y se reubican las filas de ese estado, sin rediseñar el esquema.
- **Localidad de los datos.** El usuario, sus plantas, sensores, cuidados y alertas quedan juntos en el mismo nodo, y las llaves foráneas compuestas `(region_id, ...)` lo obligan.
- **Consultas por región.** Q10 y Q12, que filtran por región, tocan una sola partición. Con hash tocarían las tres.
- **Se explica con geografía.** "Estos estados van a este nodo" se entiende sin ser experto en bases de datos.

### 3. Cómo se replican los fragmentos

Decidimos usar **replicación lógica de las particiones, con failover manual** (con script), en anillo: Norte → Centro → Sur → Norte. Cada nodo tiene su partición para leer y escribir, y además una copia de solo lectura de la partición del nodo anterior.

Si se cae un nodo, su copia está en el siguiente del anillo, y ahí se promueve a mano.

**Cómo es la promoción.** Un script (`promover.sh`) comprueba que al menos 2 de los 3 nodos ven caído al nodo en cuestión y solo entonces habilita la escritura en la copia y cambia en la API cuál es el nodo activo de esa región.

**Cuando el nodo caído regresa.** Arranca en solo lectura, se vacía su partición y se vuelve a suscribir con `copy_data` para ponerse al día. Vaciar la partición descarta lo que no alcanzó a replicarse antes de la caída: es la misma pérdida que declaramos en la sección 8, solo que aquí tiene nombre. Cuando termina de ponerse al día **se queda como copia**; volver a ser el primario de su región es un cambio planeado (el mismo script, en un horario que acordemos), no algo automático, para no provocar otro corte sin necesidad. Ese procedimiento es el que se muestra en A12.

**Alternativa que descartamos: una instancia por región con réplica física y Patroni.** Tiene elección automática de primario, pero cada equipo correría dos instancias de PostgreSQL, un miembro de etcd, MongoDB y el contenedor de seguridad sobre Docker Desktop y WSL2. etcd necesita latencia estable, y con equipos en casa, Wi-Fi y una VPN en estrella pasando por Azure, un timeout mal calibrado provoca elecciones falsas justo cuando más estorban. Además A19 pide dos ensayos seguidos sin tropiezos, y menos piezas ayudan. Si hubiera infraestructura estable, Patroni seguiría siendo la mejor opción.

### 4. Quién escribe las tablas globales

Las tablas globales son `region`, `estado`, `especie` y `directorio_correo`. Un solo nodo las escribe y los otros dos se suscriben. Casi no cambian (menos el directorio), así que no justifica tener varios escritores y arriesgar conflictos.

El nodo escritor se elige con estos criterios, en este orden:

1. **Disponibilidad:** más horas encendido al día, y por cable antes que por Wi-Fi.
2. **Latencia a Azure por la VPN:** menor promedio y menor variación.
3. **Desempate:** el nodo cuyo responsable puede intervenir más rápido si algo falla.

| Nodo | Horas encendido | Cable / Wi-Fi | Ping promedio | Ping máx. | Pérdida |
|---|---|---|---|---|---|
| Norte | pendiente | pendiente | pendiente (C9) | pendiente | pendiente |
| Centro | pendiente | pendiente | pendiente (C9) | pendiente | pendiente |
| Sur | pendiente | pendiente | pendiente (C9) | pendiente | pendiente |

**Escritor elegido:** pendiente de llenar la tabla. La latencia depende de que Chris termine la VPN (C9).

### 5. Replicación síncrona solo para el directorio

Todo se replica de forma asíncrona, menos `directorio_correo`. Ahí configuramos `synchronous_standby_names = 'ANY 1 (...)'` con los dos suscriptores y dejamos `synchronous_commit = local` por defecto. Las transacciones que escriben el directorio hacen `SET LOCAL synchronous_commit = on`, y así esperan a que al menos un suscriptor confirme.

Lo hicimos así por esto: la llave primaria del escritor ya impide que un correo se registre dos veces. Lo que evita la replicación síncrona es **perder una reserva ya confirmada si el escritor se cae**. Si se pierde, después del cambio de escritor el mismo correo se podría registrar otra vez en otra región, y eso rompe el login. Pagar la espera ahí sale barato porque solo se escribe al registrarse o borrar cuenta.

**Si se caen los dos suscriptores:** las escrituras al directorio se quedan esperando. La API pone un timeout y responde 503 en registro y baja de cuenta. El login y todo lo demás siguen funcionando porque solo leen. No bajamos la sincronía automáticamente: preferimos no dejar registrar usuarios un rato a arriesgar un directorio inconsistente. Si el timeout corta una espera, la fila puede haberse guardado localmente sin confirmación; esa fila la limpia la revisión de huérfanas (sección 6).

### 6. Directorio de correos

**Alta de usuario**

1. La API genera el `usuario_id` (UUID).
2. Reserva el correo en el directorio (`correo_hmac`, `region_id`, `usuario_id`), con escritura síncrona.
3. Crea el usuario en el nodo de su región.
4. Si el paso 3 falla, borra la reserva del paso 2.

**Baja de usuario:** el orden es el inverso. Primero se borra el usuario en su región y al final su fila del directorio. Así, si algo falla a la mitad, lo que sobra es una reserva sin usuario y no un usuario que no se puede encontrar.

**Login desde otro nodo:** el directorio llega a los otros nodos de forma asíncrona, así que un usuario recién registrado puede tardar unos segundos en poder iniciar sesión desde un nodo distinto al del registro. Lo aceptamos.

**Filas huérfanas.** Para poder saber qué tan vieja es una reserva, se agregará a `directorio_correo` la columna `fecha_reserva timestamptz NOT NULL DEFAULT now()`. Es un cambio a A3 y se hace en A9 o A11. Una tarea periódica en cada nodo **detecta** dos casos:

- Fila del directorio con la región de ese nodo y sin usuario correspondiente en su partición. Si su `fecha_reserva` tiene más de unos minutos, es una reserva que quedó a medias.
- Usuario sin fila en el directorio. No debería pasar con este orden, así que no se arregla solo: se reporta para revisarlo a mano.

Cada nodo es suscriptor del directorio, así que **no borra en su copia** (se desincronizaría). Las reservas huérfanas se borran en el nodo que escribe las globales, y de ahí se replican.

### 7. MongoDB

Decidimos usar **un MongoDB independiente por región**, sin réplica entre ellos y **sin llave de sharding**. No hace falta repartir una colección entre nodos porque cada región ya tiene su propia instancia. Aun así el volumen no es chico: A1 estima 14.4 millones de lecturas al día en el escenario de diseño, así que el TTL importa para el almacenamiento.

Las lecturas se consultan por sensor y por planta en un rango de fechas, así que los índices son:

- `{ sensor_id: 1, timestamp: -1 }` para pedir las últimas lecturas de un sensor.
- `{ planta_id: 1, timestamp: 1 }` para las gráficas por planta y rango de fechas (Q9).
- Índice TTL sobre `timestamp` para que las lecturas viejas se borren solas (el plazo exacto se fija en A15).

Usamos `timestamp`, igual que en `requerimientos.md`.

**Si se cae el nodo:** la API reintenta unas pocas veces (por ejemplo 3 intentos en unos 30 segundos). Si sigue caído, esa lectura se pierde. No hacemos una cola persistente: son lecturas de sensores caseros con expiración, y una lectura faltante se compensa con la siguiente. Como la API actualiza `planta.humedad_actual` solo después de guardar en MongoDB, una lectura perdida tampoco deja datos a medias en PostgreSQL.

### 8. Tabla CAP

| Pieza | Postura | Qué pasa en una partición o caída |
|---|---|---|
| Fragmentos de PostgreSQL | CP | Cada región tiene un solo nodo que escribe. Si ese nodo queda aislado, se prefiere no aceptar escrituras de esa región antes que escribir en dos lados. |
| `directorio_correo` | CP | Escritura síncrona con `ANY 1`. Si no hay a quién confirmarle, no se escribe. |
| Tablas globales (resto) | CP al escribir, lectura local | Un solo escritor. Cada nodo puede seguir leyendo su copia, aunque tenga un pequeño retraso. |
| MongoDB (lecturas de sensores) | AP, consistencia eventual | Cada nodo acepta las lecturas de los sensores sin coordinarse con nadie. No hay réplica, así que si el nodo cae, lo que no se guardó se pierde (sección 7). |

**Qué evita que haya dos primarios de una misma región.** Con failover manual no hay quórum automático, y no lo vamos a presentar como si lo hubiera. Lo que lo evita es el procedimiento:

- La API solo escribe en el nodo que tiene marcado como activo para esa región, y esa marca vive en un solo lugar (la API, en Azure). Si Azure está caído, nadie escribe, y por lo tanto no se crean dos primarios.
- `promover.sh` exige que al menos 2 de 3 nodos vean caído al nodo antes de promover. Eso imita el quórum de 2 de 3, pero lo aplica un script, no el motor.
- El nodo que regresa arranca con `default_transaction_read_only = on` y no vuelve a escribir hasta ser resincronizado. Ojo: esto es una protección contra errores, no una barrera, porque cualquier sesión puede hacer `SET default_transaction_read_only = off` o `SET TRANSACTION READ WRITE`. Lo que de verdad evita escrituras es la marca única en la API, junto con RLS (sección 9).

**Concesión: la API en Azure es un punto único de falla para las escrituras.** Es el mismo argumento de arriba visto desde el otro lado: como todo pasa por una sola API, no hay dos primarios, pero si Azure se cae (o se acaba el crédito), no se escribe en ninguna región. Los nodos siguen vivos, pero sin API nadie les escribe.

**Pérdida posible de escrituras.** Como la replicación es asíncrona, lo que el nodo primario alcanzó a confirmar pero no a mandar al suscriptor se pierde si el primario cae para siempre (RPO mayor que cero). Esto no pasa en el directorio, que es síncrono. Durante las pruebas de A12 vamos a medir el retraso de replicación para poner un número aquí.

### 9. Protección de la copia del anillo

Las particiones que son copia de otro nodo no deben recibir escrituras de la API, porque se desincronizarían. Esto **todavía no está implementado**; se agregará en A11, con dos capas:

1. **Permisos sobre las particiones copia:** a `plantas_app` se le quitarán INSERT, UPDATE y DELETE (en `db/06_roles.sql`), y se le dejará solo SELECT. Esto bloquea el acceso directo a la partición.
2. **Row Level Security en la tabla padre.** En PostgreSQL, un INSERT que entra por la tabla padre se revisa con los permisos del padre, no de la partición, así que el REVOKE solo no basta. Se agregarán dos políticas en cada tabla fragmentada:
   - **SELECT:** deja a `plantas_app` leer todas las filas, incluidas las copias. Hace falta porque al activar RLS todo lo que no tenga política queda bloqueado, incluso las lecturas, y sin esta la API dejaría de ver datos.
   - **INSERT, UPDATE y DELETE:** solo deja escribir filas cuyo `region_id` esté en la lista de regiones locales.

   La región local se guarda con `ALTER DATABASE plantas SET app.region_local = '1'` (el valor que corresponda a cada nodo). Después de una promoción el nodo atiende dos regiones, la suya y la del nodo caído, así que el valor es una **lista**, por ejemplo `'2,1'`, y la política la compara así: `region_id = ANY (string_to_array(current_setting('app.region_local'), ',')::smallint[])`.

La suscripción no se ve afectada, porque aplica los cambios como dueña de las tablas y no pasa por la política (no se usa `FORCE ROW LEVEL SECURITY`). Las vistas de A7 tampoco, porque consultan como dueñas, y los triggers de auditoría tampoco, porque son `SECURITY DEFINER`. `promover.sh` agrega la región del nodo caído a la lista al promover y la quita cuando el nodo regresa; como el `ALTER DATABASE` solo aplica a conexiones nuevas, el script también tiene que hacer que la API reconecte.

En A11 se probará que un INSERT por la tabla padre con el `region_id` de otra región falle.

### 10. Plan si se cae el nodo que escribe las globales

Un suscriptor pasa a ser escritor, a mano:

1. Confirmar que el escritor de verdad está caído (mismo criterio de 2 de 3 que en `promover.sh`).
2. En el suscriptor elegido, crear la publicación de las tablas globales.
3. En el otro suscriptor, apuntar la suscripción al nuevo escritor sin volver a copiar los datos. **Ojo:** el nuevo escritor tiene su propio slot de replicación, así que esto puede saltarse o repetir cambios. Se prueba en A12 y, si falla, se vuelve a suscribir con `copy_data`.
4. Cambiar en la API el nodo que escribe las globales y reconfigurar el `ANY 1` del directorio.
5. Cuando el viejo escritor regrese, se vuelve suscriptor y se pone al día; no vuelve a ser escritor sin una decisión del equipo.

Mientras tanto, la app sigue leyendo catálogo y directorio en cada nodo; solo se detienen los registros nuevos.

### 11. Criterios de revisión

Usamos dos criterios, porque responden preguntas distintas.

**(a) Validar el generador (A13).** A13 asigna los 100,000 registros a los estados en proporción a su población. Si el porcentaje real de algún fragmento se desvía **más de 1 punto porcentual** del porcentaje de población de su región, el generador tiene un error. La razón: con 100,000 filas, el ruido normal del muestreo es de unos 0.15 puntos (raíz de p(1−p)/n con p cerca de 0.36). Un punto son más de 6 veces ese ruido, así que una desviación mayor no es casualidad. Este criterio no dice nada del diseño de las regiones, porque los datos ya salen proporcionales a la población por construcción.

**(b) Revisar las regiones.** Si la parte de carga de un nodo pasa de **40 %** del total, se revisa el diseño de las regiones. Con la opción B, la región más grande tiene 36.4 % de la población, así que hay margen de unos 3.6 puntos antes de llegar al umbral. La carga se mide de tres formas: filas por fragmento, crecimiento de almacenamiento (A16) y tiempos de consultas (A18).

### 12. Pendientes

- **Población:** verificar contra INEGI las cifras por estado de `db/02_datos_base.sql` (el total ya coincide).
- **Opción A:** confirmar con una consulta los porcentajes de la sección 2.
- **Latencia a Azure:** ping por la VPN desde cada computadora. Depende de C9 (Chris).
- **Disponibilidad:** horas encendida por día y cable o Wi-Fi en cada computadora.
- **Escritor de las globales:** elegir con la tabla de la sección 4 cuando estén esas mediciones.
- **`fecha_reserva` en el directorio:** cambio a A3, se hace en A9 o A11.
- **RLS y permisos de la copia del anillo:** se implementan y prueban en A11.
- **Retraso de replicación y cambio de suscripción:** se miden y prueban en A12.
- **Borrado de datos personales (B20):** Andrea y Alexa deben decidir si al cancelar cuenta se borra o se anonimiza, y qué queda en la auditoría local. Hoy el esquema borra en cascada.
- **Confirmación final:** la medición de A13 y la carga de A16 y A18 confirman o corrigen la opción B.

---

## D-02: Controlador de PostgreSQL y reglas de la capa de datos

- **Fecha:** 2026-12-01
- **Tarea:** B9 (Closes #29)
- **Hecha por:** Andrea, con ayuda de IA (ver `docs/bitacora-ia.md`)
- **Revisa:** Alexa
- **Estado:** aceptada. El pendiente de la sección 4 se resolvió en B10.

### 1. Decisión

La API usa **psycopg 3** (`psycopg[binary]==3.3.9`) a través de la interfaz estándar DB-API 2.0, que es lo que pide el issue B9. El código está en `api/plantas/datos/postgres.py` (conexión, transacciones y traducción de errores) y `api/plantas/datos/repositorio.py` (consultas).

### 2. Por qué psycopg 3

- Es la versión vigente del controlador y manda los parámetros al servidor por separado del texto SQL, así que los datos del usuario nunca se mezclan con la consulta.
- Sus errores traen el código SQLSTATE y el nombre de la restricción violada. Con eso se distingue un correo repetido (`23505` en la restricción del correo) de cualquier otro error único, y se traducen los errores de A5 (`P0002`, `23514`) a nuestras excepciones.
- `[binary]` incluye la biblioteca de PostgreSQL ya compilada: en Windows con Python 3.13 no hay que instalar PostgreSQL ni un compilador.
- **Alternativas descartadas:** `psycopg2` es la versión anterior del mismo proyecto, y para código nuevo conviene la vigente. `asyncpg` tiene su propia interfaz y no sigue DB-API 2.0.

### 3. Reglas de la capa de datos

1. **Todo con parámetros.** Cada `execute` recibe una constante `SQL_*` del módulo y los valores aparte. Una prueba (`tests/datos/test_sql_revision.py`) lee el código de todo el paquete y falla si alguien arma SQL con f-strings, `+`, `%` o `.format`.
2. **Una operación, una transacción.** `transaccion()` hace `commit` si todo salió bien y `rollback` si algo falló a la mitad. Las pruebas con PostgreSQL de verdad comprueban que un error a medias no deja filas ni registros de auditoría.
3. **Todo fija `app.usuario_id`.** Al abrir la transacción se manda `set_config('app.usuario_id', <uuid>, true)`: el UUID se valida antes y viaja como parámetro. El `true` limita el valor a la transacción, así que una conexión reutilizada no hereda el usuario anterior. El trigger de auditoría (A6) lo copia a `auditoria.usuario_app`. La única excepción son las transacciones declaradas `solo_lectura`, que PostgreSQL no deja escribir.
4. **Toda consulta a una tabla fragmentada filtra por `region_id`** (usuario, planta, sensor, cuidado, alerta). La misma prueba automática lo revisa en cada constante `SQL_*`, también las que agreguen B10 y B11.
5. **Los errores se traducen y no se copian.** El texto de PostgreSQL puede traer nombres de tablas o datos personales, así que a la excepción solo pasa el código SQLSTATE y el nombre de la restricción.
6. **Límites de tiempo en el servidor:** 5 s para conectar, 10 s por consulta, 5 s esperando un bloqueo y 15 s de transacción abierta sin actividad. Un nodo que no responde, que quedó en solo lectura (A12) o sin conexiones libres es `NodoNoDisponible` (503).
7. **Dirección de cada nodo.** `NODO_*_HOST` es la dirección que los nodos usan entre sí (`pg-norte`, dentro de Docker; la usan los scripts de A11 y A12). Si la API corre en otro lado, por ejemplo en tu computadora con el laboratorio, se le da la suya en `API_NODO_*_HOST` y `API_NODO_*_PUERTO`. Sin ellas usa `NODO_*_HOST` y el puerto 5432.

### 4. Lo que apareció al probar contra PostgreSQL 16

**El `COMMIT` del directorio puede esperar sin límite.** En una prueba con PostgreSQL 16 de un solo nodo, con `synchronous_standby_names` apuntando a dos suscriptores que no existían, un `COMMIT` que escribe en `directorio_correo` quedó esperando más de dos minutos aunque la conexión tenía `statement_timeout` de 10 s. Es el caso «se caen los dos suscriptores» de D-01 sección 5, y ahí dijimos que *la API pone un timeout y responde 503*. Esa promesa no la cumple PostgreSQL por sí solo: hay que ponerla en la API.

**Resuelto en B10.** `transaccion(..., plazo_commit=5)` arma un temporizador que, si el `COMMIT` sigue esperando, cancela la consulta desde otro hilo (`conexion.cancel()`) y lanza `DirectorioNoDisponible`, que la API responde como 503 con `Retry-After`. La transacción ya está confirmada en el nodo, solo falta la confirmación de un suscriptor; por eso el registro, si falla después, **borra la reserva** (`ServicioDeCuentas._liberar_reserva`) y, si tampoco puede, la deja para la revisión de huérfanas (D-01 sección 6). Probado con dos suscriptores inexistentes en PostgreSQL 16 (prueba opcional `PLANTAS_PRUEBAS_SUSCRIPTORES_CAIDOS`, que exige que los otros dos nodos estén detenidos).

### 5. Pendientes

- **Baja de cuenta:** cuando exista la ruta (no está en B10), debe usar el mismo plazo del `COMMIT`.
- **Conexiones:** hoy cada petición abre y cierra la suya, y `plantas_api` permite 50 a la vez. Si la carga lo pide se agrega un pool (`psycopg_pool` es un paquete aparte y se verificaría en `docs/dependencias.md`).
- **Otras restricciones únicas** (por ejemplo, un sensor repetido) salen hoy como `ErrorDeBaseDeDatos` (503). Cuando haya rutas de sensores se agrega una excepción de conflicto (409).

---

## D-03: Sesiones, roles, CORS y validación de entradas de la API

- **Fecha:** 2026-12-01
- **Tareas:** B10 (Closes #30) y B11 (Closes #31)
- **Hecha por:** Andrea, con ayuda de IA (ver `docs/bitacora-ia.md`)
- **Revisa:** Alexa
- **Estado:** aceptada, con los pendientes de la sección 5.

### 1. Quién es quién en cada petición

- Todas las rutas, salvo `/salud`, `/registro` y `/sesion`, exigen `Authorization: Bearer <token>`. Un token ausente, mal formado, vencido o con la firma de otra llave da **el mismo 401** con el mismo texto.
- La **región y el usuario salen del token**, nunca de la ruta ni del cuerpo. Un cuerpo con `usuario_id` o `region_id` se rechaza (422) y una planta o alerta ajena responde igual que una inexistente (404).
- Iniciar sesión con un correo desconocido, una contraseña mala o una cuenta desactivada da la misma respuesta y se hace el mismo cálculo de hash, para que el tiempo no delate qué correos existen.
- El correo se normaliza (minúsculas, sin espacios) **antes** del HMAC, así que `ANA@Example.com` y ` ana@example.com ` son la misma cuenta.

### 2. Roles

- Hay dos roles, `usuario` y `admin` (restricción de la base). Las rutas `/admin/...` piden `admin`.
- **El rol del token no basta.** El token dura 7 días y no se revoca (decisión de B6), así que en cada ruta de administración se **vuelve a leer la cuenta en la base**: si hoy ya no es admin, 403; si está desactivada o borrada, 401. Un usuario común (según su token) recibe 403 sin que se toque la base.
- **No hay ruta para cambiar roles.** Hacer administrador a alguien se hace con la cuenta `plantas_admin` en la base. Así ninguna falla de la API puede ascender a nadie.
- Un administrador puede activar o desactivar cuentas de cualquier región (abre el nodo de esa región) y **no puede desactivar la suya**. Cada cambio queda en `auditoria` con el administrador como `usuario_app`.

### 3. CORS

- Se permite **solo** el origen de la web desplegada (`CORS_ORIGENES`, el dominio de Azure) y, si `API_ENTORNO=desarrollo`, `http://localhost` y `http://127.0.0.1` con cualquier puerto. Sin configuración no se permite ninguno.
- El origen se compara **completo y exacto**: sin comodines, sin subdominios, sin diagonal final. Fuera de localhost debe ser `https`. Un valor dudoso en la configuración **impide arrancar** la API.
- No se permiten credenciales de navegador (no hay cookies: el token va en la cabecera), solo `GET`, `POST` y `PATCH`, y solo las cabeceras `Authorization` y `Content-Type`.
- CORS no sustituye al token. Protege al usuario de otras páginas web; un programa o `curl` lo ignora.

### 4. Validación de entradas

- **NoSQL.** Los esquemas de entrada son estrictos: sin conversión de tipos y sin campos de más. Un `{"$ne": ""}` donde va un texto, un número o un booleano da 422 y no llega a ningún servicio.
- **SQL.** Ningún valor del cliente se pega a una consulta: todo viaja como parámetro (D-02, regla 1, vigilada por una prueba automática). Un apellido como `O'Brien` es válido y se guarda tal cual.
- **Respuestas de error.** El 422 solo dice qué campo falló y el tipo de falla, **sin repetir lo enviado** (una contraseña mal formada no sale en la respuesta ni en los registros). Los errores de infraestructura y los inesperados responden 503 o 500 con un texto fijo.
- **Caracteres.** Los textos no pueden llevar caracteres de control (como `\x00`, que PostgreSQL no guarda, o `\x1b`) ni surrogates sueltos (que no se pueden codificar en UTF-8). Se permiten saltos de línea, tabuladores, acentos y emojis. Esto se encontró al probar contra la base real: sin la regla, un `\x00` podía terminar en un 500.
- **Tamaño.** El cuerpo no puede declarar más de 64 KiB (413). Cada texto tiene además su largo máximo.

### 5. Pendientes y límites conocidos

- **Dominio de la web.** `CORS_ORIGENES` queda con un valor de ejemplo hasta que Chris diga cuál es el dominio de Azure de la web desplegada. Hasta entonces solo funciona `API_ENTORNO=desarrollo`.
- **Sin revocación.** Una cuenta desactivada no puede iniciar sesión, pero un token que ya tenía sigue valiendo en las rutas que no son de administración hasta que venza (7 días). Si se quiere cortar al instante, el cambio es leer `activo` en cada petición (una consulta más por petición).
- **Sin límite de intentos.** No hay límite de intentos de inicio de sesión ni de registro por dirección o por correo. Conviene agregarlo antes del uso real (por ejemplo, en el servidor que va delante de la API).
- **Tamaño sin `Content-Length`.** El tope de 64 KiB mira la cabecera `Content-Length`; una petición en trozos (`chunked`) sin tamaño debe frenarla el servidor de enfrente.
- **Un correo repetido se avisa (409).** Eso deja ver si un correo ya tiene cuenta. Se aceptó porque es lo que espera quien se registra; el límite de intentos de arriba lo acota.
- **Baja de cuenta** y **cambio de contraseña** no están todavía.

## D-04: WireGuard de los nodos dentro del contenedor de seguridad (C9)
Fecha: 2026-12-02 · Responsable: Christopher Jáuregui · Participantes: Andrea Pérez, Alexa Sánchez · Issue: #50

Contexto

La VPN en estrella (C9) tiene su centro en la VM de Azure, en un contenedor. En cada laptop había que decidir dónde corre el cliente de WireGuard. Las laptops usan Windows con Docker Desktop (WSL2), el profesor de Seguridad aprobó trabajar solo con contenedores y cada nodo ya tiene un contenedor Linux de seguridad con SSH solo con llaves (C10).

Alternativas
	A. En el contenedor de seguridad	B. En Windows (app oficial de WireGuard)
Lineamientos (servicios en contenedores, servidores Linux)	Se cumple	El nodo depende de Windows
Firewall del nodo (C11)	nftables en Linux protege SSH y las bases juntos	Habría que usar el firewall de Windows
Bases de datos	Comparten la red del contenedor (network_mode: "service:seguridad")	Docker publica sus puertos en Windows
Dificultad	Mayor: requiere NET_ADMIN y ajustar el compose del nodo	Menor: instalar la app
Riesgo	Que WSL2 no soporte WireGuard	Casi ninguno técnico
Decisión

Opción A: WireGuard corre dentro del contenedor de seguridad de cada nodo, con la capacidad NET_ADMIN. El centro corre en su propio contenedor en la VM (vpn-centro).

Justificación (con datos medidos)
Prueba previa: en Docker Desktop se pudo crear la interfaz WireGuard dentro de un contenedor (ip link add wg0 type wireguard → WIREGUARD_OK), así que el riesgo de la opción A quedó descartado antes de implementarla.
Resultado: los tres nodos se conectaron y cada uno hace ping a los otros dos y al centro (docs/evidencias/c9_ping_3Zonas.txt), con ttl=63 entre nodos, lo que confirma el paso por el centro.
Seguridad: el contenedor de seguridad queda como la única puerta del nodo (SSH, VPN y, en C11, el firewall), y no se abre ningún puerto en las casas.
Costo aceptado: la latencia entre nodos es de ~336 ms (Sur → Centro), el doble que hacia Azure, porque todo pasa por Chile Central.
Consecuencias
Las bases de cada nodo deben unirse a la red del contenedor de seguridad para ser alcanzables por la VPN (coordinar con A10).
La API en la VM debe compartir la red de vpn-centro para llegar a 10.10.0.x.
Si se cambia a la opción B, las llaves y las IP siguen sirviendo; solo cambia dónde corre el cliente.

## D-05: Índices con la carga real (A18) y confirmación de las regiones de D-01

- **Fecha:** 2026-12-03
- **Tarea:** A18 (Closes #18), con datos de A13 y A16
- **Hecha por:** Alexa, con ayuda de IA (ver `docs/bitacora-ia.md`)
- **Revisa:** Andrea (punto 4, porque toca la API) y Chris
- **Estado:** propuesta. Los tiempos son medidos; las decisiones las confirma el equipo al revisar el PR.

### 1. Cómo se midió

- Laboratorio de 3 nodos en la computadora de Alexa (`db/lab/iniciar_lab.ps1 -Datos`), con los 100 000 usuarios de A13. Cada nodo tiene su región y la copia del anillo.
- Cada consulta de A1 (las de `db/tests/a4_consultas.sql`) se corrió con `EXPLAIN (ANALYZE, BUFFERS)` 8 veces. La primera no cuenta, porque calienta la caché; se reporta la **mediana** de las otras 7.
- Cada consulta se midió dos veces: **con índices** y **sin índices**. «Sin índices» quiere decir que el planificador tiene prohibido usarlos (`enable_indexscan`, `enable_bitmapscan` y `enable_indexonlyscan` en `off`): así se ve cuánto aporta cada índice sin borrarlo.
- Los parámetros son el peor caso de los datos: el usuario con más plantas, el usuario con más alertas pendientes y la planta con más cuidados.
- Q8 y Q9 (MongoDB) se midieron igual. Para el caso sin índice se usó `hint({$natural: 1})`, que obliga a recorrer toda la colección.
- Evidencias: `docs/evidencias/a18_explain_<nodo>.txt`, `a18_mongo_<nodo>.txt` y `a16_despues_a13.md`.

### 2. Tiempos medidos (mediana, en milisegundos; rango entre los 3 nodos)

| Consulta | Con índices | Sin índices | Cuántas veces más rápida | Planear | Índice que usa |
|---|---|---|---|---|---|
| Q1 iniciar sesión (directorio) | 0.008 – 0.009 | 5.5 – 5.7 | 630 – 710 | 0.01 – 0.02 | `directorio_correo_pkey` |
| Q2 plantas de un usuario | 0.010 – 0.011 | 3.7 – 4.9 | 340 – 480 | 0.07 | `idx_planta_usuario` |
| Q3 detalle de planta y especie | 0.017 – 0.019 | 3.7 – 4.9 | 190 – 290 | 0.11 – 0.13 | llaves primarias |
| Q4 historial de cuidados | 0.012 – 0.013 | 13.8 – 15.9 | 1 060 – 1 330 | 0.06 – 0.07 | `idx_cuidado_planta_fecha` |
| Q5 último riego por planta | 0.058 – 0.069 | 76 – 122 | 1 100 – 2 100 | 0.27 | `idx_cuidado_riego` (solo lee el índice) |
| Q6 alertas pendientes | 0.025 – 0.068 | 5.5 – 11.2 | 160 – 280 | 0.17 – 0.48 | `idx_alerta_pendiente` |
| Q7 buscar especie | 0.021 – 0.024 | 0.020 – 0.023 | 1 (igual) | 0.02 | ninguno: recorre las 38 especies |
| Q10 plantas fuera de rango | 6.7 – 9.7 | 10.0 – 15.2 | 1.5 | 0.17 – 0.24 | `idx_planta_lectura_activa` |
| Q8 últimas lecturas de un sensor (Mongo) | 0 | 12 – 15 | revisa 100 documentos en vez de 26 900 – 36 600 | — | `sensor_id_1_timestamp_-1` |
| Q9 lecturas de una planta en un día (Mongo) | 0 – 1 | 13 – 18 | revisa 97 – 194 en vez de todos | — | `planta_id_1_timestamp_1` |

### 3. Decisiones

1. **Se quedan los índices de A4 y A15 tal como están; no se agrega ninguno.** Con la carga real, todas las consultas que la app hace por persona (Q1 a Q6, Q8 y Q9) tardan menos de 0.07 ms, y ningún plan con índices recorre una tabla grande. Sin los índices, la peor (Q5) tarda hasta 122 ms. Q5 revisa el índice solo en la partición de su región: las otras dos aparecen en el plan como «never executed».
2. **El índice de trigramas de Q7 (`idx_especie_nombre_trgm`) se queda, aunque hoy no se usa.** Con 38 especies, PostgreSQL decide que es igual de rápido revisar el catálogo completo (0.02 ms). El índice ocupa 32 kB y solo cuesta al escribir en `especie`, que casi nunca cambia. En A4, con más especies de prueba, sí se usó. Si el catálogo crece a cientos de especies, PostgreSQL lo empezará a usar solo. *Alternativa que el equipo puede elegir:* quitarlo de `db/03_indices.sql` y de la prueba de A4.
3. **Q10 se vuelve a medir con lecturas reales (B15).** El índice solo la hace 1.5 veces más rápida porque en A13 todas las «últimas lecturas» se generaron dentro de 3 horas, así que la ventana de 2 horas atrapa a casi todas las plantas con sensor (8 707 a 11 318 filas). Con sensores reales, que dejan de reportar en momentos distintos, la ventana es más selectiva y el índice parcial ayuda más.
4. **Para la API (Andrea, D-02): no hace falta cambiar nada, pero conviene saberlo.** En casi todas estas consultas, *planear* tarda más que *ejecutar* (por ejemplo, Q6: 0.17 ms planeando y 0.03 ms ejecutando). psycopg 3 ya prepara del lado del servidor una consulta que se repite (a partir de la quinta vez, por omisión), así que la API se ahorra ese tiempo en las rutas frecuentes. No hay que desactivar esa opción.

### 4. Confirmación de las regiones (D-01, sección 11 b)

D-01 pide revisar el diseño de regiones si algún nodo pasa de **40 %** de la carga, medida de tres formas:

| Medida | Norte | Centro | Sur | ¿Pasa de 40 %? |
|---|---|---|---|---|
| Filas de su región (usuarios, A13) | 35.8 % | 36.3 % | 28.0 % | No |
| Almacenamiento del nodo (su región + copia; A16) | 241 MB (32 %) | 268 MB (36 %) | 242 MB (32 %) | No |
| Tiempos de las consultas (A18) | iguales entre nodos (tabla de arriba) | | | No |

**La opción B de D-01 queda confirmada con datos.** Esto cierra el pendiente «Confirmación final» de D-01 §12.

### 5. Pendientes

- Repetir Q10 con lecturas del simulador de B15.
- Si el catálogo de especies crece a cientos, revisar que Q7 empiece a usar su índice.

---

## D-06: Criptografía aplicada: cifrado AES-256-GCM y firma Ed25519 (B18)

- **Fecha:** 2026-12-04
- **Tarea:** B18 (Closes #38)
- **Hecha por:** Andrea, con ayuda de IA (ver `docs/bitacora-ia.md`)
- **Revisa:** Alexa
- **Estado:** decidida por Andrea el 2026-12-04 (sección 3). La IA escribió las herramientas, su conexión a las notas y las pruebas; Andrea verificó el paquete y firmó un respaldo real.

### 1. Qué se decidió

- **Cifrado de datos pequeños: AES-256-GCM** (`plantas/seguridad/cifrado.py`), token `c1.…`, llave en `CIFRADO_LLAVE`, contexto como datos asociados.
- **Firma de archivos: Ed25519** (`plantas/seguridad/firmas.py`), firma de `plantas-firma-v1|` + SHA-256 del archivo, llave privada fuera del repo.
- **Biblioteca: `cryptography` (PyCA)**, versión fijada. No se implementó ningún algoritmo a mano.
- Dos excepciones nuevas bajo `ErrorDeCriptografia` (`DescifradoFallido`, `FirmaInvalida`) con mensajes genéricos.

### 2. Alternativas que se descartaron

| Alternativa | Por qué no |
|---|---|
| AES-CBC + HMAC (lo que usa el respaldo de A17 en shell) | Hay que acordarse de verificar el HMAC antes de descifrar y de derivar dos llaves; GCM lo hace en una operación. A17 se queda como está porque es shell y funciona |
| Fernet (de la misma biblioteca) | Es fácil, pero usa AES-128-CBC y no admite contexto; los lineamientos piden razonar el algoritmo |
| RSA para firmar | Llaves y firmas grandes, más parámetros que elegir mal (relleno, tamaño) |
| ECDSA | Necesita un nonce por firma; si se repite se filtra la llave privada. Ed25519 es determinista |
| HMAC como «firma» | La misma llave firma y verifica: quien verifica podría falsificar |
| Cifrar en PostgreSQL con `pgcrypto` | Las llaves pasarían por el motor y sus registros; se prefiere cifrar en la API y guardar solo el token |

### 3. Decisiones de Andrea (2026-12-04)

1. **Qué dato se cifra: las notas de los cuidados (`cuidado.notas`)**, en la API y sin cambiar el esquema. Se cifra en `ServicioDePlantas` (`api/plantas/servicios/jardin.py`) y la base solo guarda el token.
   - *Largo:* la API limita las notas a **344 bytes** para que el token quepa en `varchar(500)` (opción A). La opción B era ampliar la columna a 1000 en los tres nodos con Alexa; se descartó por el costo de coordinar un cambio de esquema.
   - *Nombres y apellidos:* se consideró y **no se cifran**. Obligaría a ampliar `nombre` y `apellidos`, mover el enmascarado de A7 a la API, perder el orden de la lista de administración y migrar los 100 000 usuarios de A13. Queda como riesgo aceptado y mejora futura (B20).
2. **Qué archivo se firma: solo el respaldo cifrado de A17.** El informe de B19 no se firma porque git ya guarda su historia. Pasos en `docs/seguridad/criptografia.md` (sección 2.1).
3. **Dónde guarda su llave privada y su contraseña:** fuera del repositorio (`C:\llaves\` en la computadora de Andrea, con copia propia). La IA nunca las ve. La llave pública se sube a `docs/seguridad/llave-publica-firma.pem` en un PR que revise Alexa.

Hecho por Andrea: verificó el paquete en pypi.org (ver `docs/dependencias.md`), creó sus llaves fuera del repositorio y firmó el respaldo `respaldo_norte_20261204_051122.enc`; la llave pública está en `docs/seguridad/llave-publica-firma.pem` y la evidencia en `docs/evidencias/b18_firma_respaldo.txt`. Falta avisar a Alexa de que el respaldo de A17 llevará firma.

### 4. Consecuencias

- Se agrega una dependencia (`cryptography`), que se vigila con `pip-audit` en el CI.
- Quien pierda `CIFRADO_LLAVE` pierde lo cifrado con ella.
- No hay rotación de llaves; si se necesita, se agrega un identificador de llave al token (`c2`).

## D-07: Qué pasa cuando una persona cancela su cuenta (B20)

Estado: **DECISIÓN ACEPTADA** por Andrea y Alexa (2026-12-06), con tres ajustes técnicos de Alexa que ya están incluidos abajo. **La implementación es trabajo posterior**: por la entrega de hoy no se cambia el esquema ni la replicación. Borrador generado con IA. Ver `docs/datos/requerimientos.md`, sección 6, y `docs/seguridad/aviso-de-privacidad.md`.

### 1. Contexto

La LFPDPPP (DOF 2025-03-20) da a la persona el derecho de pedir la **cancelación** de sus datos. La ley no manda borrar de inmediato: primero se **bloquea** (se conservan solo para determinar responsabilidades, sin tratarlos) y, al cumplirse el plazo, se **suprime** (arts. 10 y 24, a confirmar en el PDF oficial). Hay excepciones en que no procede cancelar (art. 25), por ejemplo datos necesarios para cumplir un contrato u obligación legal. El responsable tiene 20 días hábiles para contestar y 15 para ejecutar (art. 31).

### 2. Qué hace el sistema hoy (comprobado en el código)

| Hecho | Dónde |
|---|---|
| **No existe una ruta para dar de baja la cuenta.** Hay `borrar_usuario` en la capa de datos, pero ningún servicio ni ruta lo llama. Solo existe `PATCH /admin/regiones/{region_id}/usuarios/{usuario_id}` para activar o desactivar | `api/plantas/datos/repositorio.py`, `docs/openapi.json` |
| Borrar un usuario borra en cascada sus plantas, sensores, cuidados y alertas (`ON DELETE CASCADE`) | `db/01_esquema.sql` |
| El correo en el directorio global es solo un HMAC. Para liberarlo se usa `liberar_correo`, que hoy solo se llama al deshacer un registro fallido | `api/plantas/servicios/cuentas.py` |
| **La auditoría conserva copia de lo borrado**: al borrar un usuario, el disparador guarda en `datos_anteriores` su nombre, apellidos, correo **en claro**, estado y rol (sin `password_hash`). Lo mismo con cada planta borrada (incluye la descripción de su ubicación). No se audita `cuidado` | `db/05_triggers.sql` |
| `auditoria` es local en cada nodo (no se replica) y no tiene plazo de borrado | `docs/datos/requerimientos.md` |
| Las **lecturas de MongoDB** de sus sensores siguen ahí hasta que vence el TTL (90 días por defecto) | `db/lab/iniciar_lab.ps1`, `docs/datos/lecturas-mongodb.md` |
| Los **respaldos cifrados** (A17) guardan una copia completa del nodo, así que contienen a la persona aunque ya la hayas borrado. Tampoco hay plazo de rotación de respaldos documentado | `db/respaldo/README.md` |
| La **bitácora de accesos** guarda IP, `usuario_id` y la huella del correo hasta que la rotación (5 × 5 MiB) la reemplaza | `docs/seguridad/bitacora-accesos.md` |

### 3. Alternativas

**A. Borrado total inmediato (lo que haría hoy el esquema).** Una sola operación en cascada.

- A favor: es lo más simple y lo que la persona espera.
- En contra: **no cumple lo que promete**: el correo en claro y el nombre quedan en `auditoria`, y la persona sigue en los respaldos. No hay un periodo de bloqueo (la ley lo contempla) ni forma de arrepentirse. Si alguien pide la baja por error, se pierde todo.

**B. Anonimizar en lugar de borrar.** Se conservan las filas pero con datos que no identifican (`nombre = 'Cuenta eliminada'`, correo de relleno, notas vacías).

- A favor: se conservan las estadísticas del sistema (B16) y la integridad de las plantas y alertas.
- En contra: hay que **garantizar** que de verdad no se pueda re-identificar (el `usuario_id`, las fechas y la ubicación aproximada siguen ahí, y combinadas pueden identificar). La auditoría y los respaldos siguen teniendo los datos originales. Es más trabajo y más fácil de hacer mal.

**C. Bloqueo y supresión diferida (propuesta).** Dos pasos:

1. **Al pedir la baja:** la cuenta se **desactiva** (`activo = false`, que ya existe) y deja de poder iniciar sesión; se anota la fecha de la solicitud. **Ojo:** el token no se revoca (D-03), así que quien ya tenía uno puede seguir usando las rutas que no son de administración hasta 7 días; si eso no es aceptable, hay que revisar la cuenta en cada petición o acortar la vida del token. Durante un plazo corto (propuesta: 30 días) los datos solo se conservan, sin usarse, y la persona puede arrepentirse.
2. **Al vencer el plazo:** se ejecuta el borrado en cascada, se libera el correo en el directorio y, **después del borrado y en los tres nodos** (la auditoría es local en cada uno), se depura la auditoría: en las filas de `auditoria` de ese `usuario_id` y de sus plantas, cada columna `datos_anteriores` o `datos_nuevos` que no sea nula se reemplaza por `{"depurado": <fecha>}`. **No se pueden dejar vacías**: la regla `ck_auditoria_datos` exige que según la operación una columna sea nula y la otra no. Se conservan `tabla`, `operacion`, `registro_id` y `fecha_hora` (queda constancia de que hubo un cambio sin guardar a quién pertenecía el dato). Las lecturas de MongoDB vencen por su TTL. Los respaldos anteriores se descartan por su propia rotación.

- A favor: es lo más cercano a lo que pide la ley (bloqueo y luego supresión), da margen para arrepentirse, y deja la auditoría sin datos personales sin perder la evidencia de que hubo cambios.
- En contra: necesita código nuevo (la ruta o el procedimiento administrativo), un privilegio para modificar `auditoria` (hoy el servicio no puede modificarla; Alexa debe confirmar qué rol podría hacerlo) y un plazo de rotación de respaldos que hoy no existe.

### 4. Decisión

Se adopta **C**, con estos valores:

- **Plazo de bloqueo: 30 días** (decide Andrea). Es corto porque el sistema no tiene contratos ni obligaciones legales que obliguen a conservar más; si cambia, se cambia aquí y en el aviso.
- **Respaldos (decide Alexa, dueña de A17): uno por semana y se guardan los últimos 4.** Una persona ya borrada sigue en un respaldo durante *frecuencia × cuántos se conservan*, así que como máximo unos 58 días después de pedir la baja (30 de bloqueo y unos 28 de rotación) ya no está en ninguno.
- **Lista de bajas:** una **tabla global** (replicada desde el nodo escritor, como el directorio) con solo el `usuario_id` y la fecha de supresión, sin nombre ni correo. Si algún día se restaura un respaldo anterior a una baja, después de restaurar se vuelven a aplicar las bajas de esa lista; si no, la persona reaparecería.
- **Orden y alcance de la depuración:** primero el borrado, después la depuración, y en **los tres nodos**, porque `auditoria` no se replica. La hace una función `SECURITY DEFINER` con nombre propio y sin parámetros libres, como el resto del esquema (diseño de Alexa).

### 5. Lo que no se hace en B20

B20 es de documentación. **No se escribió código, y por la entrega de hoy no se cambia el esquema ni la replicación.** Para que esto sea real hace falta, como trabajo posterior:

1. Una opción de baja de cuenta en la API (o, mientras no exista, un procedimiento administrativo documentado paso a paso) y en la app (Chris).
2. La tabla global de bajas y su replicación desde el escritor (Alexa).
3. La función que depura la auditoría en los tres nodos (Alexa).
4. La rotación semanal de respaldos con los últimos 4 (Alexa).

Mientras no existan, el aviso de privacidad dice con claridad que la baja la hace una persona del equipo.

### 6. Qué queda abierto

La decisión está aceptada; lo que falta es **implementarla** (punto 5). Hasta entonces el sistema sigue borrando en cascada sin depurar la auditoría, y esa brecha queda registrada en `docs/seguridad/analisis-de-riesgos.md`.

## D-08: Proxy HTTPS con Caddy y certificado de Let's Encrypt validado por el 443 (C12)

**Fecha:** 2026-12-04 · **Responsable:** Christopher Jáuregui · **Revisa:** Andrea Pérez · **Issue:** #53

### Contexto
La API debe responder solo por HTTPS, con un certificado del nombre público de la VM (`skibidis-plantas.chilecentral.cloudapp.azure.com`) que las tres versiones de la app acepten sin excepciones. El NSG solo abre 443/tcp, 51820/udp y SSH restringido; el puerto 80 está cerrado. La VM tiene 1 GiB de RAM.

### Alternativas
| | Caddy | nginx + certbot | Certificado propio (autofirmado) |
|---|---|---|---|
| Obtención y renovación | Automáticas, integradas | certbot aparte y tarea programada de renovación | Manual |
| Con el puerto 80 cerrado | Valida por el 443 (`tls-alpn-01`) | Necesita abrir el 80 o un plugin de DNS | No aplica |
| Si Let's Encrypt rechaza (límite del dominio compartido `cloudapp.azure.com`) | Intenta solo con ZeroSSL | Hay que configurarlo a mano | No aplica |
| Lo acepta la app sin excepciones | Sí | Sí | **No**: habría que desactivar la validación o instalar la CA en cada dispositivo |
| Configuración | Un `Caddyfile` corto | Varios archivos | — |

### Decisión
Caddy (imagen oficial `caddy:2`) como proxy inverso, con certificado de Let's Encrypt validado por el 443 y ZeroSSL como respaldo automático. Caddy y la API comparten la red del contenedor `vpn-centro`; la API escucha solo en `127.0.0.1:8000` y se publica en `/api`.

### Justificación (con datos)
- **Funcionó sin abrir el 80:** en los logs de Caddy el desafío `http-01` falló con `Timeout during connect` (el 80 está bloqueado) y el certificado se obtuvo de Let's Encrypt por el 443.
- **Certificado correcto:** `CN = skibidis-plantas.chilecentral.cloudapp.azure.com`, emisor Let's Encrypt, 90 días, renovación automática.
- **HTTP plano rechazado:** el 80 no conecta y HTTP sin cifrar al 443 recibe `400`.
- **Superficie mínima:** solo el 443 es nuevo; la API no se publica y no corre como root.
- **Bitácora útil:** con `--proxy-headers` la API registra la IP real del cliente y no la de Caddy.

### Consecuencias
- El certificado se guarda en el volumen `caddy_data`; borrarlo obliga a pedir uno nuevo (cuenta para el límite de Let's Encrypt).
- La web de Flutter (C15) se publicará en la raíz del mismo dominio; la API queda en `/api`.
- Cada cambio de la API requiere reconstruir su imagen en la VM (`docker compose up -d --build api`).

---

## D-09: Navegación de la app: go_router y corte adaptativo en 600 px (C3)

**Fecha:** 2026-12-04 · **Responsable:** Chris · **Issue:** C3

**Contexto.** La app corre en Android, web y Windows con una sola base de código. Necesita pantallas con rutas, rutas protegidas por sesión y una navegación que se adapte al tamaño de la pantalla.

**Opciones.**
1. `Navigator` de Flutter (push/pop) sin paquetes.
2. `go_router` (paquete oficial del equipo de Flutter).

**Decisión.** `go_router`, porque:
- Da rutas con URL (`/plantas/demo`), así que en la web funcionan la barra de direcciones y los botones atrás/adelante.
- La protección por sesión queda en un solo lugar (`redirect`) y no repetida en cada pantalla.
- `StatefulShellRoute` guarda la pila de cada sección al cambiar de pestaña.

**Corte adaptativo.** Se usa la barra inferior (`NavigationBar`) con menos de 600 px de ancho y la barra lateral (`NavigationRail`) con 600 px o más. Es el corte de Material Design entre "compacto" y "mediano". Se decide por el **ancho** y no por la plataforma, para que una ventana angosta de Windows o del navegador también se adapte.

**Consecuencias.** Se agrega una dependencia (registrada en `dependencias.md`). La sesión en C3 es simulada: el inicio de sesión con la API solo cambia `EstadoSesion.iniciar()` y `cerrar()`, no las rutas.

## D-10: Arquitectura de la app: MVVM con repositorios (C7)

**Fecha:** 2026-12-05 · **Responsable:** Chris · **Issue:** C7

**Contexto.** Los lineamientos piden separar lógica de negocio, acceso a datos e interfaz con un patrón que facilite el mantenimiento y la reutilización entre plataformas. La app hoy usa datos en memoria y después consumirá la API; ese cambio no debe obligar a reescribir pantallas.

**Opciones.**
1. **MVVM con repositorios** (la arquitectura recomendada por la guía oficial de Flutter), con `ChangeNotifier` e `InheritedNotifier` de Flutter, sin paquetes.
2. **BLoC** (paquete `flutter_bloc`): eventos y estados explícitos, pero más código y una dependencia más.
3. **Provider o Riverpod** para inyectar dependencias: útiles, pero agregan paquetes para algo que `InheritedNotifier` ya resuelve en una app de este tamaño.

**Decisión.** MVVM con repositorios, sin paquetes nuevos:
- **Dominio** (`lib/dominio/`): entidades y reglas en Dart puro.
- **Datos** (`lib/datos/`): interfaces `RepositorioPlantas` y `RepositorioSesion` con implementaciones en memoria.
- **ViewModel** (`lib/ui/estado/`): `ControladorPlantas` y `ControladorSesion`, que solo conocen las interfaces.
- **Vista** (`lib/ui/`): pantallas que leen el estado y piden acciones.
- `lib/app.dart` es la raíz de composición: el único lugar que elige la implementación.

**Consecuencias.**
- Conectar la API = crear repositorios que implementen las mismas interfaces y cambiar `app.dart`.
- Las pruebas sustituyen el repositorio por uno falso (sin red) sin tocar el código de la app.
- Las acciones devuelven `Resultado` (`Exito` o `Fallo`, clase `sealed`): las pantallas no manejan excepciones.
- `test/arquitectura_test.dart` hace cumplir las reglas de dependencias entre capas en el CI.
- Detalle y diagrama en `docs/arquitectura-app.md`.

## D-11: Almacenamiento local de la app y sesión guardada (C14)

**Fecha:** 2026-12-05 · **Responsable:** Chris · **Issue:** C14

**Contexto.** La app debe mostrar las plantas sin conexión, guardando datos "en el dispositivo, con alternativa para web y escritorio". Para abrir sin red también hay que recordar la sesión.

**Decisión.**
- **Caché:** SQLite (`sqflite`) en Android; `shared_preferences` en web (`localStorage`) y Windows (archivo en `AppData`), porque `sqflite` no funciona en web. Ambas cumplen la interfaz `AlmacenLocal`; `app.dart` elige según la plataforma.
- Se guarda una instantánea (plantas, especies y alertas) con su fecha y el correo del dueño. Se usa solo ante errores **temporales** (sin red, tiempo agotado, 5xx), nunca ante 401 o 422, ni si es de otra persona. Se borra al cerrar sesión.
- **Sesión:** el token JWT y el correo se guardan con `shared_preferences` (interfaz `AlmacenSesion`). Nunca la contraseña.

**Riesgos aceptados.**
- El token queda sin cifrar en el almacenamiento privado de la app (Android lo aísla de otras apps; con *root* o un respaldo sin cifrar se podría leer).
- En web queda en `localStorage`, accesible a scripts de la página si hubiera XSS.

**Mitigaciones.** El token caduca en 7 días (D-03), se borra al cerrar sesión, la API lo valida en cada llamada, y los datos guardados no son sensibles.

**Alternativa descartada por ahora.** `flutter_secure_storage` (Keystore de Android, Credential Manager de Windows). Es más seguro, pero su versión de Windows puede requerir componentes extra de Visual Studio para compilar. Queda como mejora: basta con otra clase que cumpla `AlmacenSesion`.

**Límite conocido.** Sin conexión solo se consulta: agregar, regar o atender fallan con aviso, porque no hay cola de sincronización.

Detalle en `docs/almacenamiento-local.md`.

## D-12: Recurso del dispositivo: QR con la cámara y entrada manual como alternativa (C15)

**Fecha:** 2026-12-06 · **Responsable:** Chris · **Issue:** C15

**Contexto.** Los lineamientos piden integrar al menos un recurso propio del dispositivo móvil con gestión correcta de permisos y, donde ese recurso no exista en otra plataforma, un comportamiento alternativo o una restricción justificada que no comprometa la estabilidad.

**Opciones.**
1. **Cámara para leer QR** de una etiqueta pegada en la maceta.
2. Geolocalización (asignar la región por GPS).
3. Galería (foto de la planta).

**Decisión.** Cámara con QR (`mobile_scanner` para leer y `qr_flutter` para dibujar la etiqueta), porque es el uso natural: la persona está junto a la planta con el teléfono en la mano. El GPS no aporta, porque la región se elige una vez al registrarse, y la foto necesitaría almacenamiento de imágenes que el sistema no tiene.

**Comportamiento por plataforma.**
- **Android:** pide el permiso de cámara al momento de escanear. Si se niega, ofrece escribir el id de la planta.
- **Web:** usa la cámara del navegador, que solo la da en sitios con HTTPS (la web se sirve así, D-08). Sin permiso o sin cámara, entrada manual.
- **Windows:** `mobile_scanner` no tiene soporte, y muchas computadoras de escritorio no tienen cámara; la app muestra directamente la entrada manual.

**Seguridad.** El contenido del QR se trata como no confiable: solo se acepta `skibidis-planta:<id>` y se abre la planta solo si existe en la cuenta. Cualquier otro QR se rechaza con un aviso.

**Consecuencias.** `ui/escaner` es la única carpeta que importa los paquetes de cámara y QR (lo comprueba `test/arquitectura_test.dart`). Evidencia en `docs/recurso-dispositivo.md`.

## D-13: Distribución de la app: Release de GitHub, APK firmado y web servida por el proxy (C18)

**Fecha:** 2026-12-06 · **Responsable:** Chris · **Issue:** C18

**Contexto.** Hay que entregar un APK instalable, una app nativa de escritorio con sus dependencias y una web desplegada y accesible durante la evaluación.

**Decisión.**
- **APK y zip de Windows** en una **Release de GitHub**, con notas de instalación y `SHA256SUMS.txt` para verificar las descargas. Los binarios no van en el repositorio (`/dist/` en `.gitignore`).
- **APK firmado con una llave del equipo** (RSA 2048), no con la de depuración: Android solo acepta actualizaciones firmadas con la misma llave. La llave y `key.properties` viven fuera del repositorio; sin ellos (en el CI) se firma con la de depuración para que la compilación no falle.
- **Zip de Windows con las DLL de Visual C++** junto al `.exe`, para que corra en una PC sin nada instalado.
- **Web servida por el mismo Caddy de la API** (D-08): `/api` va a la API y lo demás a la web. Mismo dominio y mismo certificado, sin CORS. La web se construye con `--no-web-resources-cdn` para no depender de un CDN de Google el día de la evaluación, y se sirve con `Cache-Control: no-cache` para que una versión nueva se vea al recargar.
- **Publicación de la web de un solo golpe** (`infra/azure/publicar_web.sh`): la versión anterior queda guardada para regresar a ella.

**Opciones descartadas.** Publicar en la Play Store (no lo piden los lineamientos y requiere cuenta de pago). Servir la web desde GitHub Pages u otro servicio (otro dominio, CORS y otro punto de falla).

**Consecuencias.** Cada versión nueva sube el número interno (`+N`) en `pubspec.yaml` y se construye con `app/scripts/construir_entregables.ps1`. Si se pierde la llave de firma, los teléfonos tendrían que desinstalar la app para instalar una versión nueva. Detalle en `docs/distribucion-app.md`.

## D-14: Colores de estado y pantalla de Inicio con el resumen del jardín

**Fecha:** 2026-12-06 · **Responsable:** Chris · **PR:** #165

**Contexto.** Con la paleta verde por defecto, una planta con el riego atrasado se veía igual que una sana, y la pantalla de Inicio seguía vacía desde C3. Además, la sección de Alertas puede estar vacía aunque una planta necesite riego, porque la base solo crea alertas de humedad cuando llega una lectura del sensor.

**Decisión.**
- **Paleta de marca tranquila** (verde hoja, salvia, terracota y fondo crema) y **tres colores de estado** que solo aparecen cuando algo necesita atención: verde (óptimo), ámbar (atención) y coral (crítico). Viven en una extensión del tema (`ColoresEstado`), para que las pantallas los pidan por su significado y se cambien en un solo lugar.
- **El estado de cada planta se calcula en la app** (`estado_planta.dart`) con las mismas reglas del dominio que el detalle: riego atrasado o humedad fuera de rango = crítico; riego hoy o sensor sin lecturas = atención.
- **Inicio con el resumen del jardín:** contadores por estado, las plantas que necesitan algo con su motivo y las alertas pendientes. No pide nada nuevo a la API.
- **El color nunca va solo:** cada estado lleva ícono y texto, para quien no distingue el verde del rojo.

**Opción descartada.** Crear en la base un proceso diario que genere alertas de riego pendiente: es trabajo de la API y la base, y cambiarlo al cierre arriesgaba la replicación. Queda como mejora.

**Consecuencias.** La Release v1.0.1 incluye este cambio. Detalle en `docs/arquitectura-app.md`, secciones "Tema visual" y "Pantalla de Inicio".

