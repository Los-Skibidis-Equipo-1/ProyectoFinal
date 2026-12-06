# Ingeniería de Datos I

> **Estado:** secciones 1 a 3 y 5 redactadas con IA (Claude) a partir del repositorio y revisadas por Alexa; sección 4 (Conclusiones) escrita por Alexa. Ver `docs/bitacora-ia.md`.

Responsable: Alexa Yalee Sánchez Tejeda (issues A1 a A20, #1 a #20).

## 1. Presentación

Este apartado describe la parte de datos del sistema de cuidado de plantas:

- la base relacional distribuida en PostgreSQL 16 con tres nodos por región (Norte, Centro y Sur), su fragmentación, su réplica y la prueba de falla;
- la seguridad de la base: roles, TLS y cifrado;
- el monitoreo, el respaldo y la recuperación;
- MongoDB para las lecturas de los sensores;
- el generador de 100 000 registros sintéticos con el que todo se probó con carga real.

Cada afirmación indica el archivo del repositorio donde se puede comprobar.

## 2. Introducción

El sistema es de alcance nacional y guarda datos personales: nombre, correo, plantas y hábitos de cuidado. Una sola base central tendría tres problemas:

- si cae, se cae todo el país;
- todos los usuarios pagan la distancia al mismo servidor;
- los datos personales de todo el país quedan en un solo lugar.

Por eso la base se reparte por región: los datos de cada persona viven en el nodo de su región, y una caída solo afecta a esa región mientras otro nodo toma su lugar.

Las decisiones de diseño (llave de fragmentación, forma de replicar, postura CAP, nodo escritor de las tablas globales) están en el registro de decisiones (`docs/registro-decisiones.md`, D-01 y D-05), con las alternativas que se descartaron y los datos medidos que las respaldan.

## 3. Contenido

(Alexa) Lo que el repositorio muestra de su componente, para que lo confirme: esquema relacional con funciones y triggers (`db/01_esquema.sql` a `db/05_triggers.sql`), roles (`db/06_roles.sql`), fragmentación y réplica (`db/07_fragmentacion.sql` y siguientes, D-01 y D-05 en `docs/registro-decisiones.md`), prueba de pérdida de nodo (`db/failover/`, `docs/evidencias/a12_*`), TLS entre nodos (A14), MongoDB por región (A15), monitoreo (A16), respaldo cifrado (A17), mediciones con carga (A18), generador de 100 000 usuarios (A13) y catálogo de especies (A20). Ensayo de la prueba de falla en vivo dos veces seguidas sin tropiezos (A19, `docs/evidencias/a19_ensayos.md`).
Organizado según los 8 puntos de Ingeniería de Datos I de los lineamientos (IV, a).

### 3.1 Análisis de requerimientos (A1)

Entidades, consultas más frecuentes de la app (Q1 a Q12), escrituras, volumen esperado y clasificación de los datos personales.
Evidencia: `docs/datos/requerimientos.md`.

### 3.2 Esquema relacional, índices, procedimiento, funciones y triggers (A2 a A6)

- **Modelo entidad-relación en tercera forma normal**, con su justificación: `docs/datos/modelo-er.md` y `modelo-er.png`.
- **Esquema** con llaves primarias y foráneas, `CHECK` y `UNIQUE`: `db/01_esquema.sql`. Los identificadores son UUID, y las llaves de las tablas fragmentadas son compuestas, `(region_id, id)`, para que todo lo de un usuario quede en su misma región.
- **Índices**, uno por cada consulta frecuente, con su `EXPLAIN` antes y después: `db/03_indices.sql` y `db/tests/a4_*`.
- **Procedimiento** `sp_registrar_riego` y **funciones** `fn_estado_hidratacion` y `fn_proximo_riego`: `db/04_funciones.sql`.
- **Triggers** de alertas por humedad, auditoría de cambios (sin guardar `password_hash`) y fecha de actualización: `db/05_triggers.sql`.
- **Pruebas SQL de cada parte:** `db/tests/`. Corren en la integración continua de GitHub Actions, en el job «Pruebas de la base (PostgreSQL 16)».

### 3.3 Arquitectura distribuida y postura CAP (A8, D-01)

- Tres nodos, uno por región. Cada uno es **el único que escribe** su región.
- Replicación **lógica en anillo**, Norte → Centro → Sur → Norte: cada nodo guarda una copia de solo lectura de la región anterior.
- Failover **manual con script** y quórum de 2 de 3 (`db/failover/promover.sh`). Se descartó Patroni porque una elección automática mal calibrada promueve por cortes falsos en equipos caseros con Wi-Fi y VPN (D-01 §3).
- **Postura CAP** (D-01 §8):
  - Los fragmentos y el directorio priorizan **consistencia** (CP): una región nunca tiene dos nodos escribiendo.
  - El directorio de correos es **síncrono** (`synchronous_standby_names = 'ANY 1 (…)'`), así que una cuenta registrada no se pierde.
  - Los fragmentos se replican de forma **asíncrona**, con consistencia eventual en las copias. Si un nodo cae, se puede perder lo que confirmó y no alcanzó a replicar (RPO mayor que cero, declarado).
  - MongoDB es **AP**: cada región acepta sus lecturas sin coordinarse.

### 3.4 Fragmentación horizontal y directorio de fragmentos (A9)

- **Llave de fragmentación:** `PARTITION BY LIST (region_id)` sobre `usuario`, `planta`, `sensor`, `cuidado` y `alerta`.
- **Esquema de asignación:** cada estado pertenece a una región (`estado.region_id`, opción B de D-01 §2). Las regiones están equilibradas por población según el Censo 2020: Norte 35.5 %, Centro 36.4 % y Sur 28.1 %.
- **Directorio de fragmentos:**
  - `app.fragmento` dice qué nodo es primario y cuál es copia de cada región.
  - `directorio_correo` dice en qué región vive cada cuenta, guardando el correo solo como HMAC: `db/07_fragmentacion.sql`.
- **RLS:** la cuenta de la API solo puede escribir las regiones de su nodo (`db/08_rls_replicacion.sql`).
- **Comprobación con carga real (A13):** el reparto de 100 000 usuarios quedó en 35.76 / 36.25 / 27.99 %, contra 35.52 / 36.41 / 28.07 % de población. La diferencia máxima fue de 0.24 puntos, dentro del criterio de 1 punto de D-01 §11 (`docs/evidencias/a13_carga_<nodo>.txt`).

### 3.5 Replicación, pérdida de nodo y partición de red (A10 a A12, A19)

- **Replicación** del anillo y de las tablas globales: `db/09_publicaciones.sql` y `db/10_suscripciones.sql`, con pruebas en `docs/evidencias/a11_pruebas_replicacion.txt`.
- **Prueba de pérdida de nodo y de partición de red** (A12): `docs/evidencias/a12_guion.md` y `a12_ensayo.txt`.
  - Se apaga o se aísla Centro y `promover.sh` pide el quórum de 2 de 3; Sur pasa a atender la región 2.
  - Al volver, `reincorporar.sh` deja a Centro como copia y comprueba que se sincronizó.
  - En la partición se comprobó que la escritura hecha en el nodo aislado se descarta y nunca llega al nuevo primario: no hay dos primarios.
- **Ensayo de A19:** dos corridas seguidas sin errores, de 2.8 y 2.9 minutos. La región caída vuelve a aceptar escrituras **en menos de 35 segundos** después de pedir la promoción (`docs/evidencias/a19_ensayos.md`).
- **Nodos reales** en las tres computadoras, por la VPN de Azure (A10): `db/nodo/` y `docs/evidencias/a10_nodo_<nodo>.txt`.

### 3.6 Monitoreo, respaldo y recuperación (A16, A17)

- **Monitoreo** (`db/13_monitoreo.sql`, `db/monitoreo/`): estado de cada nodo, conexiones activas por cuenta y con TLS, retraso de las copias, slots de replicación y tamaño de cada tabla, más MongoDB.
  - El reporte de antes y después de cargar A13 muestra a cada nodo crecer de unos 9.5 MB a 241, 268 y 242 MB (`docs/evidencias/a16_despues_a13.md`).
  - El esquema `monitoreo` no se replica, y solo lo ve la cuenta de auditoría.
- **Respaldo y recuperación** (`db/respaldo/`):
  - Respaldo lógico de un nodo, cifrado con AES-256 y sellado con HMAC-SHA256.
  - Se respaldó el nodo Norte en la computadora de Alexa (44 MB, 9 s) y **se restauró en la computadora de Andrea** en 15 s, con las mismas filas en las 11 tablas y **104 pruebas SQL en OK** (`docs/evidencias/a17_*`).
  - Frecuencia acordada en D-07: un respaldo por semana, guardando los últimos 4.

### 3.7 Usuarios, roles, TLS, cifrado en reposo y enmascaramiento (A7, A14)

- **Roles** (`db/06_roles.sql`):
  - Cuentas administrativas (`plantas_admin`) separadas de las de servicio (`plantas_api`, `plantas_reportes`, `plantas_replica`).
  - La cuenta de la API no puede borrar tablas ni leer la auditoría.
  - Los reportes solo ven **vistas enmascaradas**.
- **Seudonimización:** el directorio guarda el correo como HMAC, nunca en claro.
- **TLS** entre nodos (A14, `db/tls/`):
  - CA propia del equipo, TLS 1.3 mínimo y suscripciones con `verify-full`.
  - Las llaves privadas nunca salen de su contenedor.
  - En los tres nodos, una conexión sin TLS se rechaza (`docs/evidencias/a14_tls_<nodo>.txt`).
- **Cifrado en reposo:** PostgreSQL no cifra sus archivos, así que se resolvió por capas: disco cifrado (BitLocker; se revisó en cada computadora), respaldos cifrados (A17) y contraseñas solo como hash.

### 3.8 MongoDB para las lecturas (A15) y consultas con carga real (A18)

- **Un MongoDB por región** (`db/mongo/`):
  - Validador del documento que arma la API.
  - Índices para las consultas Q8 y Q9.
  - Expiración automática (TTL) configurable.
  - La cuenta de la API solo puede leer e insertar.
- **Consultas con los 100 000 registros** (A18, D-05):
  - Los índices hacen que Q1 a Q6 tarden de 0.008 a 0.07 ms, contra 3.7 a 122 ms sin ellos.
  - En MongoDB, Q8 y Q9 revisan 100 o 194 documentos en vez de los 26 900 a 36 600 de la colección.
  - Con esas mediciones se confirmó que ningún nodo pasa de 40 % de la carga, así que la opción B de D-01 se queda.
- **Datos sintéticos** (A13, `db/generador/`): reproducibles con semilla, repartidos por población. Incluyen 100 000 lecturas con errores puestos a propósito para la limpieza con pandas de B8.
- **Catálogo de 38 especies** con su fuente citada (A20, `docs/datos/catalogo-especies.md`).

### 3.9 Lo que no se hizo o quedó pendiente

- MongoDB por región está en el laboratorio; en los nodos reales falta por tiempo.
- La depuración de la auditoría y la lista de bajas de D-07 están decididas, pero su implementación es trabajo posterior.
- La frecuencia semanal de respaldos está decidida, pero no está automatizada.

## 4. Conclusiones

> Escritas por Alexa. La IA solo corrigió tres precisiones técnicas a pedido suyo (ver `docs/bitacora-ia.md`).

### La llave de fragmentación

Aprendí que la llave no se elige por lo que es más fácil de explicar, sino por lo que van a hacer las consultas. La opción geográfica sin reajustar era la más natural, pero dejaba a Centro con cerca del 53 % de la población, y ese nodo cargaría con más de la mitad del país. El hash reparte perfecto, pero rompe la localidad: las consultas por región tendrían que ir a los tres nodos y habría que rehacer A3 a A7 con sus pruebas. La opción B movió seis estados para equilibrar las regiones (35.5, 36.4 y 28.1 %) sin perder la idea de que cada región es una zona del país. Lo mejor fue que no la dejamos como suposición: con los 100 000 registros de A13 la diferencia máxima contra la población fue de 0.24 puntos, dentro del criterio de 1 punto, y con las mediciones de A18 ningún nodo pasó del 40 % de la carga.

### La prueba de falla

Me sorprendió que la escritura hecha en el nodo aislado se descarta a propósito, y que eso es lo correcto. Al principio parece que perder un dato es un fallo, pero la alternativa es peor: si se conservara, habría dos nodos con versiones distintas de la misma región y no se sabría cuál es la buena. Al descartarla se garantiza que nunca hay dos primarios. Es el costo de elegir consistencia sobre disponibilidad (CP). Aparte de eso, como la replicación de los fragmentos es asíncrona, declaramos un RPO mayor que cero: lo que el primario confirmó y no alcanzó a replicar se pierde si cae. También me sorprendió que, sin Patroni, lo que evita los dos primarios no es un quórum del motor, sino un procedimiento: la marca única en la API, el script que pide 2 de 3 y las políticas RLS. Aprendí a decir esto con honestidad en lugar de presumir un quórum que no existe.

### Los índices

Antes los índices eran algo que se agregaba porque "así se hace". Con A18 vi la diferencia en números: las consultas Q1 a Q6 pasaron de 3.7 a 122 ms sin índice a 0.008 a 0.07 ms con índice. En MongoDB, Q8 y Q9 revisan 100 o 194 documentos en lugar de los 26 900 a 36 600 de la colección. Entendí que un índice se justifica por la consulta que acelera y que hay que medirlo con datos reales, porque con pocas filas casi todo se ve rápido y no se nota nada.

### Qué haría distinto con más tiempo o mejor infraestructura

- **Patroni:** con equipos en una red estable, o en servidores, usaría una instancia por región con réplica física y elección automática. Eso cambiaría el failover manual por uno automático. Lo descartamos por los cortes falsos que provocaría con Wi-Fi y VPN.
- **Respaldos físicos con PITR:** hoy el respaldo es lógico y la frecuencia acordada es semanal (aún sin automatizar). Si se perdieran los dos nodos que guardan una región, o un error humano se replicara, se podría volver solo al último respaldo. Con archivado de WAL se podría volver a cualquier momento.
- **MongoDB en los nodos reales:** hoy está en el laboratorio y en los nodos reales falta por tiempo.
- **Automatizar:** la frecuencia semanal de respaldos y la depuración de la auditoría están decididas pero no automatizadas.

### Relación con la materia

Casi todo lo visto aparece en el proyecto como una decisión concreta:

- **Fragmentación horizontal:** `PARTITION BY LIST (region_id)` con el directorio de fragmentos, que dice en qué región vive cada cuenta.
- **Replicación:** lógica en anillo, asíncrona para los fragmentos y síncrona (`ANY 1`) solo para el directorio, donde no se puede perder una reserva.
- **CAP:** los fragmentos y el directorio son CP y MongoDB es AP. La prueba de partición de A12 es la demostración práctica de ese compromiso.
- **Consistencia eventual:** las copias del anillo y las lecturas de MongoDB; el retraso de cada copia se puede ver en el monitoreo de A16.

## 5. Bibliografía

- Özsu, M. T. y Valduriez, P. (2020). *Principles of Distributed Database Systems* (4.ª ed.). Springer.
- Elmasri, R. y Navathe, S. B. (2016). *Fundamentals of Database Systems* (7.ª ed.). Pearson.
- Brewer, E. (2000). *Towards Robust Distributed Systems*. Conferencia magistral, ACM Symposium on Principles of Distributed Computing (PODC).
- Gilbert, S. y Lynch, N. (2002). Brewer's conjecture and the feasibility of consistent, available, partition-tolerant web services. *ACM SIGACT News*, 33(2), 51–59.
- PostgreSQL Global Development Group. *PostgreSQL 16 Documentation*: «Table Partitioning», «Logical Replication», «Row Security Policies», «Secure TCP/IP Connections with SSL», «pg_dump», «The Cumulative Statistics System» y «Using EXPLAIN». https://www.postgresql.org/docs/16/
- MongoDB, Inc. *MongoDB Manual*: «TTL Indexes», «Schema Validation» e «Indexes». https://www.mongodb.com/docs/manual/
- INEGI (2020). *Censo de Población y Vivienda 2020*. https://www.inegi.org.mx/programas/ccpv/2020/
- Streich, A. M. (2007). *Guide to Selecting Houseplants* (G837). University of Nebraska–Lincoln Extension. https://extensionpubs.unl.edu/publication/g837/na/pdf/view
- DelPrince, J. M. *Care and Selection of Indoor Plants* (P1012). Mississippi State University Extension. https://extension.msstate.edu/publications/care-selection-indoor-plants
