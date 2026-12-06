"""Capturas del dashboard (escritorio 1440 y móvil 390) de cada pestaña, en docs/screenshots/.

Uso:  python -m scripts.screenshots [--port 8765]
Necesita:  pip install playwright   (usa el Chrome ya instalado, no descarga navegadores)
Levanta Streamlit solo durante las capturas y lo cierra al terminar.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
TABS = [("referentes", "Referentes"), ("patrones", "Patrones"), ("corridas", "Corridas"), ("como-funciona", "Cómo funciona")]
VIEWPORTS = {"desktop": (1440, 900), "mobile": (390, 844)}


def wait_health(port: int, secs: int = 90) -> None:
    for _ in range(secs):
        try:
            if urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=2).status == 200:
                return
        except Exception:
            time.sleep(1)
    raise RuntimeError("Streamlit no arrancó")


def fit_height(page, cap: int = 7000) -> None:
    """Streamlit scrollea dentro de un contenedor: alarga la ventana para que quepa todo."""
    h = page.evaluate("() => (document.querySelector('[data-testid=stMain]') || document.body).scrollHeight")
    w = page.viewport_size["width"]
    page.set_viewport_size({"width": w, "height": min(max(int(h) + 40, 600), cap)})
    page.evaluate("() => (document.querySelector('[data-testid=stMain]') || document.documentElement).scrollTo(0, 0)")
    page.wait_for_timeout(600)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright

    srv = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "dashboard.py", "--server.headless", "true",
         "--server.port", str(args.port), "--browser.gatherUsageStats", "false"],
        cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_health(args.port)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            for name, (w, h) in VIEWPORTS.items():
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(f"http://localhost:{args.port}", wait_until="networkidle")
                page.get_by_role("tab", name="Referentes").wait_for(timeout=60000)
                page.wait_for_timeout(2500)
                for slug, label in TABS:
                    page.get_by_role("tab", name=label).click()
                    page.wait_for_timeout(2000)
                    fit_height(page)
                    page.screenshot(path=str(OUT / f"{name}-{slug}.png"))
                    page.set_viewport_size({"width": w, "height": h})
                    if slug == "referentes":
                        page.get_by_text("Ver original y guion").first.click()
                        page.wait_for_timeout(1500)
                        fit_height(page)
                        page.screenshot(path=str(OUT / f"{name}-referentes-detalle.png"))
                        page.set_viewport_size({"width": w, "height": h})
                ctx.close()
            browser.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=15)
        except subprocess.TimeoutExpired:
            srv.kill()
    print("capturas en", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
