"""Ejecuta dashboard.py sin servidor (Streamlit AppTest) contra la DB real.

Uso:  python -m scripts.check_dashboard
"""
from pathlib import Path

from streamlit.testing.v1 import AppTest

DASH = str(Path(__file__).resolve().parent.parent / "dashboard.py")


def main() -> int:
    at = AppTest.from_file(DASH, default_timeout=120).run()
    if at.exception:
        print("EXCEPTION:", at.exception)
        return 1
    print("errores:", [e.value for e in at.error])
    print("pestañas:", [t.label for t in at.tabs])
    print("expanders (referentes mostrados + grupos):", len(at.expander))
    print("botones:", [b.label for b in at.button])
    print("filtros:", [m.label for m in at.multiselect], [s.label for s in at.selectbox])
    # filtro de prueba: buscar un texto que no existe -> estado vacío amable, sin excepción
    at.text_input(key="f_q").set_value("zzz-no-existe").run()
    print("búsqueda sin resultados: excepción =", bool(at.exception))
    return 1 if at.exception else 0


if __name__ == "__main__":
    raise SystemExit(main())
