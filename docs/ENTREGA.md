# Entrega — Máquina de referentes virales (30X)

**Nicho:** Gimnasios · **Plataforma:** YouTube Shorts · **Costo:** $0 (capas gratis)

## Links

- **Código (GitHub):** https://github.com/dsoracipa/maquina-referentes-30x
- **Dashboard:** pendiente del clic del dueño en share.streamlit.io (pasos abajo). El dashboard ya se probó sin servidor contra la base real (`python -m scripts.check_dashboard`): 36 referentes, 3 corridas, botón «Correr ahora», sin errores.
- **Corrida por GitHub Actions (corrida 2):** https://github.com/dsoracipa/maquina-referentes-30x/actions/runs/47617046335
- **Programado:** `.github/workflows/run.yml`, cron cada 6 h + botón manual (`workflow_dispatch`).

### Publicar el dashboard (2 minutos, lo hace el dueño)

1. Entra a https://share.streamlit.io con tu cuenta de GitHub (`dsoracipa`).
2. **Create app → Deploy a public app from GitHub.**
3. Repository: `dsoracipa/maquina-referentes-30x` · Branch: `main` · Main file path: `dashboard.py`.
4. **Advanced settings:** Python `3.12`. En **Secrets** pega el contenido del archivo local `.streamlit/secrets.toml` (ya generado desde tu `.env`; no está en git).
5. **Deploy.** Copia la URL `https://….streamlit.app` y reemplaza la línea «Dashboard» de arriba.

## Las 3 corridas (tabla `runs`, Supabase)

Salida de `python -m scripts.runs_table`:

| run_id | inicio (UTC) | fin | candidates | passed_viral | passed_niche | new_saved | duplicates_skipped | errors | dónde |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-06 06:11 | 06:13 | 42 | 14 | 12 | 12 | 0 | 2 | local (`python -m app.run`) |
| 2 | 2026-12-06 06:16 | 06:18 | 69 | 19 | 12 | 12 | 1 | 3 | GitHub Actions |
| 3 | 2026-12-06 06:19 | 06:20 | 67 | 16 | 12 | 12 | 2 | 1 | local (`python -m app.run`) |

Cada corrida trajo **12 referentes nuevos** (el tope por corrida), **todos con guion**. Las corridas 2 y 3 encontraron videos ya guardados y los saltaron (1 y 2). `errors` son videos que Gemini no pudo abrir (403) o límites momentáneos; no se guardan y no frenan la corrida.

## Prueba de cero duplicados

Consulta (en `scripts/dedup_proof.py`):

```sql
SELECT platform, video_id, COUNT(*) AS n
FROM referentes
GROUP BY platform, video_id
HAVING COUNT(*) > 1;
-- resultado: 0 filas
```

Resultado completo de `python -m scripts.dedup_proof`:

```json
{
  "total_referentes": 36,
  "distintos_platform_video_id": 36,
  "sin_duplicados": true,
  "con_guion": 36,
  "guiones_completos (hook+desarrollo+cta)": 36,
  "min_views (>=500000)": 805434,
  "min_likes (>=30000)": 31956,
  "max_duration_seconds (<=180)": 90,
  "filas_duplicadas (deben ser 0)": 0
}
```

Además la tabla tiene `UNIQUE(platform, video_id)` y el guardado es un upsert, así que la base no acepta un duplicado aunque el código fallara.

## Interruptores idea-5

Probados con datos reales (`python -m scripts.flag_experiment 12`):

| Flag | Estado | Evidencia |
|---|---|---|
| `USE_SCRIPT_JUDGE` | **ON** | De 12 guiones guardados, 4 puntuaron < 7 (scores 5, 4, 6, 5). Reescritos una vez con el comentario del juez subieron a 7, 9, 10 y 8. Si la reescritura falla, se queda el original. |
| `USE_EMBED_DEDUP` | OFF | 0 pares casi duplicados (coseno ≥ 0.92) entre los 36 títulos. El dedup exacto ya basta; encenderlo solo añadiría llamadas. |
| `USE_QUERY_PLANNER` | OFF | Cada corrida ya llena su tope de 12 con la lista fija rotatoria + canales ganadores. Sin escasez de candidatos, no hay qué mejorar todavía. |

