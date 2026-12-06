# Diseño: métricas, patrones y rediseño del dashboard

## Qué cambió visualmente y por qué

El documento de la prueba pide, por video: link, plataforma, cuenta, fecha, vistas, likes, de qué trata (resumen y transcripción), el guion y el historial de corridas con nuevos vs duplicados. Antes todo eso estaba en una lista de expanders con JSON crudo. Ahora:

| Antes | Ahora | Por qué |
|---|---|---|
| Una sola página, 3 métricas | 4 pestañas: **Referentes · Patrones · Corridas · Cómo funciona** | Cada cosa tiene su lugar y se encuentra sin bajar |
| Sin prueba visible del filtro | 6 KPIs: referentes, corridas, última corrida, duplicados en la base (0), **mín. vistas 805,4K (filtro ≥ 500K)**, **mín. likes 32K (filtro ≥ 30K)** | El filtro viral y el dedup se comprueban de un vistazo |
| Expander con texto | Tarjeta con miniatura (`i.ytimg.com`), título, @cuenta, fecha, insignia de plataforma, vistas, likes, like rate, x canal y vistas/día en cifras cortas (1,4M / 50,8K) | Se distingue un video de otro sin abrirlo |
| `st.json` | Detalle en dos columnas: **Original** (resumen, transcripción, gancho, beats con tiempo, por qué funcionó, chips de colores de formato y rasgos) y **Tu guion** (gancho, línea de tiempo con se ve / se oye / en pantalla / segundos, CTA, adaptación de formato en caja amarilla, notas) | Se compara original contra guion lado a lado |
| Sin forma de reutilizar el guion | «Descargar guion (.md)» y «Copiar guion» | El guion sale listo para usar |
| Sin filtros | Barra lateral: buscar (sin acentos), gancho, formato visual, audio, tono, tema, rango de vistas, corrida, orden (vistas, likes, x canal, vistas/día, fechas) y «Limpiar filtros» | 36 referentes hoy, cientos después |
| Tabla de corridas | Gráfico de barras nuevos vs duplicados por corrida + tabla limpia + botón «Correr ahora» | Es el dato que pide la prueba |

Colores: rojo para lo original y acento, azul para el guion, verde para lo que cumple el filtro, amarillo para avisos y para la adaptación de formato. Tema claro fijado en `.streamlit/config.toml`, texto oscuro sobre fondo claro (contraste > 7:1 en chips y > 4,5:1 en texto secundario). Todo el estilo es CSS dentro de `st.html`; no se agregó ninguna librería de interfaz (solo `numpy` y `pandas`, que Streamlit ya trae). Los textos que vienen de la base pasan por `html.escape`. Interfaz en español; estados vacíos y de error con mensaje claro («Ningún referente coincide…», «No pude leer la base de datos», botón «Reintentar»).

Se corrigió lo que se vio en las capturas: tarjeta de KPI huérfana en una segunda fila, tablas recortadas a la derecha, filas de tabla ocultas por la altura, título tapado por la barra superior en móvil, chip sin borde que se perdía en el fondo, eje del gráfico de ganchos en números largos (ahora millones).

## Capturas (`docs/screenshots/`)

Generadas con `python -m scripts.screenshots` (Chrome sin cabeza, Streamlit local que se apaga al terminar).

| Pestaña | Escritorio 1440 | Móvil 390 |
|---|---|---|
| Referentes | `desktop-referentes.png` | `mobile-referentes.png` |
| Referentes, detalle abierto | `desktop-referentes-detalle.png` | `mobile-referentes-detalle.png` |
| Patrones | `desktop-patrones.png` | `mobile-patrones.png` |
| Corridas | `desktop-corridas.png` | `mobile-corridas.png` |
| Cómo funciona | `desktop-como-funciona.png` | `mobile-como-funciona.png` |

Lo que se corrigió después de leerlas está arriba. Pendiente menor: en móvil la tabla «Rasgos más comunes» corta la barra de porcentaje y se desliza hacia un lado.

## Métricas nuevas (código, sin IA)

`comment_count`, `like_rate`, `comment_rate`, `views_per_day`, `channel_subs`, `x_canal`. Migración idempotente aplicada a Supabase; las 36 filas las tienen. `x_canal` va de 0,13× a 118,6×. Cada corrida refresca lo guardado. La búsqueda tiene una pasada extra Latam (`regionCode` + `relevanceLanguage=es`) que solo agrega candidatos; el filtro viral y el dedup no cambian.

