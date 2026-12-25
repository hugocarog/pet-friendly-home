"""Genera los diagramas de la página «Diseño del sistema». Uso: python docs/diagramas/tecnicos.py"""
from html import escape
from pathlib import Path

DESTINO = Path(__file__).resolve().parents[2] / "static" / "diagramas"
LINEA = "#0b5563"
FONDO = {"externo": "#ffffff", "proceso": "#d8ecef", "manual": "#fff0c4", "almacen": "#eef1f3"}


def texto(x, y, contenido, ancla="middle", negrita=False, tam=16, color="#14262e"):
    lineas = contenido.split("|")
    y0 = y - (len(lineas) - 1) * tam * .58 + tam * .35
    peso = ' font-weight="bold"' if negrita else ""
    return "".join(f'<text x="{x}" y="{y0 + i * tam * 1.16:.1f}" text-anchor="{ancla}" font-size="{tam}" '
                   f'fill="{color}"{peso}>{escape(l)}</text>' for i, l in enumerate(lineas))


def nota(x, y, contenido, ancla="middle", tam=14):
    return texto(x, y, contenido, ancla, tam=tam, color="#33474f")


def caja(x, y, w, h, contenido, tipo="externo", radio=0, negrita=True):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radio}" fill="{FONDO[tipo]}" stroke="{LINEA}" '
            f'stroke-width="2"/>' + texto(x + w / 2, y + h / 2, contenido, negrita=negrita))


def almacen(x, y, w, h, contenido, tam=15):
    """Rectángulo cerrado con doble línea a la izquierda, para distinguirlo de una entidad."""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{FONDO["almacen"]}" stroke="{LINEA}" stroke-width="2"/>'
            f'<line x1="{x + 9}" y1="{y}" x2="{x + 9}" y2="{y + h}" stroke="{LINEA}" stroke-width="2"/>'
            + texto(x + 4 + w / 2, y + h / 2, contenido, negrita=True, tam=tam))


def linea(*puntos, flecha=True, doble=False):
    fin = ' marker-end="url(#p)"' if flecha else ""
    inicio = ' marker-start="url(#p)"' if doble else ""
    return (f'<polyline points="{" ".join(f"{a},{b}" for a, b in puntos)}" fill="none" stroke="{LINEA}" '
            f'stroke-width="2"{fin}{inicio}/>')


def lienzo(ancho, alto, cuerpo):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}" '
            'font-family="Arial, sans-serif"><defs><marker id="p" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M0 0 10 5 0 10z" fill="{LINEA}"/></marker></defs>'
            f'<rect width="100%" height="100%" fill="#fff"/>{"".join(cuerpo)}</svg>')


def arquitectura():
    c = []
    for x, w, titulo in ((10, 225, "Cliente"), (345, 265, "Servidor de aplicación"), (710, 180, "Datos")):
        c += [f'<rect x="{x}" y="10" width="{w}" height="300" fill="none" stroke="{LINEA}" stroke-dasharray="6 5"/>',
              texto(x + w / 2, 32, titulo, negrita=True)]
    c += [caja(30, 60, 185, 95, "Navegador web|en el mismo|computador"),
          caja(30, 195, 185, 90, "Presentación|HTML y CSS", negrita=False),
          caja(365, 55, 225, 65, "Rutas y sesión|Flask", "proceso"),
          caja(365, 140, 225, 65, "Reglas del negocio|Python", "proceso"),
          caja(365, 225, 225, 65, "Plantillas de pantalla|Jinja", "proceso"),
          caja(725, 60, 150, 95, "SQLite|Un solo archivo", "almacen"),
          caja(725, 195, 150, 90, "Ocho tablas|relacionadas", "almacen", negrita=False),
          linea((215, 87), (365, 87)), nota(290, 74, "petición HTTP"),
          linea((365, 257), (215, 257)), nota(290, 244, "página HTML"),
          linea((590, 172), (690, 172), (690, 107), (725, 107), doble=True), nota(661, 193, "consultas SQL")]
    return lienzo(900, 320, c)


