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


def recorrer_mejoras(navegador):
    """Capturas de inclusión y ergonomía, en tamaño de teléfono y de computador."""
    contexto = navegador.new_context(viewport={"width": 375, "height": 900}, device_scale_factor=2)
    tel = contexto.new_page()

    def captura(nombre, pagina=tel, desde="main", hasta=None):
        """Guarda la página a todo lo ancho, desde un elemento y hasta otro, con un margen."""
        arriba = pagina.locator(desde).first.bounding_box()["y"]
        fin = pagina.locator(hasta or "main").last.bounding_box()
        alto = fin["y"] + fin["height"] - arriba
        pagina.screenshot(path=str(AQUI / f"{nombre}.png"), full_page=True,
                          clip={"x": 0, "y": arriba, "width": pagina.viewport_size["width"], "height": alto})

    tel.goto(f"{URL}/cuidadores/3")
    captura("13-vista-normal")
    tel.click("text=Accesibilidad")
    captura("14-accesibilidad")
    for valor in ("mayor", "alto", "amplio"):
        tel.check(f"input[value={valor}]")
    tel.click("text=Guardar preferencias")
    tel.reload()
    captura("15-vista-adaptada")
    contexto.clear_cookies()

    tel.goto(f"{URL}/ingresar")
    tel.click("text=Entrar como dueña")
    tel.goto(f"{URL}/mascotas")
    tel.click("text=Retirar a Luna")
    captura("18-mascotas")
    tel.click("text=Editar a Luna")
    captura("19-editar-mascota")
    tel.goto(f"{URL}/reservas?ver=cerradas")
    captura("20-reservas-cerradas")
    tel.click("text=Contratar de nuevo")
    captura("21-contratar-de-nuevo")
    contexto.close()

    pc = navegador.new_context(viewport={"width": 820, "height": 640}, device_scale_factor=2).new_page()
    pc.goto(f"{URL}/cuidadores")
    pc.select_option("#apoyo", "senas")
    pc.click("main button.boton")
    captura("16-apoyos", pc)
    pc.goto(f"{URL}/ingresar")
    pc.click("text=Entrar como dueña")
    pc.set_viewport_size({"width": 640, "height": 640})
    pc.goto(f"{URL}/contratar/1")
    pc.click("text=Revisar solicitud")
    captura("17-resumen-errores", pc)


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
                recorrer_mejoras(navegador)
                navegador.close()
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    main()
