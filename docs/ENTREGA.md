# Entrega — Máquina de referentes virales (30X)

**Nicho:** Gimnasios · **Plataforma:** YouTube Shorts · **Costo:** $0 (capas gratis)

## Links

- **Código (GitHub):** https://github.com/dsoracipa/maquina-referentes-30x
- **Dashboard (Streamlit Cloud):** https://maquina-referentes-30x-kfmrhytdappmzzagvt8zffz.streamlit.app/ (el rediseño llega cuando `main` se suba a GitHub, ver `docs/PENDIENTE_PUSH.md`). Antes: pendiente del clic del dueño en share.streamlit.io (pasos abajo). El dashboard ya se probó sin servidor contra la base real (`python -m scripts.check_dashboard`): 36 referentes, 3 corridas, botón «Correr ahora», sin errores.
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

- **Análisis:** Gemini mira y escucha el video. Cada beat separa `lo_que_se_ve` de `lo_que_se_oye`, con `texto_en_pantalla` y `duracion_seg`.
- **Vocabulario fijo** (`app/vocab.py`): los rasgos no son texto libre. El código valida cada valor; uno que no está en la lista se guarda como `otro` y el texto original va en `<campo>_detalle`.

| Objeto JSONB | Campo | Valores |
|---|---|---|
| `analysis->'formato'` | `tipo_visual` | animacion_3d, animacion_2d, persona_a_camara, demostracion, b_roll, grabacion_de_pantalla, mixto, otro |
| | `audio` | voz_en_off, voz_a_camara, dialogo, solo_musica, sin_voz, asmr, otro |
| | `hay_persona_hablando` | true, false |
| | `ritmo_cortes` | lento, medio, rapido, otro (y el número `cortes_por_10s`) |
| | `musica_ritmo` | ninguna, lento, medio, rapido, otro (y `musica_tipo` libre) |
| | `estilo_texto_pantalla` | ninguno, subtitulos, titulos_grandes, subtitulos_y_titulos, otro |
| | `elementos_visuales_clave` (lista) | flechas, camara_lenta, pantalla_dividida, contador, x_y_check, zoom, graficos_anatomicos, antes_despues, emojis_stickers, efectos_de_sonido, otro |
| `analysis->'rasgos'` | `tipo_gancho` | pregunta, error_comun, lista_numerada, antes_despues, pov, mito_vs_realidad, reto, tutorial, humor, otro |
| | `estructura` | lista, historia, demostracion, comparacion, otro |
| | `tipo_cta` | seguir, comentar, guardar, compartir, visitar, ninguno, otro |
| | `tono` | educativo, motivacional, humor, polemico, inspiracional, otro |
| | `tema` | tecnica_ejercicio, rutina, errores, nutricion, suplementos, motivacion, transformacion, humor_gym, estilo_de_vida, otro |
| | `zona_corporal` | pierna, gluteo, espalda, pecho, brazo, hombro, abdomen, cuerpo_completo, ninguna, otro |

Se agrupan directo en SQL:

```sql
SELECT analysis->'rasgos'->>'tipo_gancho' AS gancho, count(*), avg(views)::bigint AS vistas_prom
FROM referentes GROUP BY 1 ORDER BY 2 DESC;
```

- **Guion:** el guionista recibe el análisis completo y también mira el video. Mantiene formato y audio. Si un gimnasio en Bogotá no puede hacerlo tal cual (animación 3D), propone lo posible más cercano y lo dice en `adaptacion_formato` (`se_mantiene`, `cambia`, `por_que`). Si en el original nadie habla en pantalla y el guion inventa a alguien hablando a cámara, se reintenta una vez; si insiste, el guion se rechaza. `notas` salen del formato original. El `formato` del guion usa el mismo vocabulario.
- **Dashboard:** junto al guion, una tabla «Formato: original → guion», los rasgos y la adaptación.
- **Regeneración:** `python -m scripts.regen_scripts` rehízo análisis y guion de los referentes guardados, en serie, sin buscar videos nuevos y sin borrar filas. 34 de 36 quedaron con formato y rasgos. 2 (`FZfqEj-laVA`, `G6LLXIDi9Og`) recibieron una respuesta vacía de Gemini en 4 intentos y conservan su análisis y guion viejos; correr el script otra vez los reintenta.

Resultado de `python -m scripts.formato_proof` (recortado):

