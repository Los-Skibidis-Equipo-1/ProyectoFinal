# A16 · Monitoreo de los nodos

## Estado de los nodos (antes_a13)

| Nodo | Regiones | Encendido | TLS | Escritor globales | Conexiones (con TLS) | Base | WAL | Aciertos de caché |
|---|---|---|---|---|---|---|---|---|
| norte | 1 | 00:00:27 | off | sí | 5 de 100 (0) | 9.5 MB | 16.0 MB | 99.41 % |
| centro | 2 | 00:00:28 | off | no | 1 de 100 (0) | 9.5 MB | 16.0 MB | 99.31 % |
| sur | 3 | 00:00:30 | off | no | 1 de 100 (0) | 9.4 MB | 16.0 MB | 99.29 % |

### Conexiones por cuenta

| Nodo | Cuenta | Estado | Conexiones | Con TLS |
|---|---|---|---|---|
| norte | plantas_replica | active | 5 | 0 |
| centro | plantas_replica | active | 1 | 0 |
| sur | plantas_replica | active | 1 | 0 |

### Replicación

| Nodo | Sentido | Nombre | Estado | Retraso / WAL retenido | Sin mensajes desde | TLS |
|---|---|---|---|---|---|---|
| norte | recibe | sub_frag_r3 | recibiendo | - | 00:00:01 | - |
| norte | sale | sub_fijos_centro | streaming | 0 B | - | NO |
| norte | sale | sub_fijos_sur | streaming | 0 B | - | NO |
| norte | sale | sub_frag_r1 | streaming | 0 B | - | NO |
| norte | sale | sub_glob_centro | streaming | 0 B | - | NO |
| norte | sale | sub_glob_sur | streaming | 0 B | - | NO |
| norte | slot | sub_fijos_centro | activo | 401.5 kB | - | - |
| norte | slot | sub_fijos_sur | activo | 401.5 kB | - | - |
| norte | slot | sub_frag_r1 | activo | 401.5 kB | - | - |
| norte | slot | sub_glob_centro | activo | 401.5 kB | - | - |
| norte | slot | sub_glob_sur | activo | 401.5 kB | - | - |
| centro | recibe | sub_fijos_centro | recibiendo | - | 00:00:01 | - |
| centro | recibe | sub_frag_r1 | recibiendo | - | 00:00:01 | - |
| centro | recibe | sub_glob_centro | recibiendo | - | 00:00:01 | - |
| centro | sale | sub_frag_r2 | streaming | 0 B | - | NO |
| centro | slot | sub_frag_r2 | activo | 301.8 kB | - | - |
| sur | recibe | sub_fijos_sur | recibiendo | - | 00:00:00 | - |
| sur | recibe | sub_frag_r2 | recibiendo | - | 00:00:00 | - |
| sur | recibe | sub_glob_sur | recibiendo | - | 00:00:00 | - |
| sur | sale | sub_frag_r3 | streaming | 0 B | - | NO |
| sur | slot | sub_frag_r3 | activo | 82.9 kB | - | - |

### Avisos

- Ninguno: todas las copias y suscripciones están activas.

