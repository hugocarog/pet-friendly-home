"""Recorre el prototipo en Chrome con Playwright y guarda las capturas del informe.

Uso: python docs/capturas/generar.py (requiere Google Chrome y el paquete playwright)
"""
import logging
import sys
import tempfile
import threading
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))
from app import create_app  # noqa: E402

URL = "http://127.0.0.1:5077"


def dia(n):
    return (date.today() + timedelta(n)).isoformat()


def recorrer(pagina):
    def captura(nombre, zona="main"):
        pagina.locator(zona).first.screenshot(path=str(AQUI / f"{nombre}.png"))

    pagina.goto(f"{URL}/especificaciones")
    pagina.click("text=Activar modo")
    captura("12-especificaciones")

    pagina.goto(f"{URL}/cuidadores")
    pagina.select_option("#especie", "perro")
    pagina.select_option("#servicio", "paseo")
    pagina.select_option("#orden", "precio")
    pagina.click("main button.boton")
    captura("02-buscar")
    pagina.click("text=Camila Rojas")
    captura("03-perfil")

    pagina.click('a:text-is("Contratar")')
    pagina.click("text=Entrar como dueña")
    pagina.fill("#desde", dia(20))
    pagina.fill("#hasta", dia(19))
    pagina.click("text=Revisar solicitud")
    captura("05-errores", ".angosto")

    pagina.select_option("#mascota", label="Luna (perro)")
    pagina.check("input[value=alojamiento]")
    pagina.fill("#hasta", dia(23))
    pagina.fill("#mensaje", "Luna duerme en su propia cama, la llevaré conmigo.")
    pagina.click("text=Revisar solicitud")
    captura("07-confirmar", ".angosto")
    pagina.click("text=Enviar solicitud")
    captura("08-reservas")
    pagina.click('a:text-is("Evaluar")')
    captura("10-evaluar", ".angosto")

    pagina.click("text=Salir")
    pagina.goto(f"{URL}/ingresar")
    pagina.click("text=Entrar como cuidadora")
    captura("09-solicitudes")


def main():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with tempfile.TemporaryDirectory() as carpeta:
        app = create_app({"DATABASE": str(Path(carpeta) / "capturas.db"), "SECRET_KEY": "solo-capturas"})
        servidor = make_server("127.0.0.1", 5077, app, threaded=True)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                navegador = p.chromium.launch(channel="chrome")
                recorrer(navegador.new_page(viewport={"width": 900, "height": 760}, device_scale_factor=2))
                navegador.close()
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    main()
