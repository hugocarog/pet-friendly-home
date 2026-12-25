"""Mide el tamaño de los controles, el desborde horizontal y las fallas de accesibilidad.

Uso: python docs/accesibilidad/medir.py ruta/axe.min.js [carpeta_del_prototipo]

Requiere Google Chrome, el paquete playwright y axe-core. Usa una base de datos temporal.
"""
import logging
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

AXE = Path(sys.argv[1]).read_text(encoding="utf8")
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else str(Path(__file__).resolve().parents[2]))
from app import create_app  # noqa: E402

PANTALLAS = {
    None: ["/", "/cuidadores", "/cuidadores/1", "/ingresar", "/registro", "/ayuda", "/especificaciones", "/diseno",
           "/accesibilidad"],
    "dueña": ["/reservas", "/mascotas", "/contratar/1", "/mascotas/1/editar",
              "/cuidadores?desde=2020-01-01&hasta=2019-01-01"],
    "cuidadora": ["/reservas", "/mi-perfil"],
}
# Controles visibles de menos de 44 px; se exceptúan los enlaces dentro de un párrafo (WCAG 2.5.5)
PEQUENOS = """() => [...document.querySelectorAll(
    'a,button,summary,select,textarea,input:not([type=hidden],[type=radio],[type=checkbox]),label.opcion')]
  .filter(e => e.checkVisibility() && !e.closest('.saltar')
    && !(e.tagName == 'A' && e.closest('p') && e.closest('p').innerText.trim() != e.innerText.trim()))
  .filter(e => { const r = e.getBoundingClientRect(); return r.height < 43.5 || r.width < 43.5; }).length"""
DESBORDE = "() => document.documentElement.scrollWidth > innerWidth"


def fallas(pagina, opciones):
    return pagina.evaluate("o => axe.run(document, o).then(r => r.violations.length)", opciones)


def medir(navegador, url, ancho, vista=None):
    contexto = navegador.new_context(viewport={"width": ancho, "height": 800})
    if vista:
        contexto.add_cookies([{"name": "vista", "value": vista, "url": url}])
    pagina = contexto.new_page()
    total = {"pantallas": 0, "controles menores de 44 px": 0, "pantallas con desborde": 0, "fallas A y AA": 0}
    if vista:
        total["fallas de contraste 7:1"] = 0
    for rol, rutas in PANTALLAS.items():
        if rol:
            pagina.goto(f"{url}/ingresar")
            pagina.click(f"text=Entrar como {rol}")
        for ruta in rutas:
            if pagina.goto(url + ruta).status == 404:  # pantalla que no existía en versiones anteriores
                continue
            pagina.evaluate(AXE)
            total["pantallas"] += 1
            total["controles menores de 44 px"] += pagina.evaluate(PEQUENOS)
            total["pantallas con desborde"] += pagina.evaluate(DESBORDE)
            total["fallas A y AA"] += fallas(
                pagina, {"runOnly": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]})
            if vista:
                total["fallas de contraste 7:1"] += fallas(
                    pagina, {"runOnly": {"type": "rule", "values": ["color-contrast-enhanced"]}})
    contexto.close()
    return total


def main():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as carpeta:
        app = create_app({"DATABASE": str(Path(carpeta) / "medicion.db"), "SECRET_KEY": "solo-medicion"})
        servidor = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.port}"
        try:
            with sync_playwright() as p:
                navegador = p.chromium.launch(channel="chrome")
                print("Teléfono de 375 px, vista normal:", medir(navegador, url, 375))
                if any(str(r) == "/accesibilidad" for r in app.url_map.iter_rules()):
                    print("320 px, vista adaptada al máximo:", medir(navegador, url, 320, "mayor.alto.amplio"))
                navegador.close()
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    main()