Nota: las 3 corridas de la tabla se hicieron con el juez apagado; quedó encendido después del experimento, para las corridas siguientes.

## Casos borde probados (38 tests, `pytest -q`)

- Filtro viral: exactamente 500.000 / 30.000 pasa; 499.999 vistas o 29.999 likes rechaza; vistas `None`, likes `None`, ambos `None` y 0 rechazan; umbral configurable.
- Dedup: exacto por `(platform, video_id)`; upsert inserta una vez y luego actualiza; casi-duplicado por embeddings; texto distinto no es duplicado.
- YouTube: rotación de queries entre corridas; paginación guardada en DB; un video de 5 min 1 s no es Short; re-escaneo de canales ganadores.
- Pipeline con mocks: solo guarda virales; no duplica entre corridas; rechaza fuera de nicho; todo guardado tiene guion; respeta el tope; un video que falla no mata la corrida; registra la corrida.
- Gemini: modelo caído (404) no guarda nada; guion incompleto o análisis vacío se rechazan; cuota diaria agotada corta la corrida limpia; el detector de rate limit no confunde la URL `generativelanguage` con «rate».

## Guion del video de 3 minutos (para el dueño)

| Tiempo | Qué mostrar | Qué decir |
|---|---|---|
| 0:00–0:20 | README en GitHub, el diagrama del pipeline | «Esta máquina busca Shorts virales de gimnasio, los filtra con código, los analiza y escribe un guion para un gym en Bogotá.» |
| 0:20–0:50 | `app/viral_filter.py` y los tests | «El filtro es código puro: 500 mil vistas y 30 mil likes. Si falta un número, no pasa. Ninguna IA opina aquí.» |
| 0:50–1:40 | Dashboard: abre un referente | Muestra vistas, likes, cuenta, fecha y el video. A la izquierda la estructura original (hook, beats, por qué funcionó); a la derecha el guion beat por beat con tomas y texto en pantalla. |
| 1:40–2:10 | Tabla «Historial de corridas» | «Tres corridas, 12 nuevos cada una, duplicados saltados. Rota queries, pagina y re-escanea canales que ya ganaron.» |
| 2:10–2:35 | GitHub → Actions → «Run workflow» (o el botón «Correr ahora») | «Corre sola cada 6 horas. También con un botón.» |
| 2:35–3:00 | `scripts/dedup_proof.py` en terminal | «36 referentes, 36 distintos, 0 duplicados, todos con guion. Y el juez de guion se encendió porque lo probé: subió los 4 guiones flojos.» |

## Qué hice, qué faltó, qué haría con una semana más

Construí una máquina en Python que corre sola: busca Shorts de gimnasio en YouTube con queries rotatorias y re-escaneando los canales que ya dieron un referente, aplica el filtro viral en código (500 mil vistas y 30 mil likes, sin IA), descarta lo fuera de nicho con Gemini, analiza cada video pasándole la URL a Gemini (resumen, transcripción, gancho, beats con tiempos, texto en pantalla, CTA y por qué funcionó) y escribe un guion de 30 a 60 segundos para un gimnasio en Bogotá que sigue la estructura del original. Todo se guarda en Supabase sin duplicados, con un historial de corridas, un dashboard en Streamlit, una corrida programada cada 6 horas en GitHub Actions y 38 tests. Cada paso es una pieza intercambiable, y de las ideas extra solo encendí el juez de guion porque una prueba real mostró que mejora los guiones flojos. Faltó publicar el dashboard (necesita un clic en Streamlit Cloud), sumar TikTok e Instagram, y la cuota gratis de Gemini limita cuántos videos se procesan al día. Con una semana más: agregaría TikTok e Instagram vía Apify; haría que el planificador de queries aprenda de qué búsquedas dan más ganadores; ajustaría los embeddings y el umbral para detectar videos casi iguales entre plataformas; calibraría el juez de guion contra guiones que el equipo de 30X apruebe; añadiría un reporte semanal de tendencias; y pasaría el dashboard a Next.js con inicio de sesión.
