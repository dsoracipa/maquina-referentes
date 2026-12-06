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

El juez de guion ahora también mide **fidelidad de formato**: recibe el `formato` y el `why_it_worked` del original. En código (no solo en el prompt) baja a 3 o menos todo guion que cambie el tipo visual o el audio sin explicarlo en `adaptacion_formato`, que ponga a alguien hablando a cámara cuando en el original nadie habla, o que pida animación 3D (un gimnasio no la puede producir). Un puntaje bajo dispara la reescritura.

## Guiones fieles al formato del original

Lo que la gente ve da los likes, no solo lo que se dice. Por eso:

- **Análisis:** Gemini mira y escucha el video y guarda un objeto `formato`: `tipo_visual` (animacion_3d, animacion_2d, persona_a_camara, b_roll, grabacion_de_pantalla, mixto), `hay_persona_hablando`, `audio` (voz_en_off, voz_a_camara, dialogo, solo_musica, sin_voz, asmr), `musica`, `ritmo_de_cortes` (cortes cada 10 s), `estilo_texto_pantalla` y `elementos_visuales_clave`. Cada beat separa `lo_que_se_ve` de `lo_que_se_oye`, con `texto_en_pantalla` y `duracion_seg`.
- **Guion:** el guionista recibe el análisis completo y también mira el video. Mantiene formato y audio. Si un gimnasio en Bogotá no puede hacerlo tal cual (animación 3D), propone lo posible más cercano y lo dice en `adaptacion_formato` (`se_mantiene`, `cambia`, `por_que`). Si en el original nadie habla en pantalla y el guion inventa a alguien hablando a cámara, se reintenta una vez; si insiste, el guion se rechaza. `notas` salen del formato original.
- **Dashboard:** junto al guion, una tabla «Formato: original → guion» y la adaptación.
- **Regeneración:** `python -m scripts.regen_scripts` rehízo análisis y guion de los referentes guardados, en serie, sin buscar videos nuevos y sin borrar filas. 34 de 36 quedaron con formato. 2 (`FZfqEj-laVA`, `G6LLXIDi9Og`) recibieron una respuesta vacía de Gemini en 3 intentos y conservan su análisis y guion viejos; correr el script otra vez los reintenta.

Resultado de `python -m scripts.formato_proof`:

```json
{
  "total": 36,
  "con_formato": 34,
  "tipo_visual_original": {"b_roll": 3, "persona_a_camara": 18, "mixto": 10, "animacion_3d": 3},
  "guiones que adaptan el formato (y lo explican)": 13,
  "inventan persona hablando (deben ser 0)": [],
  "cambian formato sin explicar (deben ser 0)": [],
  "piden animación 3D que el gym no puede grabar (deben ser 0)": []
}
```

Tres ejemplos de la base:

| Video | Formato original | Guion ahora |
|---|---|---|
| «5 errores comunes del CURL de BÍCEPS» (@BlueGym Animation, 1.384.125 vistas) | animación 3D, nadie habla, voz en off, música electrónica, flechas, X roja / check verde, contador 1-5 | Antes: «Plano medio en la zona de rack, entrenador hablando a cámara», 3 errores de pierna. Ahora: animación 2D sencilla (CapCut) con voz en off, los 5 errores del curl, flechas rojas/verdes. `adaptacion_formato.cambia`: «de animación 3D compleja a animación 2D sencilla… en CapCut»; `por_que`: «un gimnasio local no cuenta con animadores 3D». CTA al gimnasio en Bogotá. |
| «Which Workout Split Is Actually Best?» (Jeff Nippard, 20,6 M) | persona a cámara, habla a cámara, sin música, tier list, calendarios | Entrenador sentado en un banco de la sede habla a cámara y arma la tier list de rutinas con calendarios encima. `cambia`: nada. |
| «Si no lo haces así lo estás haciendo mal» (Jynfits, 13,6 M) | b-roll, nadie habla, solo música, cámara fija, corte al ritmo | Dos tomas de una socia (mal / bien) con cámara fija en trípode, solo música, el corte en el drop. `cambia`: nada. |

## Casos borde probados (58 tests, `pytest -q`)

