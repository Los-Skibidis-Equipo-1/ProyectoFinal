# B17: el CI falla si la cobertura baja de 60 %

Fecha: 2026-12-04. Se comprobó con dos corridas reales de GitHub Actions del
job «API (Python) - estilo, seguridad, dependencias y pruebas» (`.github/workflows/ci.yml`).

## 1. Con el código y las pruebas reales: pasa

- Rama: `feature/andrea-b17-solid-cobertura-ci`.
- Corrida: https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/actions/runs/47449822743
- Resultado del paso «Pruebas y cobertura mínima de 60 %»:

```
Required test coverage of 60.0% reached. Total coverage: 99.68%
2808 passed, 92 skipped
```

Los pasos anteriores (`pip-audit`, `ruff check`, `ruff format --check` y
`bandit`) también salieron en verde.

## 2. Con 4000 funciones sin pruebas: falla

- Rama de demostración (**no se integra**): `test/andrea-ci-cobertura-baja`.
  Solo agrega `api/plantas/demo_sin_pruebas.py` con 4000 funciones que
  ninguna prueba ejecuta; todo lo demás es igual a la rama anterior.
- Corrida: https://github.com/Los-Skibidis-Equipo-1/ProyectoFinal/actions/runs/47450075236
- Resultado: el paso «Pruebas y cobertura mínima de 60 %» termina en
  `failure` y la corrida completa en `failure`:

```
TOTAL    11128   8010    28%
FAIL Required test coverage of 60.0% not reached. Total coverage: 28.02%
```

## Cómo se obtiene el umbral

`api/pyproject.toml` tiene `fail_under = 60` en `[tool.coverage.report]`. El
job corre `python -m pytest --cov=plantas`: pytest-cov usa ese valor y, si la
cobertura queda por debajo, el comando termina con error y el job falla.

## Para repetirlo

1. Crear una rama desde la de B17 y agregar un archivo grande sin pruebas dentro
   de `api/plantas/` (por ejemplo, miles de funciones sencillas).
2. Subir la rama (el CI corre en cada push) y abrir la pestaña **Actions**.
3. El job «API (Python) - estilo, seguridad, dependencias y pruebas» debe terminar en rojo en el último paso.
4. Borrar la rama de demostración; los enlaces de las corridas se conservan
   mientras GitHub guarde el historial de Actions.
