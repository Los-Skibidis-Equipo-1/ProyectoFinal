# Ingesta de lecturas de sensores (B15)

Cómo llega una lectura de un sensor al sistema, quién puede mandarla y qué
pasa después. Código: `api/plantas/seguridad/dispositivos.py` (credencial),
`api/plantas/servicios/ingesta.py` (los pasos), la ruta `POST /lecturas` y el
simulador `api/plantas/simulador/sensores.py`.

## El recorrido de una lectura

```
sensor ──POST /lecturas──▶ API ─1─▶ credencial (HMAC)
        Authorization:            ─2─▶ PostgreSQL: sensor activo, su planta y su dueña
        Bearer pl1.…              ─3─▶ validar la lectura (rangos, fecha con zona, no futura)
                                  ─4─▶ MongoDB de la región: guardar (idempotente)
                                  ─5─▶ PostgreSQL: UPDATE planta.humedad_actual
                                                        └─▶ trigger A6 crea la alerta
```

El orden importa:

- **Primero MongoDB y después la planta**, para que la planta nunca muestre una
  humedad que no quedó guardada (acuerdo con la base del 2026-11-26).
- **La API nunca inserta una alerta.** PostgreSQL no puede reaccionar a una
  inserción en MongoDB, así que la API actualiza `planta.humedad_actual` y
  `fecha_ultima_lectura`; sobre ese `UPDATE` se dispara el trigger de A6, que
  crea la alerta (una sola pendiente por tipo) y atiende las que ya no
  corresponden. Una prueba revisa que ninguna consulta de la ingesta menciona
  la tabla `alerta`.
- Solo las lecturas de **humedad del suelo** tocan la planta; las de ambiente
  solo se guardan en MongoDB.

## La credencial de dispositivo

Un sensor no es una persona: no inicia sesión ni usa un token de 7 días. Tiene
una credencial **que solo sirve para mandar lecturas de ese sensor**:

    pl1.<región>.<sensor_id>.<firma>      firma = HMAC-SHA256(DISPOSITIVO_HMAC_KEY,
                                                 "dispositivo|v1|<región>|<sensor_id>")

| Propiedad | Cómo se logra |
|---|---|
| No hay secretos en la base | La firma se recalcula; no se guarda nada. |
| Una por sensor y región | Cambiar la región o el sensor invalida la firma. |
| No sirve como sesión de persona | Tiene otra forma y otra llave que `JWT_SECRET`; las rutas de personas no la aceptan (y al revés). |
| No se puede fabricar | Hace falta `DISPOSITIVO_HMAC_KEY`; la comparación es en tiempo constante. |
| Se revoca | Se desactiva el sensor (`sensor.activo = false`): la API lo revisa en la base en **cada** lectura. Cambiar la llave invalida todas. |
| Errores que no informan | Credencial mala, sensor inexistente y sensor desactivado dan el mismo 401. |

La credencial se emite una sola vez, con la llave en el entorno del servidor:

```
python -m plantas.seguridad.dispositivos --region 2 --sensor <uuid>
```

Se entrega a quien instala el sensor y, como una contraseña, no se anota en
bitácoras ni en el repositorio. `DISPOSITIVO_HMAC_KEY` es obligatoria para
que funcione la ingesta; si falta, la API arranca con la ingesta apagada
(`POST /lecturas` da 500 y se anota una advertencia), y si es débil, de
ejemplo o igual a otra llave, la API **no arranca**.

## Qué manda el sensor y qué se rechaza

```json
{"humedad_suelo_pct": 21.5}
{"temperatura_c": 24.5, "humedad_relativa_pct": 55, "timestamp": "2026-12-02T12:00:00-06:00"}
```

- Solo las medidas **del tipo del sensor** (el tipo sale de la base). Un sensor
  de humedad que manda `temperatura_c` recibe 422.
- **Nunca** `planta_id`, `region_id`, `sensor_id` ni `tipo`: la identidad sale
  de la credencial y de la base. Un campo de más es 422.
- Números reales (no texto, no `true`, no `NaN` ni infinito), en los rangos del
  dominio (humedad de 0 a 100 %, temperatura de −10 a 50 °C).
- `timestamp` opcional, texto ISO 8601 **con zona horaria**; si falta, se usa la
  hora del servidor. Se tolera un reloj adelantado hasta 60 s; más que eso es
  422.

## Respuestas

| Código | Cuándo |
|---|---|
| 201 | Lectura nueva guardada. |
| 200 | Ya estaba (mismo sensor y mismo instante). |
| 401 | Credencial mala, sensor inexistente o desactivado. |
| 409 | La planta ya no está activa (fallecida o regalada). |
| 413 / 422 | Cuerpo enorme, o un campo que no cumple (sin repetir lo recibido). |
| 503 | MongoDB o PostgreSQL no responden (`Retry-After: 5`): el sensor **debe reintentar**. |

El cuerpo trae `guardada` y `planta_actualizada`. `planta_actualizada = false`
no es un error: la lectura era de ambiente, o la planta ya tenía una lectura
igual o más nueva (una lectura atrasada no pisa a la última).

## Reintentos seguros

Si MongoDB guardó la lectura pero falló el `UPDATE` de la planta, el sensor
reintenta: el reintento se ve como duplicado (`guardada = false`) pero el
paso 5 se vuelve a ejecutar, y como solo cambia la planta si la lectura es más
nueva, repetirlo no hace daño.

## Simulador

Hace de sensor sin tener un ESP32. Los datos son sintéticos.

```powershell
$env:SENSOR_CREDENCIAL = "<la que dio plantas.seguridad.dispositivos>"
python -m plantas.simulador.sensores --url http://localhost:8000 `
    --tipo humedad --escenario seca --cantidad 12
```

Escenarios de humedad: `normal` (40–70 %), `seca` (baja hasta pasar de 10 %,
provoca la alerta de humedad baja) y `encharcada` (sube hasta pasar de 90 %).
La credencial se lee del entorno, no de un argumento, y nunca se imprime.
`--sin-enviar` solo muestra las lecturas.

## Cómo registrar un sensor

Todavía no hay una ruta para crear sensores (no es parte de B15). Se da de alta
en la tabla `sensor` del nodo de la región de la planta, como en
`db/tests/a3_pruebas_esquema.sql`:

```sql
INSERT INTO sensor (region_id, planta_id, tipo, es_simulado)
VALUES (2, '<planta_id>', 'humedad', true) RETURNING sensor_id;
```

y con ese `sensor_id` se emite la credencial.

## Límites que se declaran

- **No se probó contra un MongoDB real** (ver `docs/datos/lecturas-mongodb.md`):
  la prueba de integración usa PostgreSQL real y un MongoDB de mentira.
- No hay límite de lecturas por sensor ni por minuto: un sensor con la
  credencial puede mandar muchas. Un tope de frecuencia queda pendiente.
- La credencial no caduca: se revoca desactivando el sensor o cambiando la
  llave.
- Si una persona marca como atendida una alerta de humedad baja y la humedad
  sigue baja, no se crea otra hasta que cambie el valor: así lo definió el
  trigger de A6 (solo reacciona cuando `humedad_actual` cambia).
- El simulador usa `urllib` con `http`/`https` validado; en producción debe
  usarse `https` (TLS lo termina la infraestructura de C-).
