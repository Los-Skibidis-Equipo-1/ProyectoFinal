# Pruebas de la app Flutter (C8)

Todas corren con `flutter test` dentro de `app/` y en el CI (job `app-flutter`), junto con `flutter analyze`.

## Qué se prueba

| Archivo | Capa | Qué comprueba |
|---|---|---|
| `lista_plantas_test.dart` | Pantalla | **Lista:** plantas con especie y espacio, ícono de estado del sensor, mensaje de lista vacía, abrir detalle, abrir formulario, una columna en teléfono y cuadrícula de 2 (tableta) o 3 (escritorio) columnas |
| `formulario_planta_test.dart` | Pantalla | **Formulario de alta:** error en cada campo obligatorio, límites de 80 y 200 caracteres, que con datos inválidos no guarde, opciones de especie y de tipo de espacio (los 4 del `CHECK` de la base), calendario, alta completa y error al guardar sin red |
| `riego_test.dart` | Pantalla | **Riego:** último y próximo riego (atrasado, al día, nunca regada), registrar con y sin cantidad, cantidades inválidas (0, 20001, letras, decimales), cancelar, error sin red, que atiende la alerta de riego pendiente, y sin desbordes del diálogo a 360, 800 y 1280 px |
| `riego_logica_test.dart` | Dominio, datos y controlador | `proximoRiego` (como `fn_proximo_riego`), días de calendario, validaciones, `Planta.conRiego`, que el repositorio imite a `sp_registrar_riego` (atiende solo el riego pendiente de esa planta y no las alertas de humedad; rechaza planta inexistente, fecha futura y cantidad inválida) y el controlador con `Exito` y `Fallo` |
| `detalle_planta_test.dart` | Pantalla | Estados del sensor en el detalle, planta inexistente, desbordes de lista, formulario y detalle, y "sin red → Reintentar" |
| `alertas_perfil_test.dart` | Pantalla | Alertas, filtros, atender, perfil y cierre de sesión |
| `formularios_test.dart` | Pantalla | Inicio de sesión y registro (incluye correo repetido y contraseña incorrecta) |
| `navegacion_test.dart` | Pantalla | Rutas protegidas y navegación adaptativa |
| `dominio_test.dart`, `validaciones_test.dart` | Dominio | Reglas de negocio y validaciones |
| `datos_test.dart` | Datos | Repositorios en memoria |
| `controladores_test.dart` | Controlador | Controladores con repositorios en memoria y con repositorios falsos que fallan |
| `arquitectura_test.dart` | Todas | Reglas de dependencias entre capas |

`test/apoyo/app_de_prueba.dart` tiene lo que comparten las pruebas de pantalla: `montarApp` (abre la app con sesión, en una ruta y con un tamaño de pantalla), `tocar`, `escribir`, `elegir` y el repositorio falso `RepositorioQueFallaAlGuardar`.

## Cómo se prueba "sin desbordes"

En una prueba de Flutter, si un widget no cabe (desborde), Flutter lanza un error y la prueba falla. Las pruebas abren cada pantalla con `tester.view.physicalSize` a 360, 800 y 1280 px y revisan `tester.takeException()`.

## Cómo correrlas

```
cd app
flutter analyze
flutter test
```

Una sola: `flutter test test/riego_test.dart`. Una sola prueba por nombre: `flutter test --plain-name "cancelar no registra nada"`.
