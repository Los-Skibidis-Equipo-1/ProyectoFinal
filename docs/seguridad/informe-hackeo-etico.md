# Informe de hackeo ético (B19)

Estado: **ronda 1 hecha; ronda 2 pendiente.** Este documento se llena en dos
rondas. La ronda 1 (revisión dirigida del código con pruebas automáticas) ya
tiene resultados. La ronda 2 (nmap y OWASP ZAP contra el sistema desplegado,
incluida la VM de Azure) la corre Andrea cuando estén listos C11 (firewall),
C12 (proxy) y B21 (despliegue). Lo que no se ha ejecutado está marcado como
**PENDIENTE**; no se inventan resultados.

## 1. Alcance y autorización

**Qué se prueba (solo infraestructura propia del equipo):**

| Objetivo | Ronda | Quién autoriza |
|---|---|---|
| El código de la API (`api/plantas`) | 1 | Andrea (autora) |
| La API levantada en la computadora de Andrea (laboratorio) | 2 | Andrea |
| Los puertos publicados por los contenedores del laboratorio (`127.0.0.1`) | 2 | Andrea |
| La VM de Azure del equipo (API, proxy, web y VPN): `rg-skibidis-proyecto` | 2 | Chris (titular de la suscripción) |
| Cada nodo de datos en la computadora de su dueño/a | 2 | Cada dueño/a, solo sobre su propio nodo |

**Qué NO se prueba:** computadoras o redes que no sean del equipo (casas,
escuela, redes públicas), servicios de Microsoft, recursos de otros clientes
de Azure, ni nada fuera de `rg-skibidis-proyecto`.

**Reglas de Microsoft para pruebas de penetración en Azure.** Se siguen las
«Penetration Testing Rules of Engagement» de Microsoft
(`microsoft.com/msrc/pentest-rules-of-engagement`; **Andrea: abrir la página
y confirmar que sigue vigente antes de la ronda 2**). En resumen:

- Solo recursos propios; no se necesita pedir permiso a Microsoft para
  probar los recursos de la propia suscripción dentro de esas reglas.
- **Sin denegación de servicio**: nada de inundar el servicio, ni pruebas de
  carga, ni scripts de nmap de la categoría `dos`.
- Sin ataques de ingeniería social ni contra otros clientes ni contra la
  infraestructura compartida de Azure.
- Si se encuentra una vulnerabilidad de Microsoft, se reporta a Microsoft.

**Reglas propias del equipo:**

- Las pruebas son por la red del laboratorio o contra la dirección de Azure
  del equipo; nunca contra una IP que no se haya anotado en esta tabla.
- Intensidad baja: nmap con `-T3` o más lento y ZAP en modo **baseline** y
  **API scan** (no ataque activo completo contra Azure sin avisar al equipo).
- No se usan datos personales reales: el laboratorio carga los datos
  sintéticos de A13.
- Todo lo que se corra se anota con fecha y comando en la sección 5.

## 2. Herramientas

| Herramienta | Para qué | Versión usada |
|---|---|---|
| `pytest` (suite de la API) | Ronda 1: ataques de código repetibles | 9.1.1 |
| nmap | Ronda 2: puertos y servicios abiertos | PENDIENTE (anotar con `nmap --version`) |
| OWASP ZAP (imagen `ghcr.io/zaproxy/zaproxy:stable`) | Ronda 2: pruebas de la API y de la web | PENDIENTE (anotar la versión que imprima) |

## 3. Ronda 1: revisión dirigida con pruebas automáticas

Se partió de las amenazas más comunes para una API (lista OWASP API Security
Top 10) y se buscó, para cada una, **la prueba automática que la vigila**.
Donde no había, se escribió una.

