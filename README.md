# Máquina de referentes virales — Gimnasios (YouTube Shorts)

Encuentra videos virales de gimnasio en YouTube Shorts, comprueba con **código**
que de verdad son virales, los analiza, guarda y escribe un guion de 30–60 s para
un gimnasio en Bogotá. Se corre una y otra vez: cada corrida trae contenido
**nuevo** y nunca duplica lo ya guardado.

Prueba técnica para 30X. Nicho: **gimnasios**. Plataforma: **YouTube Shorts**.
Todo en capas gratis ($0).

## Qué hace, paso a paso

```
Source(YouTube) → ViralFilter(código) → Dedup → VideoAnalyzer(Gemini)
    → NicheJudge(Gemini) → ScriptWriter(Gemini) → [ScriptJudge] → Store(Postgres)
```

1. **Buscar** — YouTube Data API v3. Lista rotatoria de queries (español + inglés
   + hashtags de gym), `videoDuration=short`. Re-escanea los "canales ganadores"
   (los que ya dieron un referente) leyendo su playlist de subidas, así cada
   corrida pesca contenido nuevo. El índice de rotación y los `pageToken` por
   query se guardan en la tabla `app_state`. Confirma que es Short (≤ 180 s).
2. **Filtrar (solo código)** — `views ≥ 500.000` **y** `likes ≥ 30.000`. Si falta
   vistas o likes, se rechaza. Nunca interviene una IA aquí.
3. **Juez de nicho** — Gemini Flash decide si el video es adaptable a un gimnasio.
4. **Análisis de video** — se pasa la URL de YouTube directamente a Gemini, que
   extrae: resumen, transcripción (si puede), hook, beats con timestamps, texto en
   pantalla, CTA y "por qué funcionó" (3 puntos).
5. **Guion** — Gemini escribe un guion de 30–60 s para un gimnasio en Bogotá,
   siguiendo la estructura del original beat por beat (JSON estructurado).
6. **Guardar** — Supabase Postgres, `UNIQUE(platform, video_id)` + upsert. Tabla
   `runs` con todos los contadores. Un fallo por video no mata la corrida;
   reintentos con backoff ante límites de Gemini; tope de resultados por corrida.

## Módulos (cada paso es intercambiable)

| Interfaz (`app/interfaces.py`) | Implementación | Archivo |
|---|---|---|
| `Source` | `YouTubeSource` | `app/youtube_source.py` |
| `QueryPlanner` | `FixedQueryPlanner` / `GeminiQueryPlanner` | `app/queries.py` |
| `ViralFilter` | `ThresholdViralFilter` | `app/viral_filter.py` |
| `Dedup` | `ExactDedup` / `EmbedDedup` | `app/dedup.py` |
| `NicheJudge` | `GeminiNicheJudge` | `app/llm_steps.py` |
| `VideoAnalyzer` | `GeminiVideoAnalyzer` | `app/llm_steps.py` |
| `ScriptWriter` | `GeminiScriptWriter` | `app/llm_steps.py` |
| `ScriptJudge` | `GeminiScriptJudge` | `app/llm_steps.py` |
| `Store` | `PostgresStore` | `app/store.py` |

El cableado está en `app/factory.py`; el orquestador en `app/pipeline.py`.

## Interruptores idea-5

Se cambian en `.env` / secrets. Solo se encendió el que una prueba real mostró útil
(detalle en `docs/ENTREGA.md`; reproducible con `python -m scripts.flag_experiment`):

| Flag | Estado | Por qué |
|---|---|---|
| `USE_SCRIPT_JUDGE` | **ON** | 4 de 12 guiones reales puntuaron < 7; reescritos con el comentario del juez subieron a 7, 9, 10 y 8 |
| `USE_EMBED_DEDUP` | OFF | 0 pares casi duplicados (coseno ≥ 0.92) en 36 referentes; el dedup exacto basta |
| `USE_QUERY_PLANNER` | OFF | cada corrida ya llena su tope de 12 con la lista fija + canales ganadores |

- `USE_SCRIPT_JUDGE` — Gemini puntúa el guion; si es bajo, reescribe una vez y se
  queda con el mejor (ante fallo, conserva el original).
- `USE_EMBED_DEDUP` — embeddings de Gemini para detectar casi-duplicados además
  del dedup exacto (usa pgvector o coseno en memoria).
- `USE_QUERY_PLANNER` — Gemini propone queries nuevas a partir de los ganadores;
  si falla, cae a la lista fija.

## Modelos y cuota gratis

Por defecto todo usa `gemini-3.5-flash-lite` (capa gratis: ~500 pedidos/día, 15/min).
`gemini-2.5-flash` ya no está disponible para cuentas nuevas y `gemini-3.8-flash`
solo da ~20 pedidos/día gratis. Si la cuota diaria se agota, la corrida se corta
limpia y lo anota en `runs.notes`; los videos no procesados se toman en la próxima.

## Métricas extra (solo código)