def datos():
    def tabla(x, y, w, nombre, campos):
        alto = 38 + len(campos) * 21
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{alto}" fill="#fff" stroke="{LINEA}" stroke-width="2"/>'
                f'<rect x="{x}" y="{y}" width="{w}" height="30" fill="{LINEA}"/>'
                + texto(x + w / 2, y + 15, nombre, negrita=True, color="#fff")
                + "".join(texto(x + 10, y + 44 + i * 21, campo, "start", tam=15) for i, campo in enumerate(campos)))

    c = [linea(*p, flecha=False) for p in (
        [(220, 85), (340, 85)], [(560, 60), (670, 60)], [(560, 115), (615, 115), (615, 215), (670, 215)],
        [(110, 178), (110, 270)], [(190, 178), (190, 225), (385, 225), (385, 270)], [(450, 136), (450, 270)],
        [(220, 345), (340, 345)], [(560, 440), (670, 440)],
        [(615, 215), (615, 330), (670, 330)])]
    c += [texto(x, y, n, negrita=True, color=LINEA) for x, y, n in (
        (232, 73, "1"), (322, 73, "0..1"), (572, 48, "1"), (655, 48, "N"), (572, 103, "1"), (655, 203, "N"),
        (122, 190, "1"), (124, 258, "N"), (202, 190, "1"), (399, 258, "N"), (462, 148, "1"), (464, 258, "N"),
        (232, 333, "1"), (326, 333, "N"), (572, 428, "1"), (652, 428, "0..1"), (655, 318, "N"))]
    c += [tabla(20, 30, 200, "usuarios", ["id (PK)", "nombre", "correo", "clave (hash)", "rol"]),
          tabla(340, 30, 220, "cuidadores", ["usuario_id (PK, FK)", "comuna", "descripcion"]),
          tabla(670, 20, 210, "cuidador_especies", ["cuidador_id (PK, FK)", "especie (PK)"]),
          tabla(670, 150, 210, "tarifas", ["cuidador_id (PK, FK)", "servicio (PK)", "precio"]),
          tabla(20, 270, 200, "mascotas", ["id (PK)", "dueno_id (FK)", "nombre", "especie", "cuidados", "activa"]),
          tabla(340, 270, 220, "reservas", ["id (PK)", "dueno_id (FK)", "cuidador_id (FK)", "mascota_id (FK)",
                                             "servicio", "desde", "hasta", "mensaje", "total", "estado"]),
          tabla(670, 280, 210, "cuidador_apoyos", ["cuidador_id (PK, FK)", "apoyo (PK)"]),
          tabla(670, 390, 210, "evaluaciones", ["reserva_id (PK, FK)", "nota", "comentario", "fecha"])]
    return lienzo(900, 560, c)


def dfd():
    """DFD físico: procesos, flujos y almacenes indican entre paréntesis su implementación."""
    d1, d2, d3, d4, d5 = "D1 usuarios", "D2 cuidadores*", "D3 mascotas", "D4 reservas", "D5 evaluaciones"
    # proceso, [(entidad, flujo de entrada, flujo de salida)], [(almacén, lee/escribe, flujo)]
    filas = [
        ("1. Crear cuenta|e ingresar", [("Dueño /|Cuidador", "datos de cuenta|(HTTP POST)", "sesión iniciada|(cookie)")],
         [(d1, "le", "cuenta (SELECT, INSERT)"), (d2, "e", "perfil y tarifas (INSERT)")]),
        ("2. Publicar perfil|y tarifas", [("Cuidador", "perfil y tarifas|(HTTP POST)", "perfil guardado|(HTML)")],
         [(d2, "le", "perfil (SELECT, UPDATE)")]),
        ("3. Mantener|mascotas", [("Dueño", "datos de mascota|(HTTP POST)", "lista de mascotas|(HTML)")],
         [(d3, "le", "mascota|(SELECT, INSERT, UPDATE)"), (d4, "l", "reserva vigente (SELECT)")]),
        ("4. Buscar|cuidadores", [("Visitante /|Dueño", "filtros|(HTTP GET)", "cuidadores|disponibles (HTML)")],
         [(d2, "l", "perfil y tarifas (SELECT)"), (d4, "l", "fechas ocupadas (SELECT)"),
          (d5, "l", "promedio (SELECT)")]),
        ("5. Registrar|solicitud", [("Dueño", "mascota, servicio y|fechas (HTTP POST)", "costo total|(HTML)")],
         [(d2, "l", "tarifa (SELECT)"), (d3, "l", "mascota (SELECT)"), (d4, "le", "solicitud (SELECT, INSERT)")]),
        ("6. Actualizar|reserva", [("Cuidador", "decisión|(HTTP POST)", "solicitud y|cuidados (HTML)"),
                                   ("Dueño", "cancelación|(HTTP POST)", "estado de la|reserva (HTML)")],
         [(d1, "l", "contacto (SELECT)"), (d3, "l", "cuidados (SELECT)"), (d4, "le", "estado (SELECT, UPDATE)")]),
        ("7. Publicar|evaluación", [("Dueño", "nota y comentario|(HTTP POST)", "evaluación|publicada (HTML)")],
         [(d4, "l", "servicio (SELECT)"), (d5, "e", "evaluación (INSERT)")]),
    ]
    c, y = [], 6
    for proceso, entidades, almacenes in filas:
        alto = max(112 * len(entidades), 54 * len(almacenes), 112)
        centro, n = y + alto / 2, len(almacenes)
        mitad = 44 if len(entidades) == 1 else 92
        c.append(caja(325, centro - mitad, 175, mitad * 2, proceso + "|(Flask)", "proceso", 14))
        for i, (entidad, entra, sale) in enumerate(entidades):
            e = centro + (i - (len(entidades) - 1) / 2) * 112
            c += [caja(8, e - 32, 122, 64, entidad), linea((130, e - 13), (325, e - 13)), nota(227, e - 34, entra, tam=15),
                  linea((325, e + 13), (130, e + 13)), nota(227, e + 33, sale, tam=15)]
        for i, (nombre, modo, flujo) in enumerate(almacenes):
            s, p = centro + (i - (n - 1) / 2) * 54, centro + (i - (n - 1) / 2) * 24
            puntos = [(500, p), (525, p), (543, s), (762, s)]
            c += [linea(*(puntos[::-1] if modo == "l" else puntos), doble=modo == "le"),
                  nota(647, s - 11 - 9 * flujo.count("|"), flujo, tam=15), almacen(762, s - 22, 170, 44, nombre + "|(SQLite)")]
        y += alto + 10
    return lienzo(950, int(y), c)


