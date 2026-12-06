# B21 · Prueba del README por otra persona

Fecha: 2026-12-06. Quien probó: **Alexa Yalee Sánchez Tejeda**, que no escribió el README. Quien lo reporta aquí: Andrea, a partir de lo que Alexa le fue pasando por mensaje (las salidas de la consola no se guardaron como archivo; abajo va el fragmento final que Alexa pegó).

Se clonó el repositorio en una carpeta nueva (`prueba-readme`) y se siguió la sección «Cómo ejecutarlo (una sola computadora)» del README.

## Qué falló y qué se cambió

| Paso | Qué pasó | Causa | Cambio |
|---|---|---|---|
| 2 | `A11: 0 de 28 OK y 1 errores`: `password authentication failed for user "postgres"` | Alexa ya tenía el laboratorio de su clon original. El proyecto de Docker (`plantas-lab`) y los contenedores tienen nombres fijos, así que se reutilizaron sus volúmenes, con la contraseña del `.env` de aquel clon, y el paso 1 había creado un `.env` distinto | README y tabla de errores de `docs/despliegue.md` |
| 3 | `required variable MONGO_CENTRO_HOST is missing` | El `.env` que copió era anterior a que la API corriera en Docker | Se resolvió volviendo a correr el paso 1, que agrega lo que falta |
| 4 | La conexión se cerró; `plantas-api` en `Restarting (1)`; el registro decía `Configuración inválida en JWT_SECRET: sigue con el valor de ejemplo` | Su `.env` viejo tenía `JWT_SECRET` con el valor de ejemplo; el paso 1 solo avisa de eso («cámbiala a mano») y el aviso es fácil de pasar por alto | README: leer lo que imprime el paso 1 y esperar a `healthy` en el paso 4 |

Después de cambiar `JWT_SECRET` a mano y volver a levantar la API, la prueba terminó bien. Fragmento de la consola de Alexa (pasos 3 a 5 del README, copiado tal cual lo pegó):

```
✔ Container plantas-api  Started
PS C:\Users\alexa\prueba-readme> Invoke-RestMethod http://127.0.0.1:8000/salud
estado
------
ok
PS C:\Users\alexa\prueba-readme> docker ps --filter name=plantas-api --format "table {{.Names}}\t{{.Status}}"
NAMES         STATUS
plantas-api   Up About a minute (healthy)
PS C:\Users\alexa\prueba-readme> docker compose -f docker-compose.yml -f docker-compose.laboratorio.yml down
✔ Container plantas-api  Removed
PS C:\Users\alexa\prueba-readme> docker compose -f db\lab\docker-compose.yml --env-file .env down
✔ Container pg-sur / mongo-centro / mongo-sur / pg-norte / mongo-norte / pg-centro  Removed
✔ Network plantas-lab  Removed
```

Es decir: `/salud` respondió `ok`, `plantas-api` quedó `healthy` y el paso 5 apagó la API, los 6 contenedores de los nodos y la red. No se pegó la salida de los pasos 2 a 4 de la segunda vuelta completa; el paso 2 ya había terminado con «Listo: 3 nodos instalados… la replicación funcionando y los 3 MongoDB preparados».

## Lo que esta prueba NO demuestra

- No fue una máquina limpia: Alexa tenía el laboratorio y su propio `.env`. El caso «primera vez, sin nada» solo lo cubre el paso 1 de esa corrida, que sí generó un `.env` nuevo.
- Se siguió el README con tres arreglos sobre la marcha, no «al pie de la letra». Con los cambios de este pull request habría que repetirlo una vez, idealmente en una computadora sin el laboratorio.
- No se probó el compose de Azure con el Dockerfile nuevo (lo debe confirmar Chris).