Cada referente guarda además: `comment_count`, `like_rate` (likes/vistas), `comment_rate`,
`views_per_day` (vistas ÷ días desde la publicación, mínimo 1 día), `channel_subs` y
`x_canal` = vistas ÷ suscriptores del canal (un canal chico que se vuelve viral dice que ganó
el **formato**). Cada corrida refresca las estadísticas de todo lo guardado
(`python -m scripts.refresh_metrics [--missing] [--only ID ...]` lo hace a mano). La búsqueda
suma una pasada extra con sesgo Latam (`regionCode` rotando CO/MX/AR/CL/PE + `relevanceLanguage=es`,
`LATAM_PAGES_PER_RUN=0` la apaga); el filtro viral (500.000 vistas Y 30.000 likes) y el dedup se
aplican igual después. La migración es idempotente (`ensure_schema` / `schema.sql`).

## Patrones (pestaña «Patrones»)

- **Números por código** (`app/patterns.py`, pandas, determinista): cuántos videos usan cada rasgo
  («8 de 34»), lift de vistas y like_rate con vs sin el rasgo (con n y marca «confiable»), combinaciones
  de 2-3 rasgos que se repiten, duración y cortes por 10 s, tipo de gancho vs vistas, y 5 hallazgos
  con sus cifras marcados «respaldado por datos».
- **Grupos de videos parecidos** (`app/clusters.py`): embedding de Gemini del texto de análisis
  (formato + rasgos + gancho + resumen) guardado en `referentes.embedding` (JSONB), k-means en numpy con
  k ≤ 6 elegido por silhouette, y UN llamado a Gemini por grupo para nombrarlo. Sin scikit-learn.
- La página siempre muestra N y que correlación no es causa. «Usar / evitar / probar» lo decide el dueño.

`python -m scripts.patterns` imprime el reporte; `--cluster` calcula embeddings que falten
(nunca repite los ya guardados), agrupa y nombra (un grupo con los mismos miembros conserva su nombre).

## Dashboard

Pestañas **Referentes | Patrones | Corridas | Cómo funciona**, KPIs arriba, filtros en la barra lateral
(gancho, formato visual, audio, tono, tema, rango de vistas, corrida, texto), tarjetas con miniatura y
detalle «Original | Tu guion» con descarga `.md` y copiar. Capturas en `docs/screenshots/`
(`python -m scripts.screenshots`, necesita `pip install playwright` y Chrome). Ver `docs/DISENO.md`.

## Scripts útiles

- `python -m scripts.refresh_metrics [--missing] [--only ID ...]` — refresca vistas, likes, comentarios, suscriptores y métricas.
- `python -m scripts.patterns [--cluster] [--only ID ...] [--force-embed]` — patrones y grupos.
- `python -m scripts.screenshots` — capturas del dashboard (1440 y 390 px).

- `python -m scripts.dedup_proof` — prueba de cero duplicados + filtro viral sobre la DB.
- `python -m scripts.smoke` — chequea Supabase, Gemini y YouTube.
- `python -m scripts.flag_experiment 12` — experimento de los flags idea-5.
- `python -m scripts.show_one [video_id]` — muestra un referente con su guion.
- `python -m scripts.regen_scripts [--force] [video_id ...]` — rehace análisis (con formato) y guion de los referentes guardados, en serie, sin buscar ni borrar; si algo falla deja la fila como estaba.
- `python -m scripts.formato_proof` — revisa que ningún guion invente a alguien hablando a cámara ni cambie el formato sin explicarlo, que todo rasgo esté en el vocabulario fijo (`app/vocab.py`), y muestra un `GROUP BY` por rasgo.

## Correr en local

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements-dev.txt
copy .env.example .env            # y rellena tus claves
psql "%SUPABASE_DB_URL%" -f schema.sql   # aplica el esquema (o pégalo en Supabase SQL Editor)
python -m app.run                 # una corrida por CLI
streamlit run dashboard.py        # dashboard local
```

## Correr solo / repetir

- **CLI:** `python -m app.run`
- **Botón:** "Correr ahora" en el dashboard.
- **Programado:** GitHub Actions (`.github/workflows/run.yml`), cron cada 6 h +
  `workflow_dispatch`. Usa los secrets del repo.

## Secretos

Nunca se imprimen, loguean ni commitean. `.env` está en `.gitignore`.
Variables: `GEMINI_API_KEY`, `YOUTUBE_API_KEY`, `SUPABASE_URL`,
`SUPABASE_SERVICE_KEY`, `SUPABASE_DB_URL`. Ver `.env.example`.

En Actions: `gh secret set <NOMBRE>`. En Streamlit Cloud: Settings → Secrets
(ver `.streamlit/secrets.toml.example`).

## Tests

```bash
pytest -q
```

133 tests. Cubren: métricas (fórmulas y datos faltantes), pasada Latam, patrones (conteos, lift,
combinaciones), grupos (k-means, silhouette, nombre con Gemini simulado), ayudas del dashboard
(formatos, filtros, orden, HTML escapado), filtro viral (bordes exactos 500k/30k, `None`), dedup + upsert,
casi-duplicado por embeddings, rotación/paginación/confirmación de Short y
re-escaneo de canales ganadores, y el pipeline completo con mocks (aislamiento de
fallos, tope de resultados, registro de corridas).
