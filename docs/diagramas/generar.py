"""Genera los diagramas del informe en SVG. Uso: python docs/diagramas/generar.py"""
from html import escape
from pathlib import Path

AQUI = Path(__file__).parent
COLORES = {"publico": "#ffffff", "dueno": "#d8ecef", "cuidador": "#fff0c4", "fin": "#dff2e6", "corte": "#f9dfda"}


def lienzo(ancho, alto, cuerpo, titulo, arriba=0):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {arriba} {ancho} {alto}" width="{ancho}" height="{alto}" '
            f'font-family="Arial, sans-serif" font-size="16" fill="#14262e"><title>{escape(titulo)}</title>'
            '<defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
            'orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="#0b5563"/></marker></defs>'
            f'<rect y="{arriba}" width="100%" height="100%" fill="#fff"/>{"".join(cuerpo)}</svg>')


def caja(x, y, texto, tipo="publico", w=150, h=54, radio=6):
    lineas = texto.split("|")
    y0 = y + h / 2 - (len(lineas) - 1) * 9 + 5.5
    t = "".join(f'<text x="{x + w / 2}" y="{y0 + i * 18}" text-anchor="middle" font-weight="bold">{escape(l)}</text>'
                for i, l in enumerate(lineas))
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radio}" fill="{COLORES[tipo]}" '
            f'stroke="#0b5563" stroke-width="2"/>{t}')


def flecha(puntos, texto="", tx=0, ty=0, doble=False, ancla="middle"):
    inicio = ' marker-start="url(#p)"' if doble else ""
    t = "".join(f'<text x="{tx}" y="{ty + i * 17}" text-anchor="{ancla}" font-size="14" fill="#33474f">{escape(l)}</text>'
                for i, l in enumerate(texto.split("|"))) if texto else ""
    return (f'<polyline points="{" ".join(f"{a},{b}" for a, b in puntos)}" fill="none" stroke="#0b5563" '
            f'stroke-width="2" marker-end="url(#p)"{inicio}/>{t}')


def mapa():
    c = [
        caja(20, 40, "Inicio"), caja(230, 40, "Buscar|cuidadores"), caja(440, 40, "Perfil del|cuidador"),
        caja(650, 40, "Ingresar o|crear cuenta"),
        flecha([(170, 67), (230, 67)]), flecha([(380, 67), (440, 67)], doble=True),
        flecha([(590, 67), (650, 67)]),
        caja(440, 190, "Contratar", "dueno"), caja(230, 190, "Confirmar|solicitud", "dueno"),
        caja(20, 190, "Mis reservas", "dueno"), caja(20, 320, "Evaluar|cuidador", "dueno"),
        caja(440, 320, "Mis mascotas", "dueno"),
        flecha([(515, 94), (515, 190)], "con sesión|iniciada", 505, 138, ancla="end"),
        flecha([(690, 94), (690, 205), (590, 205)], "dueño", 680, 160, ancla="end"),
        flecha([(440, 207), (380, 207)]), flecha([(380, 230), (440, 230)]),
        flecha([(230, 217), (170, 217)]), flecha([(95, 244), (95, 320)], "servicio|finalizado", 105, 278, ancla="start"),
        flecha([(500, 244), (500, 320)], "sin mascota|registrada", 490, 285, doble=True, ancla="end"),
        flecha([(710, 94), (710, 300), (560, 300), (560, 320)], "dueño|nuevo", 700, 262, ancla="end"),
        '<text x="410" y="260" text-anchor="middle" font-size="14" fill="#33474f">corregir</text>',
        caja(650, 320, "Solicitudes|recibidas", "cuidador"), caja(650, 440, "Mi perfil", "cuidador"),
        flecha([(750, 94), (750, 320)], "cuidador", 760, 210, ancla="start"),
        flecha([(725, 374), (725, 440)], doble=True),
    ]
    for x, tipo, t in ((20, "publico", "Todos los usuarios"), (220, "dueno", "Dueño"), (330, "cuidador", "Cuidador")):
        c.append(f'<rect x="{x}" y="462" width="18" height="18" fill="{COLORES[tipo]}" stroke="#0b5563"/>'
                 f'<text x="{x + 26}" y="476" font-size="14">{t}</text>')
    return lienzo(850, 510, c, "Mapa de diálogo de Pet Friendly Home")


def estados():
    c = [
        '<circle cx="35" cy="147" r="11" fill="#0b5563"/>',
        caja(140, 120, "Pendiente", "dueno", w=140, radio=27), caja(400, 120, "Aceptada", "dueno", w=140, radio=27),
        caja(690, 120, "Finalizada", "fin", w=140, radio=27),
        caja(140, 260, "Rechazada", "corte", w=140, radio=27), caja(400, 260, "Cancelada", "corte", w=140, radio=27),
        flecha([(46, 147), (140, 147)], "dueño envía|solicitud", 92, 115),
        flecha([(280, 147), (400, 147)], "cuidador acepta|hasta el inicio", 340, 115),
        flecha([(540, 147), (690, 147)], "cuidador finaliza|desde el término", 615, 115),
        flecha([(210, 174), (210, 260)], "cuidador|rechaza", 200, 212, ancla="end"),
        flecha([(265, 171), (412, 263)], "dueño|cancela", 318, 238),
        flecha([(470, 174), (470, 260)], "dueño cancela|antes del inicio", 480, 212, ancla="start"),
        '<text x="760" y="200" text-anchor="middle" font-size="14" fill="#33474f">El dueño puede evaluar;'
        '<tspan x="760" dy="17">el estado no cambia.</tspan></text>',
    ]
    return lienzo(850, 240, c, "Diagrama de transición de estados de una reserva", arriba=88)


if __name__ == "__main__":
    (AQUI / "mapa-dialogo.svg").write_text(mapa(), encoding="utf-8")
    (AQUI / "estados-reserva.svg").write_text(estados(), encoding="utf-8")
