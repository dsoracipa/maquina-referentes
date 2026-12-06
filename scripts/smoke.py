"""Chequeo rápido de conexiones: aplica el esquema y lista modelos Gemini.

Uso:  python -m scripts.smoke   (no imprime secretos)
"""
from app.config import Config
from app.store import PostgresStore


def main() -> int:
    cfg = Config.from_env()
    s = PostgresStore(cfg.supabase_db_url)
    s.ensure_schema()
    with s._conn.cursor() as c:
        c.execute("select table_name from information_schema.tables where table_schema='public' order by 1")
        print("tables", [r[0] for r in c.fetchall()])
    s.close()

    from google import genai
    cl = genai.Client(api_key=cfg.gemini_api_key)
    names = [m.name for m in cl.models.list()]
    print("models", [n for n in names if "flash" in n or "embed" in n])

    from app.factory import build_youtube_api
    yt = build_youtube_api(cfg)
    r = yt.search().list(q="gym", part="id", type="video", videoDuration="short", maxResults=1).execute()
    print("youtube ok, items:", len(r.get("items", [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
