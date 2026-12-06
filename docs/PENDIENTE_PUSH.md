# Pendiente de subir a GitHub

El `git push` falló sin credenciales (`could not read Username for 'https://github.com'`, sin prompts y sin `gh`).
Los commits están en `main` local. Para subirlos todos, desde la carpeta del repo:

```
git push origin main
```

La app de Streamlit Cloud se actualiza sola cuando `main` llega a GitHub.

| sha | qué trae |
|---|---|
| 068b476 | Métricas extra, run_id por referente, refresco por corrida, pasada Latam, migración, `scripts/refresh_metrics` |
| 2921167 | Patrones (app/patterns.py), grupos por embeddings (app/clusters.py), scripts/patterns |
| 8fe01be | Dashboard redise�ado, app/ui.py, tests, scripts/screenshots, config de tema |
| 1489403 | Capturas y ajustes finales del dashboard |
| (ultimo) | README, ENTREGA y DISENO.md |
| c2dc6f3 | Fix pestana Corridas: finished_at vacio (NaT) ya no rompe el dashboard (ver docs/FIX_CORRIDAS_NAT.md) |

Comando pendiente (el push no interactivo fallo: "could not read Username"): `git push origin main`
