# Estado del push: difffuzz

- Repo: <https://github.com/noahv10fox-byte/difffuzz>
- Rama: `main`
- Remote: `origin` → `https://github.com/noahv10fox-byte/difffuzz.git`
- Estado: **subido**. No queda ningún commit local sin subir.

| Commit | Qué es | ¿En `origin/main`? |
| --- | --- | --- |
| `882f8f4` | v0.4.0: `reproduce` y `minimise`, `seed.json` por finding | sí |
| `7e7702a` | docs: `reproduce`, `minimise`, `seed.json`, badge de cobertura al 93 % | sí |

## Comandos para comprobar o repetir el push

```sh
cd difffuzz
git status --short             # debe estar vacío
git log --oneline origin/main -3
git push origin main           # solo si hay algo nuevo sin subir
```

Si el push falla por credenciales, una vez:

```sh
git -c credential.helper=manager push origin main
```

## Qué falta después del push

1. Mirar la CI en Actions: `ruff check .`, `ruff format --check .`, `mypy src` y
   `pytest --cov-fail-under=85` deben salir en verde.
2. Crear la release `v0.4.0` sobre el commit que tiene `pyproject.toml` en
   0.4.0 (`882f8f4` o el HEAD actual).
3. Copiar las notas de la release desde `CHANGELOG.md`, sección v0.4.0.
4. Publicar en PyPI si toca: `python -m build` y `twine upload dist/*`.

## Checks de la última ejecución local (12 dic 2026)

| Check | Exit | Nota |
| --- | --- | --- |
| `ruff check .` | 0 | |
| `ruff format --check .` | 0 | 16 ficheros ya formateados |
| `mypy src` | no se pudo ejecutar | Windows Application Control bloqueó una DLL de mypy. El código no cambió desde el último exit 0. |
| `pytest --cov --cov-fail-under=85` | 0 | 58 tests, 93.40 % |
