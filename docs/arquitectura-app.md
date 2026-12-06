# Arquitectura de la app Flutter (C7)

**Patrón:** MVVM (Modelo – Vista – Modelo de vista) con repositorios, que es la arquitectura que recomienda la guía oficial de Flutter. Decisión registrada como D-07 en `registro-decisiones.md`.

## Capas

```mermaid
flowchart TD
    subgraph UI["ui/ — Vista"]
        P[Pantallas y widgets]
    end
    subgraph VM["ui/estado/ — Modelo de vista"]
        CS[ControladorSesion]
        CP[ControladorPlantas]
    end
    subgraph D["datos/ — Acceso a datos"]
        IS[[RepositorioSesion<br/>interfaz]]
        IP[[RepositorioPlantas<br/>interfaz]]
        MS[RepositorioSesionMemoria]
        MP[RepositorioPlantasMemoria]
        API[(Repositorios de la API<br/>en la integración)]
    end
    subgraph DOM["dominio/ — Lógica de negocio (Dart puro)"]
        E[Planta, Alerta, Usuario<br/>validaciones, catálogos, Resultado]
    end

    P -->|lee estado y pide acciones| CS & CP
    CS --> IS
    CP --> IP
    MS -. implementa .-> IS
    MP -. implementa .-> IP
    API -. implementará .-> IS & IP
    P & CS & CP & IS & IP --> E
```

| Capa | Carpeta | Qué hace | Puede importar |
|---|---|---|---|
| Dominio | `lib/dominio/` | Entidades (`Planta`, `Alerta`, `Usuario`), reglas de negocio (estado del sensor, hidratación, qué alertas requieren sensor, filtros), validaciones, catálogos de la base y `Resultado`. | Nada de Flutter ni de otras capas |
| Datos | `lib/datos/` | Interfaces `RepositorioPlantas` y `RepositorioSesion`, sus implementaciones en memoria y `ErrorDatos`. | Dominio |
| Modelo de vista | `lib/ui/estado/` | `ControladorPlantas` y `ControladorSesion` (`ChangeNotifier`): guardan el estado, llaman a los repositorios y convierten errores en `Fallo`. | Dominio y **solo las interfaces** de datos |
| Vista | `lib/ui/` (resto) | Pantallas y widgets. Leen el estado de los controladores y les piden acciones. | Dominio y controladores; **nunca** `datos/` |

`lib/app.dart` es la **raíz de composición**: el único archivo que crea las implementaciones (`...Memoria`) y se las pasa a los controladores. Para conectar la API solo cambia ese archivo.

`test/arquitectura_test.dart` lee los `import` de cada archivo y falla si alguien rompe estas reglas, así que el CI las vigila.

## Flujo de una acción (agregar planta)

1. `PantallaNuevaPlanta` valida el formulario con las reglas de `dominio/validaciones.dart`.
2. Llama `ControladorPlantas.agregar(NuevaPlanta(...))`.
3. El controlador llama `RepositorioPlantas.agregarPlanta(...)`; no sabe si es memoria o la API.
4. Si sale bien, el controlador actualiza su lista y llama `notifyListeners()`: la lista, la insignia y el perfil se redibujan. Devuelve `Exito(planta)`.
5. Con el riego, el controlador además vuelve a leer plantas y alertas del repositorio, porque registrar un riego también atiende las alertas `riego_pendiente` (como `sp_registrar_riego`): la fuente de verdad son los datos.
6. Si el repositorio lanza `ErrorDatos`, el controlador devuelve `Fallo(mensaje)`. La pantalla nunca recibe una excepción: hace `switch` sobre el `Resultado` (clase `sealed`, el analizador obliga a atender los dos casos).

## Widgets Stateful y Stateless

Regla: **Stateful solo si el widget guarda algo que nadie más necesita** (estado efímero). El estado que comparten varias pantallas vive en los controladores.

