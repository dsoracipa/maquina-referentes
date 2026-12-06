"""Vacía referentes, runs y app_state (solo para reiniciar la demo).

Uso:  python -m scripts.reset_db --yes
"""
import sys

from app.config import Config
from app.store import PostgresStore


def main() -> int:
    if "--yes" not in sys.argv:
        print("Esto borra TODO. Repite con --yes.")
        return 1
    s = PostgresStore(Config.from_env().supabase_db_url)
    with s._conn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM referentes")
        print("referentes antes:", c.fetchone()[0])
        c.execute("TRUNCATE referentes, runs, app_state RESTART IDENTITY")
    s.close()
    print("listo")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