```json
{
  "total": 36,
  "con_formato": 34,
  "guiones que adaptan el formato (y lo explican)": 15,
  "inventan persona hablando (deben ser 0)": [],
  "cambian formato sin explicar (deben ser 0)": [],
  "piden animación 3D que el gym no puede grabar (deben ser 0)": [],
  "valores fuera del vocabulario (deben ser 0)": [],
  "GROUP BY por rasgo (SQL)": {
    "tipo_visual": {"mixto": 11, "persona_a_camara": 11, "demostracion": 7, "animacion_3d": 3, "b_roll": 2, "None": 2},
    "hay_persona_hablando": {"false": 18, "true": 16, "None": 2},
    "tipo_gancho": {"error_comun": 9, "pov": 5, "antes_despues": 4, "humor": 4, "reto": 4, "otro": 3, "pregunta": 2, "None": 2, "lista_numerada": 1, "mito_vs_realidad": 1, "tutorial": 1},
    "tono": {"humor": 14, "educativo": 13, "inspiracional": 3, "motivacional": 2, "None": 2, "otro": 1, "polemico": 1}
  }
}
```

`None` son las 2 filas viejas.

Tres ejemplos de la base:

| Video | Formato y rasgos del original | Guion ahora |
|---|---|---|
| «5 errores comunes del CURL de BÍCEPS» (@BlueGym Animation, 1.384.125 vistas) | animacion_3d, nadie habla, voz_en_off, cortes rápidos, flechas, x_y_check · gancho error_comun, estructura lista, tono educativo, tema errores, zona brazo | Antes: «Plano medio en la zona de rack, entrenador hablando a cámara», 3 errores de pierna. Ahora: animacion_2d con voz_en_off, nadie habla, los 5 errores del curl con flechas. `cambia`: «de animación 3D compleja a animación 2D esquemática… con apps gratuitas»; `por_que`: «el gimnasio no cuenta con recursos de animación 3D avanzada». CTA a la sede en Bogotá. |
| «Which Workout Split Is Actually Best?» (Jeff Nippard, 20,6 M) | persona_a_camara, habla a cámara, voz_a_camara, gráficos y tier list · gancho lista_numerada, tono educativo, tema rutina | Un entrenador de la sede habla a cámara y arma la tier list de rutinas. `tipo_visual` mixto: los gráficos pasan a plantillas 2D de CapCut, y `adaptacion_formato` lo explica. |
| «Si no lo haces así lo estás haciendo mal» (Jynfits, 13,6 M) | demostracion, nadie habla, solo_musica, títulos grandes · estructura comparacion, tono humor, tema humor_gym | Dos tomas de una socia (mal / bien) levantando una garrafa, solo música, corte en el beat. `cambia`: nada. |

## Métricas extra y página de patrones

- **Métricas por referente** (código, sin IA; migración idempotente ya aplicada en Supabase; las 36 filas tienen todas): `comment_count`, `like_rate`, `comment_rate`, `views_per_day`, `channel_subs`, `x_canal`. Cada corrida las refresca para todo lo guardado. `x_canal` va de 0,13× a 118,6×: **27 de 34** videos tienen más vistas que suscriptores el canal (mediana 3,7×).
- **Búsqueda Latam:** pasada extra con `regionCode` (CO, MX, AR, CL, PE, rotando) y `relevanceLanguage=es`. Comprobada contra la API real (25 resultados para CO); el filtro viral y el dedup siguen igual.
- **Pestaña «Patrones»** (`app/patterns.py`, números por código; muestra: **34 videos analizados de 36**). Hallazgos actuales, cada uno con su cifra:
  1. 29 de 34 (85 %) usan zoom, 26 de 34 (76 %) cortes rápidos y 24 de 34 (71 %) no tienen CTA.
  2. «Cortes rápidos + sin CTA» aparecen juntos en 17 de 34.
  3. Los 4 videos con gancho de humor promedian 4,5× las vistas de los otros 30 (pero su like_rate es 0,93×: más alcance, no más likes por vista).
  4. En 27 de 34 las vistas superan a los suscriptores del canal (mediana 3,7×).
  5. Duración mediana 32 s; mediana de 5,0 cortes por cada 10 s.
- **Grupos por embeddings** (k = 3 por silhouette, 0,09: separación débil, la página lo dice): «Humor de gimnasio + zoom rápido + tono humorístico» (17), «Tono educativo + gráficos anatómicos + errores» (13), «Antes y después con voz en off» (6). Volver a correr `python -m scripts.patterns --cluster` hizo 0 llamados a Gemini (embeddings y nombres reutilizados).
- La página muestra N y que la correlación no es causa. Decidir qué usar, evitar o probar es del dueño.

## Dashboard rediseñado

