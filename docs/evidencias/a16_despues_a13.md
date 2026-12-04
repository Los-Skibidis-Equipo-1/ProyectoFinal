# A16 · Monitoreo de los nodos

## Estado de los nodos (despues_a13)

| Nodo | Regiones | Encendido | TLS | Escritor globales | Conexiones (con TLS) | Base | WAL | Aciertos de caché |
|---|---|---|---|---|---|---|---|---|
| norte | 1 | 00:46:53 | off | sí | 5 de 100 (0) | 241.6 MB | 448.0 MB | 99.88 % |
| centro | 2 | 00:46:55 | off | no | 1 de 100 (0) | 267.5 MB | 480.0 MB | 99.78 % |
| sur | 3 | 00:46:57 | off | no | 1 de 100 (0) | 242.2 MB | 432.0 MB | 99.79 % |

### Conexiones por cuenta

| Nodo | Cuenta | Estado | Conexiones | Con TLS |
|---|---|---|---|---|
| norte | plantas_replica | active | 5 | 0 |
| centro | plantas_replica | active | 1 | 0 |
| sur | plantas_replica | active | 1 | 0 |

### Replicación

| Nodo | Sentido | Nombre | Estado | Retraso / WAL retenido | Sin mensajes desde | TLS |
|---|---|---|---|---|---|---|
| norte | recibe | sub_frag_r3 | recibiendo | - | 00:00:05 | - |
| norte | sale | sub_fijos_centro | streaming | 0 B | - | NO |
| norte | sale | sub_fijos_sur | streaming | 0 B | - | NO |
| norte | sale | sub_frag_r1 | streaming | 0 B | - | NO |
| norte | sale | sub_glob_centro | streaming | 0 B | - | NO |
| norte | sale | sub_glob_sur | streaming | 0 B | - | NO |
| norte | slot | sub_fijos_centro | activo | 218.9 kB | - | - |
| norte | slot | sub_fijos_sur | activo | 218.9 kB | - | - |
| norte | slot | sub_frag_r1 | activo | 218.9 kB | - | - |
| norte | slot | sub_glob_centro | activo | 218.9 kB | - | - |
| norte | slot | sub_glob_sur | activo | 218.9 kB | - | - |
| centro | recibe | sub_fijos_centro | recibiendo | - | 00:00:02 | - |
| centro | recibe | sub_frag_r1 | recibiendo | - | 00:00:02 | - |
| centro | recibe | sub_glob_centro | recibiendo | - | 00:00:02 | - |
| centro | sale | sub_frag_r2 | streaming | 0 B | - | NO |
| centro | slot | sub_frag_r2 | activo | 210.6 kB | - | - |
| sur | recibe | sub_fijos_sur | recibiendo | - | 00:00:05 | - |
| sur | recibe | sub_frag_r2 | recibiendo | - | 00:00:02 | - |
| sur | recibe | sub_glob_sur | recibiendo | - | 00:00:05 | - |
| sur | sale | sub_frag_r3 | streaming | 0 B | - | NO |
| sur | slot | sub_frag_r3 | activo | 190.3 kB | - | - |

### Avisos

- Ninguno: todas las copias y suscripciones están activas.

## Crecimiento del almacenamiento (antes_a13 → despues_a13)

| Nodo | Base antes | Base después | Crecimiento | |
|---|---|---|---|---|
| norte | 9.5 MB | 241.6 MB | +232.0 MB | ██████████████████ |
| centro | 9.5 MB | 267.5 MB | +258.0 MB | ████████████████████ |
| sur | 9.4 MB | 242.2 MB | +232.8 MB | ██████████████████ |

### norte