| # | Ataque | Defensa | Evidencia (prueba) | Resultado |
|---|---|---|---|---|
| 1 | Inyección SQL (`' OR '1'='1`, `; DROP TABLE`) | Toda consulta recibe sus valores como parámetros; nadie arma SQL con texto | `tests/datos/test_sql_revision.py` (revisa todo el paquete) y `tests/web/test_entradas_hostiles.py` | Sin hallazgo |
| 2 | Inyección NoSQL (`{"$ne": ""}`, `$where`) | Los esquemas estrictos rechazan objetos donde va texto (422) | `tests/web/test_entradas_hostiles.py` | Sin hallazgo |
| 3 | Token alterado, sin firma, vencido o de otra llave | JWT HS256 con la llave del servidor y vencimiento obligatorio | `tests/seguridad/test_tokens.py` (alterado, sin firma, otra llave, vencido, sin `exp`); `tests/web/test_api.py::test_un_token_malo_siempre_da_el_mismo_401` | Sin hallazgo |
| 4 | Ver o cambiar datos de otra persona (IDOR) | La región y el usuario salen del **token**, nunca de la ruta ni del cuerpo; lo ajeno responde 404 igual que lo inexistente | `test_la_region_y_el_usuario_no_se_pueden_pedir_por_la_ruta_o_el_cuerpo`, `test_una_planta_ajena_es_404_y_no_repite_su_id` | Sin hallazgo |
| 5 | Usuario común usando rutas de administración | El rol se vuelve a leer en la base en cada llamada | `tests/web/test_admin.py` (403 sin consultar la base; admin desactivado es 401) | Sin hallazgo |
| 6 | Saber qué correos están registrados | Mismo 401 y mismo tiempo de cálculo para correo desconocido, contraseña mala y cuenta desactivada | `tests/servicios/test_cuentas.py::test_si_no_hay_cuenta_el_error_es_el_mismo_y_tarda_parecido` y `test_api.py::test_credenciales_malas_son_401_con_texto_generico` | Sin hallazgo |
| 7 | **Adivinar contraseñas sin parar (fuerza bruta)** | **No había límite** | Ver hallazgo F-01 | **Hallazgo, corregido** |
| 8 | Cuerpo gigante o `Content-Length` raro | 413 antes de leer el cuerpo | `test_un_cuerpo_mayor_al_tope_es_413_y_no_llega_al_servicio`, `test_un_content_length_raro_es_413` | Sin hallazgo |
| 9 | Una página web de otro origen llamando a la API | CORS solo para el origen configurado, sin credenciales de navegador | `tests/web/test_cors.py` (origen no permitido, localhost en producción, falso localhost) | Sin hallazgo |
| 10 | Datos sensibles en respuestas y registros | Errores genéricos; la bitácora no guarda contraseñas ni tokens ni correos | `tests/web/test_bitacora_accesos.py::test_nunca_se_escribe_contrasena_token_correo_ni_consulta`; los mensajes de excepción no repiten lo recibido | Sin hallazgo |
| 11 | Respuestas guardadas en caché o con tipo adivinado | `Cache-Control: no-store` y `X-Content-Type-Options: nosniff` en toda respuesta | `test_toda_respuesta_lleva_las_cabeceras_de_seguridad` | Sin hallazgo |
| 12 | Credencial de un sensor usada en otra región o como persona | La credencial lleva región y sensor firmados | `tests/seguridad/test_dispositivos.py` | Sin hallazgo |

Limitación de esta ronda: son pruebas contra **servicios falsos** y la base
real en `test_integracion_api.py` (que se salta sin base de datos). No
sustituyen un escaneo del sistema desplegado: eso es la ronda 2.

## 4. Hallazgos

Escala: **Alta** (compromete cuentas o datos sin condiciones especiales),
**Media** (necesita condiciones o tiempo), **Baja** (informativa o de
endurecimiento).

### F-01 · Sin límite de intentos de inicio de sesión · Severidad Media · **Corregido**

- **Dónde:** `POST /sesion` (`ServicioDeCuentas.iniciar_sesion`).
- **Qué pasaba:** quien conociera un correo podía probar contraseñas sin
  límite. El hash `scrypt` encarece cada intento pero no lo impide.
- **Cómo se encontró:** al armar la tabla de la sección 3, la fila 7 no tenía
  ninguna defensa ni prueba.
- **Corrección:** `plantas/seguridad/limitador.py` cuenta los fallos por
  correo (por su HMAC). Al quinto fallo dentro de 5 minutos, la API responde
  **429** con `Retry-After` **sin consultar la base ni calcular ningún
  hash**. Un acierto reinicia el contador. Se cuenta igual un correo que no
  existe, para no delatar qué correos están registrados. Los valores se
  cambian con `API_LOGIN_INTENTOS` (3 a 50) y `API_LOGIN_VENTANA_SEGUNDOS`
  (30 a 86400).
- **Pruebas nuevas:** `tests/seguridad/test_limitador.py` (reloj falso),
  `tests/servicios/test_cuentas.py` (bloqueo aunque la contraseña sea la
  buena, correo desconocido, mayúsculas y espacios, no afecta a otro correo,
  acierto reinicia) y `tests/web/test_api.py::test_demasiados_intentos_son_429_con_retry_after`.
  Se comprobó que las pruebas fallan si se quita cualquiera de las tres
  llamadas al límite.
- **Limitaciones aceptadas (se defienden):**
  1. Vive en la memoria del proceso: se reinicia con la API y no se comparte
     entre procesos. Vale con una sola instancia, que es lo que se despliega.
  2. Alguien puede **bloquear a propósito** a una persona escribiendo su
     correo mal 5 veces. Se acepta: dura 5 minutos y no toca la cuenta ni los
     datos. Es el costo de frenar la adivinanza.
  3. No distingue por IP: detrás del proxy todas las peticiones llegan de la
     misma dirección y la cabecera `X-Forwarded-For` la puede inventar el
     cliente. Por eso se cuenta por correo.
  4. No frena a quien pruebe **una** contraseña en **muchas** cuentas
     (*password spraying*): cada correo lleva su propio contador. Lo que
     ayuda hoy es el costo de `scrypt` y que la contraseña debe medir entre 8 y 128
     caracteres (`contrasenas.py`). Queda
     como mejora posible subir el mínimo o rechazar contraseñas comunes; se
     revisa en la ronda 2.