Pestañas Referentes | Patrones | Corridas | Cómo funciona; KPIs (referentes, corridas, última corrida, duplicados en la base = 0, mínimos de vistas y likes como prueba del filtro); filtros laterales; tarjetas con miniatura, vistas, likes, like rate, x canal; detalle «Original | Tu guion» con línea de tiempo, adaptación de formato resaltada y descarga/copia del guion. Capturas en `docs/screenshots/` (desktop 1440 y mobile 390 de cada pestaña, más el detalle abierto) y explicación en `docs/DISENO.md`.

## Casos borde probados (133 tests, `pytest -q`)

- Métricas y dashboard (nuevos): vistas/likes/comentarios/suscriptores `None` o 0 dan `None`, nunca 0 inventado; video de hoy no divide por cero días; suscriptores ocultos; refresco que falla no tumba la corrida; la pasada Latam no duplica ids, no deja pasar no-Shorts ni no-virales y puede apagarse; números 999.960 → «1M»; búsqueda sin acentos; HTML de títulos escapado; estado vacío y sin resultados.

- Filtro viral: exactamente 500.000 / 30.000 pasa; 499.999 vistas o 29.999 likes rechaza; vistas `None`, likes `None`, ambos `None` y 0 rechazan; umbral configurable.
- Dedup: exacto por `(platform, video_id)`; upsert inserta una vez y luego actualiza; casi-duplicado por embeddings; texto distinto no es duplicado.
- YouTube: rotación de queries entre corridas; paginación guardada en DB; un video de 5 min 1 s no es Short; re-escaneo de canales ganadores.
- Pipeline con mocks: solo guarda virales; no duplica entre corridas; rechaza fuera de nicho; todo guardado tiene guion; respeta el tope; un video que falla no mata la corrida; registra la corrida.
- Gemini: modelo caído (404) no guarda nada; guion incompleto o análisis vacío se rechazan; cuota diaria agotada corta la corrida limpia; el detector de rate limit no confunde la URL `generativelanguage` con «rate».
- Formato: el análisis guarda `formato` y beats ve/oye; un `formato` que no es objeto queda vacío; el guionista recibe formato, why_it_worked, transcripción, beats y la URL del video; original sin nadie hablando + guion con «entrenador hablando a cámara» se reintenta y se corrige, y si insiste se rechaza; original con persona hablando sí permite hablar a cámara; «Nadie habla a cámara» no cuenta como violación; análisis viejos sin formato no disparan la regla; guion en 3D se reintenta y el juez lo baja; el juez baja un cambio de formato sin explicar, acepta uno explicado y aplica la regla aunque el modelo del juez falle; la regeneración salta los ya hechos, conserva la fila si el guion falla y para con la cuota agotada.
- Vocabulario fijo: acentos y espacios se normalizan («Animación 3D» → animacion_3d); un valor desconocido queda `otro` con su texto en `_detalle`; un campo que falta queda `otro`; ningún valor guardado sale de su lista; los elementos visuales se mapean por alias («X roja / check verde» → x_y_check); el formato del guion solo guarda los campos que se comparan.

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

Construí una máquina en Python que corre sola: busca Shorts de gimnasio en YouTube con queries rotatorias y re-escaneando los canales que ya dieron un referente, aplica el filtro viral en código (500 mil vistas y 30 mil likes, sin IA), descarta lo fuera de nicho con Gemini, analiza cada video pasándole la URL a Gemini (resumen, transcripción, gancho, beats con lo que se ve y lo que se oye, texto en pantalla, CTA, por qué funcionó y el formato y los rasgos con vocabulario fijo para poder compararlos en SQL: tipo visual, si alguien habla, audio, ritmo de cortes, elementos visuales, tipo de gancho, estructura, CTA, tono y tema) y escribe un guion de 30 a 60 segundos para un gimnasio en Bogotá que sigue la estructura y el formato del original; si el gimnasio no puede grabarlo igual (por ejemplo una animación 3D), el guion propone la versión posible más cercana y explica qué cambia y por qué. Todo se guarda en Supabase sin duplicados, con un historial de corridas, un dashboard en Streamlit, una corrida programada cada 6 horas en GitHub Actions y 133 tests. Cada paso es una pieza intercambiable, y de las ideas extra solo encendí el juez de guion porque una prueba real mostró que mejora los guiones flojos. Faltó publicar el dashboard (necesita un clic en Streamlit Cloud), sumar TikTok e Instagram, y la cuota gratis de Gemini limita cuántos videos se procesan al día. Con una semana más: agregaría TikTok e Instagram vía Apify; haría que el planificador de queries aprenda de qué búsquedas dan más ganadores; ajustaría los embeddings y el umbral para detectar videos casi iguales entre plataformas; calibraría el juez de guion contra guiones que el equipo de 30X apruebe; añadiría un reporte semanal de tendencias; y pasaría el dashboard a Next.js con inicio de sesión.