| Tabla | Filas antes | Filas después | Tamaño antes | Tamaño después | Crecimiento | |
|---|---|---|---|---|---|---|
| cuidado | 0 | 559 862 | 176.0 kB | 128.0 MB | +127.9 MB | ████████████████████ |
| planta | 0 | 139 899 | 200.0 kB | 34.0 MB | +33.8 MB | █████ |
| directorio_correo | 0 | 100 000 | 40.0 kB | 28.1 MB | +28.1 MB | ████ |
| usuario | 0 | 63 749 | 144.0 kB | 19.2 MB | +19.0 MB | ███ |
| sensor | 0 | 67 787 | 72.0 kB | 12.3 MB | +12.2 MB | ██ |
| alerta | 0 | 37 961 | 104.0 kB | 10.8 MB | +10.7 MB | ██ |
| auditoria | 0 | 47 | 104.0 kB | 104.0 kB | +0 B |  |
| especie | 0 | 38 | 128.0 kB | 128.0 kB | +0 B |  |
| estado | 0 | 32 | 56.0 kB | 56.0 kB | +0 B |  |
| fragmento | 0 | 3 | 56.0 kB | 56.0 kB | +0 B |  |
| region | 0 | 3 | 40.0 kB | 40.0 kB | +0 B |  |
| *MongoDB* lectura_sensor | 0 | 36 500 | 20.0 kB | 10.7 MB | +10.7 MB | |

### centro

| Tabla | Filas antes | Filas después | Tamaño antes | Tamaño después | Crecimiento | |
|---|---|---|---|---|---|---|
| cuidado | 0 | 632 106 | 176.0 kB | 144.1 MB | +143.9 MB | ████████████████████ |
| planta | 0 | 158 085 | 200.0 kB | 38.4 MB | +38.2 MB | █████ |
| directorio_correo | 0 | 100 000 | 40.0 kB | 28.1 MB | +28.1 MB | ████ |
| usuario | 0 | 72 014 | 144.0 kB | 21.8 MB | +21.6 MB | ███ |
| sensor | 0 | 76 748 | 72.0 kB | 14.1 MB | +14.0 MB | ██ |
| alerta | 0 | 42 466 | 104.0 kB | 12.0 MB | +11.9 MB | ██ |
| auditoria | 0 | 3 | 32.0 kB | 32.0 kB | +0 B |  |
| especie | 0 | 38 | 128.0 kB | 128.0 kB | +0 B |  |
| estado | 0 | 32 | 56.0 kB | 56.0 kB | +0 B |  |
| fragmento | 0 | 3 | 56.0 kB | 56.0 kB | +0 B |  |
| region | 0 | 3 | 40.0 kB | 40.0 kB | +0 B |  |
| *MongoDB* lectura_sensor | 0 | 36 600 | 20.0 kB | 10.8 MB | +10.7 MB | |

### sur

| Tabla | Filas antes | Filas después | Tamaño antes | Tamaño después | Crecimiento | |
|---|---|---|---|---|---|---|
| cuidado | 0 | 563 194 | 168.0 kB | 128.3 MB | +128.1 MB | ████████████████████ |
| planta | 0 | 140 904 | 192.0 kB | 34.2 MB | +34.0 MB | █████ |
| directorio_correo | 0 | 100 000 | 40.0 kB | 28.1 MB | +28.1 MB | ████ |
| usuario | 0 | 64 237 | 144.0 kB | 19.4 MB | +19.3 MB | ███ |
| sensor | 0 | 68 531 | 72.0 kB | 12.3 MB | +12.3 MB | ██ |
| alerta | 0 | 38 075 | 72.0 kB | 10.9 MB | +10.8 MB | ██ |
| auditoria | 0 | 1 | 32.0 kB | 32.0 kB | +0 B |  |
| especie | 0 | 38 | 128.0 kB | 128.0 kB | +0 B |  |
| estado | 0 | 32 | 56.0 kB | 56.0 kB | +0 B |  |
| fragmento | 0 | 3 | 56.0 kB | 56.0 kB | +0 B |  |
| region | 0 | 3 | 40.0 kB | 40.0 kB | +0 B |  |
| *MongoDB* lectura_sensor | 0 | 26 900 | 20.0 kB | 7.9 MB | +7.9 MB | |