## Patrones: hallazgos principales (muestra: 34 videos analizados de 36)

Todos salen de código sobre el vocabulario fijo. Correlación no es causa; son pocos videos y todos ya son virales.

1. 29 de 34 (85 %) usan zoom, 26 de 34 (76 %) cortes rápidos, 24 de 34 (71 %) no tienen CTA.
2. Cortes rápidos + sin CTA juntos: 17 de 34.
3. Gancho de humor: 4 videos promedian 4,5× las vistas de los otros 30; su like_rate es 0,93× (más alcance, no más likes por vista).
4. En 27 de 34 las vistas superan a los suscriptores del canal (mediana 3,7×).
5. Duración mediana 32 s; mediana de 5,0 cortes por cada 10 s.

Otros lifts confiables (≥ 3 videos con y sin el rasgo): tema humor_gym 3,8× (9 vs 25), tono humor 2,3× (14 vs 20), persona a cámara 2,2× con like_rate 0,68× (11 vs 23). Grupos por embeddings (k = 3, silhouette 0,09, separación débil): «Humor de gimnasio + zoom rápido + tono humorístico» (17), «Tono educativo + gráficos anatómicos + errores» (13), «Antes y después con voz en off» (6). Qué usar, evitar o probar lo decide el dueño: la página solo muestra los datos.

## Casos borde probados

- Números: `None`, 0, NaN, texto y booleano no rompen el formato; 999.960 sale «1M», no «1000K».
- Métricas: vistas 0 o `None`, suscriptores ocultos o 0, comentarios `None`, fecha inválida o sin zona, video publicado hoy.
- Refresco: video borrado en YouTube se omite sin tocar la fila; falla de la API de suscriptores o del refresco no tumba la corrida.
- Latam: no duplica ids que ya salieron, no deja pasar videos largos ni no virales, falla de la pasada cuenta como error sin parar, 0 páginas la apaga, rota la región entre corridas.
- Patrones: sin filas, sin análisis, rasgos «otro» o vacíos, un rasgo que tienen todos (no hay «sin»), muestra chica (no «confiable» y no se vuelve hallazgo), combinaciones repetidas del mismo grupo de videos, duración y cortes con datos faltantes.
- Grupos: menos de 4 videos, k limitado a n−1 y a 6, k-means determinista, Gemini caído o con respuesta vacía o larga (nombre por código), cuota diaria agotada se propaga, embedding que falla deja fuera solo a ese video, nombres reutilizados sin llamar a Gemini.
- Dashboard: sin referentes, filtros sin resultados, búsqueda sin acentos y con varias palabras, referente sin análisis o sin guion, rango de vistas con vistas `None`, HTML en títulos. Manejados en el código pero sin prueba automática: tabla de grupos ausente y base caída (mensaje «Reintentar»).
- Corridas reales: segunda ejecución de `scripts.patterns --cluster` = 0 llamados a Gemini.

## Pruebas ejecutadas

`pytest -q`: **133 pasan** (66 anteriores + `test_metrics`, `test_patterns`, `test_clusters`, `test_ui`). `python -m scripts.check_dashboard` (Streamlit AppTest contra la base real): 4 pestañas, sin excepciones, también con una búsqueda sin resultados. Capturas reales con Chrome. No se corrió el pipeline completo contra Gemini (no hacía falta gastar cuota): la búsqueda Latam y los suscriptores se comprobaron contra la API real de YouTube, y los embeddings y nombres de grupo contra Gemini.

## Qué está subido y qué falta

**Nada está subido a GitHub.** `git push origin main` falla sin credenciales en este equipo (`could not read Username for 'https://github.com'`, sin prompts y sin `gh`). Los commits están en `main` local y en `docs/PENDIENTE_PUSH.md` quedan sus sha y el comando. Mientras no se suban, la app de Streamlit Cloud sigue con el diseño anterior. Lo que ya está aplicado en Supabase (la migración, las métricas, los embeddings y los grupos) lo lee también el diseño viejo sin romperse, porque solo se agregaron columnas y una tabla.

Para subirlo: `git push origin main`. Streamlit Cloud se actualiza solo y GitHub Actions corre los 133 tests (no se esperó el resultado de CI).