### Hallazgos de la ronda 2 (PENDIENTE)

| ID | Dónde | Descripción | Severidad | Estado | Corrección y evidencia |
|---|---|---|---|---|---|
| F-02 | | | | | |

## 5. Ronda 2: nmap y ZAP (PENDIENTE; la corre Andrea)

Condiciones para empezar: C11 (firewall), C12 (proxy) y B21 desplegados en la
VM de Azure, y la API del laboratorio arriba. Antes de empezar, anotar fecha,
hora y la IP de la VM de Azure en la tabla de abajo.

### 5.1 Laboratorio (computadora de Andrea)

```powershell
# Qué puertos escuchan en tu computadora (solo los del laboratorio)
nmap -sV -T3 -p 5441-5443,27041-27043,8000 127.0.0.1 -oN docs\evidencias\b19_nmap_laboratorio.txt
```

Esperado: solo esos 7 puertos y solo en `127.0.0.1`. Todo lo demás cerrado.

```powershell
# ZAP baseline y API scan contra la API (dentro de la red del laboratorio)
docker run --rm --network plantas-lab -v "${PWD}\docs\evidencias:/zap/wrk:rw" `
  ghcr.io/zaproxy/zaproxy:stable zap-api-scan.py `
  -t http://plantas-api:8000/openapi.json -f openapi -r b19_zap_api_laboratorio.html
```

(`docs/openapi.json` es el mismo contrato; el servidor lo sirve en
`/openapi.json`.)

### 5.2 VM de Azure (solo con la autorización de Chris y sin denegación de servicio)

```powershell
# Reemplaza <IP-O-NOMBRE> por el nombre de la VM (docs/red.md)
nmap -sV -T3 -Pn <IP-O-NOMBRE> -oN docs\evidencias\b19_nmap_azure.txt
nmap -sU -p 51820 -T3 -Pn <IP-O-NOMBRE> -oN docs\evidencias\b19_nmap_azure_udp.txt
```

Esperado según el NSG de `docs/red.md`: abiertos solo **443/tcp** y
**51820/udp** (VPN). El **22/tcp** solo acepta la IP del administrador (/32):
desde cualquier otra IP debe verse `filtered`; si se ve `open`, es un
hallazgo. Cualquier otro puerto abierto también. Nada de `--script` de
categorías `dos`, `brute` ni `exploit`.

```powershell
docker run --rm -v "${PWD}\docs\evidencias:/zap/wrk:rw" `
  ghcr.io/zaproxy/zaproxy:stable zap-baseline.py `
  -t https://<IP-O-NOMBRE> -r b19_zap_baseline_azure.html
```

### 5.3 Registro de lo que se corrió

| Fecha y hora | Objetivo | Comando | Resultado resumido | Evidencia |
|---|---|---|---|---|
| PENDIENTE | | | | |

### 5.4 Qué hacer con cada alerta de ZAP

1. Abrir el reporte `.html` y revisar cada alerta de riesgo **Alto** y
   **Medio**.
2. Por cada una, decidir: **hallazgo real** (se agrega a la sección 4 con
   un ID, se corrige y se prueba), **falso positivo** (se anota por qué) o
   **riesgo aceptado** (se anota quién lo acepta).
3. Volver a correr la misma prueba después de corregir y guardar el reporte
   nuevo.

## 6. Declaración sobre las reglas de Microsoft (PENDIENTE)

**Se llena al terminar la ronda 2, solo si es verdad:**

> Las pruebas contra la VM de Azure se hicieron del `<fecha>` al `<fecha>`,
> solo sobre recursos del grupo `rg-skibidis-proyecto`, sin denegación de
> servicio, sin pruebas de carga y sin tocar recursos de otros clientes ni de
> Microsoft, siguiendo las reglas de pruebas de penetración vigentes en esa
> fecha (`<enlace>` consultado el `<fecha>`).
>
> Firma: Andrea Guadalupe Pérez Jiménez, `<fecha>`

## 7. Cómo se defiende

- **¿Qué es hackeo ético?** Atacar un sistema **propio y con permiso** para
  encontrar fallas antes que un atacante, y corregirlas. Aquí: autorización
  por escrito en la sección 1, reglas de Microsoft, intensidad baja.
- **¿Qué hace nmap y qué hace ZAP?** nmap descubre qué puertos y servicios
  están abiertos (la superficie de ataque de la red). ZAP prueba la aplicación
  web/API: inyecciones, cabeceras, autenticación.
- **¿Por qué el límite de intentos es por correo y no por IP?** Detrás del
  proxy todas las IP son la misma y `X-Forwarded-For` la inventa el cliente.
- **¿Qué falta?** Ver las secciones marcadas PENDIENTE.
