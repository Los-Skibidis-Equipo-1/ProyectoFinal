# T4 · Guion de la presentación y demostración

Issue #65 · Equipo 01 «Los Skibidis» · Duración: **15 minutos**

## 1. Formato

- **No usamos diapositivas.** El apoyo visual es la landing page del producto: una página que presenta el sistema como si lo vendiéramos. La navegamos con su menú de arriba (Cómo funciona, Diseño, Datos, Seguridad, Equipo).
- **Lo que no está en la landing se muestra en vivo:** la app real (Chris) y las tres gráficas de `docs/graficas/` (Andrea).
- **Prueba de falla en vivo:** los profesores nos dijeron que no se hace en la presentación. Si alguien la pide, se corre `db/lab/ensayo_a12.ps1` en la máquina de Alexa (dura menos de un minuto; evidencias en `docs/evidencias/a19_ensayos.md`).
- **Regla para hablar:** la página es el fondo, no el texto que se lee. Cada quien explica con sus palabras.

## 2. Reparto del tiempo

| Minuto | Qué se ve en pantalla | Quién habla | Materia que cubre |
|---|---|---|---|
| 0:00–1:30 | Landing · portada y franja de cifras | Alexa | Todas |
| 1:30–5:00 | **App real en vivo** (celular y web) | Chris | Dispositivos Móviles |
| 5:00–6:00 | Landing · Diseño (paleta) | Chris | Dispositivos Móviles |
| 6:00–9:30 | Landing · Datos y «Así viaja tu información» | Alexa | Ingeniería de Datos |
| 9:30–12:00 | API y las 3 gráficas (`docs/graficas/`) | Andrea | Programación Python |
| 12:00–14:00 | Landing · Seguridad | Andrea y Chris | Seguridad |
| 14:00–15:00 | Landing · Equipo y cierre | Los tres | — |

## 3. Guion por bloque

Los puntos son ideas para decir, no frases para leer.

### Bloque 1 · Apertura (Alexa, 1:30)
- Saludo y presentación del equipo: «Somos Los Skibidis y hicimos *Plantas*».
- El problema: la gente olvida regar o riega de más. Para quién es: cualquier persona con plantas en casa u oficina.
- La propuesta en una frase: un sensor mide la humedad, la app avisa cuándo regar y funciona con o sin sensor, con o sin internet.
- Señalar la franja de cifras: «Esto no es una maqueta: lo probamos con 100 000 usuarios sintéticos y en 3 servidores».
- Transición: «Chris les va a enseñar la app funcionando».

### Bloque 2 · Demo de la app (Chris, 3:30)
Orden sugerido (Chris lo ajusta a lo que ya probó en C19):
1. Abrir la app en el celular Android e iniciar sesión.
2. **Mis plantas:** registrar una planta eligiendo su especie del catálogo (38 especies con fuente de la guía G837 de la Universidad de Nebraska).
3. Mostrar el **escáner de etiqueta** con la cámara.
4. **Detalle de planta** y **panel de humedad**; si hay una lectura baja, mostrar la **alerta**.
5. **Registrar riego** y ver el próximo riego.
6. Quitar la red (modo avión) para enseñar el **aviso de conexión** y que las plantas siguen ahí (SQLite local).
7. Abrir la misma cuenta en la **web** (`https://skibidis-plantas.chilecentral.cloudapp.azure.com`) y, si da tiempo, en **Windows**: mismo código en Flutter, tres plataformas.
- Transición: «¿Y por qué se ve así?» → sección Diseño de la landing.

### Bloque 3 · Diseño (Chris, 1:00)
- Material Design 3 con un solo color semilla verde: de ahí salen botones, tarjetas, fondos y el modo oscuro. Por eso se ve igual en las tres plataformas.
- El ámbar solo aparece en alertas de sed; las alertas se distinguen por luminosidad y no solo por color, pensando en personas con daltonismo.
- Transición: «Detrás de la app hay una base distribuida; Alexa la explica».