| Widget | Tipo | Por qué |
|---|---|---|
| `AppPlantas` | Stateful | Crea los controladores y el router una sola vez y los libera en `dispose`. |
| `PantallaLogin`, `PantallaRegistro`, `PantallaNuevaPlanta`, `DialogoRiego` | Stateful | Llave del formulario, controladores de texto, selección, fecha, error o "guardando". |
| `CampoPassword` | Stateful | Si la contraseña se ve o no. |
| `PanelHumedad` | Stateful | El interruptor de alertas de humedad de esa pantalla. |
| `TarjetaRiego` | Stateful | Si se está guardando el riego (para desactivar el botón). |
| `PantallaAlertas` | Stateful | El filtro elegido. |
| `PantallaPlantas`, `PantallaDetallePlanta`, `PantallaPerfil`, tarjetas, `MarcoAdaptativo`, `VistaCarga` | Stateless | Solo dibujan lo que les da el controlador o sus parámetros. |

## Cómo se conectará la API

1. Crear `datos/repositorio_plantas_api.dart` y `datos/repositorio_sesion_api.dart` que **implementen las mismas interfaces** (convertir JSON ↔ entidades del dominio; errores HTTP → `ErrorDatos`).
2. En `app.dart`, cambiar `RepositorioPlantasMemoria()` por `RepositorioPlantasApi(...)`.
3. Pantallas, controladores, dominio y pruebas de widget **no cambian**.

## Tema visual (paleta jardín)

El tema está en `lib/ui/tema.dart` y se aplica en `app.dart` (`temaClaro()` y `temaOscuro()`).

- **Marca y navegación:** verde hoja (`#2E7D4F`, principal), verde salvia (`#6B8F71`, secundario), terracota (`#B8663B`, acentos) y fondo crema (`#F6F5EE`). Son tonos tranquilos, para que no compitan con los avisos.
- **Colores de estado** (`ColoresEstado`, una extensión del tema): cada pantalla los pide por su significado y no por su valor, así que se cambian en un solo lugar.

| Nivel | Color (claro) | Cuándo |
|---|---|---|
| Óptimo | verde `#2E7D4F` | Riego al día y humedad en el rango ideal |
| Atención | ámbar `#B36B00` | Riego hoy, sensor sin lecturas recientes, sin conexión |
| Crítico | coral `#C62828` | Riego atrasado, humedad fuera de rango, alertas de humedad |

- **Dónde se ven:** el círculo y el borde de cada planta en la lista (`estado_planta.dart` decide el nivel con las mismas reglas del dominio), el próximo riego del detalle, el aviso y la barra de humedad, las alertas pendientes (borde y círculo según su urgencia), el aviso de sin conexión y el globo de alertas en la barra.
- **Accesibilidad:** el color nunca va solo. Cada estado también tiene ícono y texto (tooltip o lector de pantalla), porque hay personas que no distinguen el verde del rojo.

## Pantalla de Inicio (resumen del jardín)

`lib/ui/inicio/pantalla_inicio.dart` reemplaza el marcador de posición de C3. Todo se calcula en la app con lo que ya trajo el `ControladorPlantas` (sin pedir nada nuevo a la API) y con `estadoDePlanta`, la misma regla que pinta la lista:

- saludo con el nombre (o el correo) y la fecha;
- titular con el color del peor estado («3 plantas necesitan atención» o «Todas tus plantas están bien»);
- contadores de plantas críticas, en atención y bien;
- la lista de las que necesitan algo, de la más urgente a la menos, con su motivo; al tocarlas se abre su detalle;
- las alertas pendientes, con acceso a Alertas;
- accesos rápidos (agregar planta y escanear etiqueta) y un consejo de cuidado distinto cada día.

**Por qué Alertas puede verse vacía:** las alertas las crea la base de datos. Las de humedad salen de un trigger cuando llega una lectura del sensor fuera de rango (una planta sin sensor nunca genera una), y ningún proceso crea todavía las de riego pendiente. El Inicio sí muestra el riego atrasado, porque lo calcula la app.