def frontera():
    c = ['<rect x="0" y="0" width="395" height="690" fill="#fffaf0"/>',
         texto(200, 24, "PERSONAS (manual)", negrita=True), texto(650, 24, "MÁQUINA (computarizado)", negrita=True),
         '<line x1="395" y1="8" x2="395" y2="685" stroke="#a3261c" stroke-width="3" stroke-dasharray="10 7"/>']
    for y, t in ((50, "Dueño:|elegir cuidador y fechas"), (180, "Cuidador:|decidir si acepta"),
                 (310, "Dueño: entregar mascota|y acordar el pago"), (440, "Cuidador:|realizar el servicio"),
                 (570, "Dueño:|valorar el servicio")):
        c.append(caja(15, y, 225, 76, t, "manual", 14))
    for y, t in ((50, "Registrar solicitud|y calcular total"), (180, "Actualizar estado:|aceptada o rechazada"),
                 (440, "Actualizar estado:|finalizada"), (570, "Validar y publicar|evaluación")):
        c.append(caja(520, y, 205, 76, t, "proceso", 14))
    c += [linea((240, 78), (520, 78)), nota(317, 57, "mascota, servicio|y fechas"),
          linea((520, 108), (240, 108)), nota(450, 122, "costo total"),
          linea((240, 218), (520, 218)), nota(317, 206, "decisión"),
          linea((127, 386), (127, 440)), nota(140, 413, "mascota e indicaciones", "start"),
          linea((240, 478), (520, 478)), nota(317, 466, "aviso de término"),
          linea((240, 608), (520, 608)), nota(317, 596, "nota y comentario")]
    for y, t in ((126, "solicitud recibida"), (256, "servicio aceptado"), (516, "servicio finalizado")):
        c += [linea((560, y), (560, y + 26), (127, y + 26), (127, y + 54)), nota(265, y + 15, t)]
    c += [linea((725, y + 38), (765, y + 38), doble=True) for y in (50, 180, 440)]
    c += [almacen(765, 50, 135, 466, "reservas|(SQLite)", 16),
          linea((800, 516), (800, 545), (680, 545), (680, 570)), nota(740, 533, "estado"),
          linea((725, 608), (765, 608)), almacen(765, 583, 135, 50, "evaluaciones|(SQLite)")]
    return lienzo(915, 690, c)


if __name__ == "__main__":
    for funcion in (arquitectura, datos, dfd, frontera):
        (DESTINO / f"{funcion.__name__}.svg").write_text(funcion(), encoding="utf-8")
