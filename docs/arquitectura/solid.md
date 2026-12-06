# Principios SOLID en la API y cobertura mínima (B17)

Este documento dice **dónde se ven los cinco principios en el código real de
`api/plantas/`**, qué prueba respalda cada uno y qué **no** cumple todavía.
Cada ejemplo se puede abrir y comprobar. Las pruebas que respaldan la nota
están en `api/tests/test_principios_solid.py` y corren en el CI: si un cambio
rompe la estructura, falla.

## Cómo está organizado

| Capa | Para qué sirve | Importa de |
|---|---|---|
| `dominio/` | Reglas y clases del negocio (plantas, lecturas, excepciones) | nada |
| `seguridad/` | Contraseñas, tokens, HMAC del correo, credencial de sensores | `dominio` |
| `datos/` | PostgreSQL, MongoDB, archivos JSON y CSV | `dominio` |
| `analisis/` | Limpieza con pandas y gráficas | `dominio`, `datos` |
| `servicios/` | Casos de uso (cuentas, plantas, lecturas, ingesta) | `dominio`, `datos`, `seguridad` |
| `web/` | FastAPI: rutas, CORS, errores, bitácora de accesos | todas las anteriores |

Las dependencias solo apuntan hacia abajo. La prueba
`test_cada_capa_solo_importa_de_las_capas_de_abajo` lo comprueba leyendo los
`import` de cada archivo.

## S · Responsabilidad única

Cada módulo tiene una sola razón para cambiar:

- `seguridad/` tiene un módulo por tema: `contrasenas.py` (scrypt),
  `tokens.py` (JWT), `correo.py` (HMAC del correo) y `dispositivos.py`
  (credencial de sensor). Cambiar el algoritmo del hash no toca los tokens.
- `servicios/` separa casos de uso: `cuentas.py`, `jardin.py`,
  `administracion.py`, `lecturas.py` (leer) e `ingesta.py` (escribir).
- `web/` separa preocupaciones transversales: `cors.py`, `errores.py`,
  `accesos.py` (bitácora) y `rutas.py`.

**Limitación:** `datos/repositorio.py` mezcla en un solo archivo (más de 700
líneas, 27 funciones) usuarios, plantas, cuidados, especies, alertas y
sensores: tiene más de una razón para cambiar. Lo correcto sería una pieza por
agregado (usuarios, plantas, alertas...). No se dividió por el riesgo de tocar
código ya probado contra la base real; queda como mejora conocida.

## O · Abierto para extender, cerrado para modificar

`dominio/lecturas.py` define `LecturaSensor` como clase abstracta. Cada
subclase declara su `tipo` y **se registra sola** (`__init_subclass__`), así que
`LecturaSensor.desde_documento` crea la clase correcta sin un `if` por tipo.
Hoy hay dos (`LecturaHumedad` y `LecturaAmbiente`); agregar un tercer sensor es
escribir una subclase nueva, sin editar la base ni las otras dos.

*Prueba:* `test_un_tipo_de_sensor_nuevo_se_agrega_sin_tocar_las_demas_clases`
define un sensor de luz dentro de la prueba y comprueba que se guarda y se
reconstruye sin cambiar nada más.

## L · Sustitución de Liskov

Donde el código espera un `LecturaSensor` funciona cualquiera de sus
subclases: todas responden a `resumen()`, `a_documento()` y
`humedad_para_planta()` con el mismo contrato (por ejemplo,
`humedad_para_planta()` devuelve `None` salvo en la de humedad, y la API solo
toca la planta cuando no es `None`; ver `servicios/ingesta.py`).

*Pruebas:* `test_cualquier_lectura_se_usa_igual_por_la_clase_base` ejecuta lo
mismo sobre cada tipo, y `test_cada_tipo_registrado_tiene_su_ejemplo_en_esta_prueba`
obliga a que todo tipo nuevo pase por ella. También
`tests/dominio/test_lecturas.py::test_cada_tipo_responde_distinto_al_mismo_mensaje`.

## I · Segregación de interfaces

Los clientes no dependen de métodos que no usan porque las piezas son
pequeñas y separadas: leer lecturas (`ServicioDeLecturas`) y escribirlas
(`ServicioDeIngesta`) son clases distintas; la credencial de sensor
(`CredencialesDeDispositivo`), el HMAC (`CalculadoraDeHmac`) y los tokens
(`ServicioDeTokens`) también. Una ruta de lectura nunca recibe el servicio que
escribe.

**Limitación:** no hay `Protocol` ni clases abstractas para los servicios; la
segregación es por diseño de las clases, no por interfaces declaradas.

## D · Inversión de dependencias

Los servicios **reciben** lo que necesitan por el constructor en vez de
crearlo: `ServicioDeLecturas(nodos, repositorio, ahora=...)` y
`ServicioDeIngesta(nodos, repositorio, credenciales, ahora=...)`. La
aplicación se arma en un solo lugar: `crear_app(servicios, configuracion_cors)`
recibe un objeto `Servicios`, y `servicios_desde_entorno()` es el único sitio
que crea las piezas reales a partir del entorno (`.env`).

Por eso las pruebas pasan piezas falsas y no necesitan base de datos:
`tests/servicios/falsos.py` (`NodosFalsos`, `Falso`),
`RepositorioFalso` en `tests/servicios/test_lecturas.py` y `test_ingesta.py`, y
`crear_app(...)` con servicios falsos en `tests/web/`. La regla de capas de
arriba impide que `dominio` dependa de los detalles (bases de datos, web).

**Limitación:** los servicios anotan los tipos concretos (`Nodos`,
`RepositorioDeLecturas`) y no una interfaz; sustituirlos funciona por
«duck typing» y por convención, no porque el lenguaje lo exija.

## Cobertura mínima de 60 % y el CI

- `api/pyproject.toml` fija `fail_under = 60` en `[tool.coverage.report]`:
  `pytest --cov=plantas` falla si la cobertura de líneas baja de 60 %.
- El CI (`.github/workflows/ci.yml`, job «API (Python) - estilo, seguridad, dependencias y pruebas») corre en
  cada push y en cada pull request: `pip-audit`, `ruff check`,
  `ruff format --check`, `bandit` y `pytest --cov`. Sin PostgreSQL ni MongoDB
  se saltan las pruebas de integración (se corren en el laboratorio), y aun así
  la cobertura de líneas medida fue de alrededor de 99 %.
- Evidencia de que el CI **falla** bajo 60 %: `docs/evidencias/b17_cobertura_falla.md`.

## Qué comprobar al defenderlo

1. Abrir `dominio/lecturas.py` y mostrar el registro automático de subclases.
2. Correr `python -m pytest tests/test_principios_solid.py -v`.
3. Romper a propósito la regla de capas (por ejemplo, importar
   `plantas.datos` desde `dominio`) y ver que la prueba falla.
4. Explicar las tres limitaciones de arriba y cómo se arreglarían.
