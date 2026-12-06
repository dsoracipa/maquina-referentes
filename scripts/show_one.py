"""Muestra un referente guardado (el más reciente o por video_id).

Uso:  python -m scripts.show_one [video_id]
"""
import json
import sys

from app.config import Config
from app.store import PostgresStore


def main() -> int:
    s = PostgresStore(Config.from_env().supabase_db_url)
    with s._conn.cursor() as c:
        if len(sys.argv) > 1:
            c.execute("SELECT url, account, views, likes, title, analysis, script FROM referentes WHERE video_id=%s", (sys.argv[1],))
        else:
            c.execute("SELECT url, account, views, likes, title, analysis, script FROM referentes ORDER BY created_at DESC LIMIT 1")
        r = c.fetchone()
    s.close()
    if not r:
        print("nada")
        return 1
    print(json.dumps({"url": r[0], "account": r[1], "views": r[2], "likes": r[3], "title": r[4],
                      "analysis": r[5], "script": r[6]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
