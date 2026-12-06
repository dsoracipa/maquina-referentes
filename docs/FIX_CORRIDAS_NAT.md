# Fix: pestaña Corridas rompía con `finished_at` vacío (NaT)

## Causa
Una corrida en marcha o caída tiene `finished_at = NULL`. `pd.DataFrame(runs)` lo vuelve `NaT`.
`NaT` es una subclase de `datetime`, así que `ui._dt` lo trataba como fecha válida y
`fmt_datetime` llamaba `NaT.astimezone(...)`, que lanza `ValueError`
(`pandas/_libs/tslibs/nattype.pyx`). El error salía en `dashboard.py`, columna `Fin` del historial.

## Cambios
| Archivo | Líneas | Qué |
|---|---|---|
| `app/ui.py` | 78-122 | `_dt` devuelve `None` para None, NaN, NaT (`v != v`), texto vacío, "NaT"/"nan" y basura; protege `replace(tzinfo)`. Nuevo `_bogota` (astimezone protegido). `fmt_date` y `fmt_datetime` usan `_bogota` y aceptan `vacio=` (por defecto `—`). |
| `dashboard.py` | 510-512 | Los 6 contadores de `runs` pasan por `to_numeric(...).fillna(0).astype(int)` (candidatos, viral, nicho, nuevos, duplicados, errores): el gráfico, la tabla y los totales no fallan con None/NaN. |
| `dashboard.py` | 519-520 | `Fin` usa `fmt_datetime(v, vacio="en curso")`; `Inicio` queda con `—`. |
| `tests/test_dashboard_corridas.py` | nuevo | Tests de abajo. |

Otras llamadas revisadas (`dashboard.py` 218 `fmt_date(published_at)`, 298-299 KPI "Última corrida", `ui.kpis`,
`ui.sort_rows`): usan `fmt_date`/`fmt_datetime` (ya protegidos) o datos crudos de la DB, sin pandas. No hay otro
`astimezone`/`strftime` sobre fechas de pandas. No existe una columna de duración en la pestaña.

## Entradas probadas
None, `float('nan')`, `pd.NaT`, `""`, `"   "`, `"nat"`, `"NaT"`, `"basura"`, `pd.Timestamp` con zona UTC,
con zona -05:00 y sin zona (se toma UTC), `datetime` con y sin zona, `Series.map` con hueco (mismo camino del dashboard).

## Tests nuevos (`tests/test_dashboard_corridas.py`)
- `test_corridas_con_una_corrida_sin_finished_at`: AppTest headless del dashboard, DB falsa; fila sin `finished_at` ni contadores. Sin excepción; `Fin` = "en curso".
- `test_corridas_todas_sin_finished_at_ni_contadores`: todas las filas vacías. Sin excepción.
- `test_fmt_datetime_sin_dato` (7 casos), `test_fmt_datetime_nat_de_pandas`, `test_fmt_datetime_timestamp_con_y_sin_zona`.

Con el código viejo, 9 de estos 11 fallan (ValueError de NaT). Con el fix pasan.

## Resultado
- Tests nuevos + `test_ui.py`: 40 passed.
- Suite completa: **144 passed**.

## Commit y push
- Commit del fix: `c2dc6f3` en `main` local.
- Push: **pendiente**. Con `GIT_TERMINAL_PROMPT=0` y `GCM_INTERACTIVE=never` falló: `could not read Username for 'https://github.com'` (no hay credenciales en este equipo).
- Comando pendiente, anotado en `docs/PENDIENTE_PUSH.md`: `git push origin main`
- Streamlit Cloud se actualiza solo cuando `main` llegue a GitHub.
