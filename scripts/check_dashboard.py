"""Ejecuta dashboard.py sin servidor (Streamlit AppTest) contra la DB real.

Uso:  python -m scripts.check_dashboard
"""
from streamlit.testing.v1 import AppTest


def main() -> int:
    at = AppTest.from_file("../dashboard.py", default_timeout=120).run()
    if at.exception:
        print("EXCEPTION:", at.exception)
        return 1
    print("errores:", [e.value for e in at.error])
    print("métricas:", [(m.label, m.value) for m in at.metric])
    print("expanders (referentes):", len(at.expander))
    print("botones:", [b.label for b in at.button])
    print("tablas:", len(at.dataframe))
    print("tablas de formato:", len(at.table))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
