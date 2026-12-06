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

## Interruptores idea-5 (por defecto OFF)

Se activan en `.env`. Enciéndelos solo si una corrida muestra que ayudan.

- `USE_SCRIPT_JUDGE` — Gemini puntúa el guion; si es bajo, reescribe una vez y se
  queda con el mejor (ante fallo, conserva el original).
- `USE_EMBED_DEDUP` — embeddings de Gemini para detectar casi-duplicados además
  del dedup exacto (usa pgvector o coseno en memoria).
- `USE_QUERY_PLANNER` — Gemini propone queries nuevas a partir de los ganadores;
  si falla, cae a la lista fija.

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

Cubren: filtro viral (bordes exactos 500k/30k, `None`), dedup + upsert,
casi-duplicado por embeddings, rotación/paginación/confirmación de Short y
re-escaneo de canales ganadores, y el pipeline completo con mocks (aislamiento de
fallos, tope de resultados, registro de corridas).