### Bloque 4 · Datos (Alexa, 3:30)
- **Fragmentación horizontal por región** (PostgreSQL 16, particiones LIST por `region_id`): Norte 35.5 %, Centro 36.4 %, Sur 28.1 % de la población del Censo 2020. Movimos estados para que ningún nodo cargue con más del 40 % (D-01, opción B).
- **Réplica en anillo** Norte → Centro → Sur → Norte: cada región tiene copia en el nodo vecino.
- **Postura CAP:** los fragmentos y el directorio de correos son CP (un solo escritor por región; el directorio es síncrono); las lecturas de sensores en MongoDB son AP.
- **Falla de un nodo:** promoción manual con quórum 2 de 3 (`promover.sh`), la región vuelve a escribir en menos de 35 s, y `reincorporar.sh` lo regresa. Lo ensayamos (A12, A19).
- **Rendimiento con carga real** (A18): las consultas de la app tardan 0.008–0.07 ms con índices contra 3.7–122 ms sin ellos.
- **MongoDB por región** con validador, índices y TTL para que las lecturas viejas se borren solas.
- Señalar el diagrama «Así viaja tu información»: App → HTTPS → API en Azure → VPN → los 3 nodos.
- Transición: «Andrea les enseña qué hace la API con esos datos».

### Bloque 5 · Python y gráficas (Andrea, 2:30)
- La API en Python: registro, sesión con token, plantas, riegos y la ingesta de sensores con su propia credencial firmada (HMAC); la API no inserta alertas, las crea el trigger de la base.
- Limpieza de datos con pandas (B8): marca atípicos, no inventa faltantes.
- Abrir las tres gráficas de `docs/graficas/`:
  1. Humedad promedio por planta.
  2. Plantas con más alertas de riego.
  3. Especies por región.
- Las gráficas usan una cuenta de solo lectura (`plantas_reportes`) y cada PNG trae su CSV con los mismos números.
- Transición: «Todo esto viaja y se guarda protegido» → sección Seguridad.

### Bloque 6 · Seguridad (Andrea y Chris, 2:00)
- **Andrea:** correos guardados como HMAC, contraseñas solo como hash, vistas enmascaradas para reportes, roles separados (la API solo escribe en su región), bitácora de accesos sin contraseñas ni tokens, aviso de privacidad conforme a la LFPDPPP.
- **Chris:** HTTPS con Let's Encrypt, VPN WireGuard en estrella con centro en Azure, SSH endurecido, firewall nftables que bloquea por omisión, fail2ban y Suricata como IDS.
- **(Alexa si sobra tiempo):** TLS 1.3 con CA propia entre nodos (`verify-full`) y respaldos cifrados con AES-256 y sello HMAC, restaurados en otra instancia.

### Bloque 7 · Cierre (los tres, 1:00)
- Cada quien dice en una línea qué hizo (sección Equipo de la landing).
- Una frase de cierre: «Ninguna planta más olvidada».
- Mencionar que el uso de IA está declarado en `docs/bitacora-ia.md` y que cada uno puede explicar y modificar su parte sin IA.
- «Gracias, ¿preguntas?»

## 4. Si algo falla durante la presentación

| Problema | Qué hacemos |
|---|---|
| La web de Azure no carga | Seguir con el celular y Windows; mencionar la evidencia de `docs/pruebas-plataformas.md` |
| El celular no tiene red | Usar la app de Windows o la web desde la laptop |
| La landing no abre | Abrir el README y `docs/registro-decisiones.md` en GitHub |
| Nos pasamos de tiempo | Recortar el bloque 3 (Diseño) y la parte de Windows del bloque 2 |

## 5. Lista antes de empezar

- [ ] Landing abierta en pantalla completa (botón Play) y compartida con el equipo.
- [ ] App instalada en el celular con sesión iniciada y una planta con alerta.
- [ ] Web de Azure probada el mismo día (`/api/salud` en `ok`).
- [ ] Gráficas de `docs/graficas/` abiertas en otra pestaña.
- [ ] Laboratorio de Alexa listo por si piden la prueba de falla.
- [ ] Cargadores, adaptador HDMI y celular con brillo alto.

## 6. Ensayos

El criterio del issue pide que la demo completa corra en el tiempo asignado sin intervención.

| Fecha | Duración | ¿Sin intervención? | Qué ajustamos | Presentes |
|---|---|---|---|---|
| | | | | |

## 7. Uso de IA

El guion lo propuso Claude a partir de la landing page y del repositorio (IA: asistido). El equipo lo revisó, lo ajustó en el ensayo y cada integrante explica su bloque sin IA.
