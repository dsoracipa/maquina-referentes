"""Imprime la tabla `runs` en markdown, con los referentes guardados en cada corrida.

Uso:  python -m scripts.runs_table
"""
from app.config import Config
from app.store import PostgresStore

SQL = """
SELECT r.run_id,
       to_char(r.started_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') AS inicio,
       to_char(r.finished_at AT TIME ZONE 'UTC', 'HH24:MI') AS fin,
       r.candidates, r.passed_viral, r.passed_niche, r.new_saved,
       r.duplicates_skipped, r.errors
FROM runs r ORDER BY r.run_id
"""


def main() -> int:
    s = PostgresStore(Config.from_env().supabase_db_url)
    with s._conn.cursor() as c:
        c.execute(SQL)
        rows = c.fetchall()
    s.close()
    print("| run_id | inicio (UTC) | fin | candidates | passed_viral | passed_niche | new_saved | duplicates_skipped | errors |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