- Filtro viral: exactamente 500.000 / 30.000 pasa; 499.999 vistas o 29.999 likes rechaza; vistas `None`, likes `None`, ambos `None` y 0 rechazan; umbral configurable.
- Dedup: exacto por `(platform, video_id)`; upsert inserta una vez y luego actualiza; casi-duplicado por embeddings; texto distinto no es duplicado.
- YouTube: rotación de queries entre corridas; paginación guardada en DB; un video de 5 min 1 s no es Short; re-escaneo de canales ganadores.
- Pipeline con mocks: solo guarda virales; no duplica entre corridas; rechaza fuera de nicho; todo guardado tiene guion; respeta el tope; un video que falla no mata la corrida; registra la corrida.
- Gemini: modelo caído (404) no guarda nada; guion incompleto o análisis vacío se rechazan; cuota diaria agotada corta la corrida limpia; el detector de rate limit no confunde la URL `generativelanguage` con «rate».
- Formato: el análisis guarda `formato` y beats ve/oye; un `formato` que no es objeto queda vacío; el guionista recibe formato, why_it_worked, transcripción, beats y la URL del video; original sin nadie hablando + guion con «entrenador hablando a cámara» se reintenta y se corrige, y si insiste se rechaza; original con persona hablando sí permite hablar a cámara; «Nadie habla a cámara» no cuenta como violación; análisis viejos sin formato no disparan la regla; guion en 3D se reintenta y el juez lo baja; el juez baja un cambio de formato sin explicar, acepta uno explicado y aplica la regla aunque el modelo del juez falle; la regeneración salta los ya hechos, conserva la fila si el guion falla y para con la cuota agotada.

## Guion del video de 3 minutos (para el dueño)

| Tiempo | Qué mostrar | Qué decir |
|---|---|---|
| 0:00–0:20 | README en GitHub, el diagrama del pipeline | «Esta máquina busca Shorts virales de gimnasio, los filtra con código, los analiza y escribe un guion para un gym en Bogotá.» |
| 0:20–0:50 | `app/viral_filter.py` y los tests | «El filtro es código puro: 500 mil vistas y 30 mil likes. Si falta un número, no pasa. Ninguna IA opina aquí.» |
| 0:50–1:40 | Dashboard: abre «5 errores comunes del CURL de BÍCEPS» | Muestra vistas, likes, cuenta, fecha y el video. A la izquierda la estructura original (hook, beats, por qué funcionó). A la derecha la tabla «Formato: original → guion» (animación 3D con voz en off → animación 2D con voz en off), la adaptación explicada y el guion beat por beat: qué se ve, qué se oye, texto en pantalla y segundos. «Nadie habla en el original, así que nadie habla a cámara en el guion.» |
| 1:40–2:10 | Tabla «Historial de corridas» | «Tres corridas, 12 nuevos cada una, duplicados saltados. Rota queries, pagina y re-escanea canales que ya ganaron.» |
| 2:10–2:35 | GitHub → Actions → «Run workflow» (o el botón «Correr ahora») | «Corre sola cada 6 horas. También con un botón.» |
| 2:35–3:00 | `scripts/dedup_proof.py` en terminal | «36 referentes, 36 distintos, 0 duplicados, todos con guion. Y el juez de guion se encendió porque lo probé: subió los 4 guiones flojos.» |

## Qué hice, qué faltó, qué haría con una semana más

Construí una máquina en Python que corre sola: busca Shorts de gimnasio en YouTube con queries rotatorias y re-escaneando los canales que ya dieron un referente, aplica el filtro viral en código (500 mil vistas y 30 mil likes, sin IA), descarta lo fuera de nicho con Gemini, analiza cada video pasándole la URL a Gemini (resumen, transcripción, gancho, beats con lo que se ve y lo que se oye, texto en pantalla, CTA, por qué funcionó y el formato: tipo visual, si alguien habla, audio, música, ritmo de cortes y elementos visuales) y escribe un guion de 30 a 60 segundos para un gimnasio en Bogotá que sigue la estructura y el formato del original; si el gimnasio no puede grabarlo igual (por ejemplo una animación 3D), el guion propone la versión posible más cercana y explica qué cambia y por qué. Todo se guarda en Supabase sin duplicados, con un historial de corridas, un dashboard en Streamlit, una corrida programada cada 6 horas en GitHub Actions y 58 tests. Cada paso es una pieza intercambiable, y de las ideas extra solo encendí el juez de guion porque una prueba real mostró que mejora los guiones flojos. Faltó publicar el dashboard (necesita un clic en Streamlit Cloud), sumar TikTok e Instagram, y la cuota gratis de Gemini limita cuántos videos se procesan al día. Con una semana más: agregaría TikTok e Instagram vía Apify; haría que el planificador de queries aprenda de qué búsquedas dan más ganadores; ajustaría los embeddings y el umbral para detectar videos casi iguales entre plataformas; calibraría el juez de guion contra guiones que el equipo de 30X apruebe; añadiría un reporte semanal de tendencias; y pasaría el dashboard a Next.js con inicio de sesión.
