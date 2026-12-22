"""Pet Friendly Home: prototipo web para buscar, contratar y evaluar cuidadores de mascotas."""
import os
import re
import secrets
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import db as datos
from db import COMUNAS, ESPECIES, SERVICIOS, conectar, unidades
from especificaciones import REQUISITOS

MAX_DIAS = 60
TARIFA_MIN, TARIFA_MAX = 1000, 200000
FILTROS = ("comuna", "especie", "servicio", "desde", "hasta", "orden")

ESTADOS = {  # estado: (nombre visible, próximo paso para el dueño, próximo paso para el cuidador)
    "pendiente": ("Pendiente", "Espera la respuesta del cuidador.", "Acepta o rechaza la solicitud."),
    "aceptada": ("Aceptada", "El cuidador confirmó el servicio.",
                 "Marca el servicio como finalizado cuando termine."),
    "rechazada": ("Rechazada", "Busca otro cuidador para estas fechas.", "No tienes acciones pendientes."),
    "cancelada": ("Cancelada", "No tienes acciones pendientes.", "El dueño canceló la reserva."),
    "finalizada": ("Finalizada", "Cuéntanos cómo fue el servicio.", "El dueño ya puede evaluarte."),
}
# acción: (rol que la ejecuta, estados de origen, estado final, aviso)
TRANSICIONES = {
    "aceptar": ("cuidador", ("pendiente",), "aceptada", "Aceptaste la solicitud."),
    "rechazar": ("cuidador", ("pendiente",), "rechazada", "Rechazaste la solicitud."),
    "finalizar": ("cuidador", ("aceptada",), "finalizada", "Marcaste el servicio como finalizado."),
    "cancelar": ("dueno", ("pendiente", "aceptada"), "cancelada", "Cancelaste la reserva."),
}

CONSULTA_CUIDADORES = """
SELECT c.usuario_id AS id, u.nombre, c.comuna, c.descripcion,
       AVG(e.nota) AS promedio, COUNT(e.nota) AS cantidad
FROM cuidadores c JOIN usuarios u ON u.id = c.usuario_id
LEFT JOIN reservas r ON r.cuidador_id = c.usuario_id
LEFT JOIN evaluaciones e ON e.reserva_id = r.id
"""


def clave_secreta(carpeta):
    """Usa SECRET_KEY si existe; si no, genera una y la conserva en instance/."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    archivo = Path(carpeta) / "secret_key"
    if not archivo.exists():
        archivo.write_text(secrets.token_hex(32))
    return archivo.read_text()


def leer_fecha(texto):
    try:
        return date.fromisoformat(texto or "")
    except ValueError:
        return None


def ocupado(cuidador_id, desde, hasta):
    """Indica si el cuidador ya tiene una reserva aceptada que se cruza con el rango."""
    return conectar().execute(
        "SELECT 1 FROM reservas WHERE cuidador_id=? AND estado='aceptada' AND desde<=? AND hasta>=?",
        (cuidador_id, hasta.isoformat(), desde.isoformat())).fetchone() is not None


def solicitud_repetida(cuidador_id, mascota_id, desde, hasta):
    """Indica si la mascota ya tiene una solicitud vigente con ese cuidador en fechas que se cruzan."""
    return conectar().execute(
        "SELECT 1 FROM reservas WHERE cuidador_id=? AND mascota_id=? AND estado IN ('pendiente','aceptada') "
        "AND desde<=? AND hasta>=?",
        (cuidador_id, mascota_id, hasta.isoformat(), desde.isoformat())).fetchone() is not None


def validar_rango(desde, hasta, servicio, errores):
    if not desde:
        errores["desde"] = "Elige la fecha de inicio."
    elif desde < date.today():
        errores["desde"] = "La fecha de inicio no puede ser anterior a hoy."
    if not hasta:
        errores["hasta"] = "Elige la fecha de término."
    elif desde and hasta < desde:
        errores["hasta"] = "La fecha de término debe ser igual o posterior al inicio."
    elif desde and servicio == "alojamiento" and hasta == desde:
        errores["hasta"] = "El alojamiento necesita al menos una noche."
    elif desde and (hasta - desde).days > MAX_DIAS:
        errores["hasta"] = f"El servicio puede durar hasta {MAX_DIAS} días."


def requiere(rol=None):
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if g.usuario is None:
                flash("Ingresa a tu cuenta para continuar.", "info")
                return redirect(url_for("ingresar", siguiente=request.full_path.rstrip("?")))
            if rol and g.usuario["rol"] != rol:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def destino_seguro(ruta):
    """Acepta solo rutas internas, para no redirigir a otros sitios."""
    if ruta and ruta.startswith("/") and not ruta.startswith("//") and "\\" not in ruta:
        return ruta
    return url_for("inicio")


def filtros_actuales():
    """Filtros de búsqueda presentes en la dirección."""
    return {k: request.args.get(k, "") for k in FILTROS}


def obtener_cuidador(cuidador_id):
    fila = conectar().execute(CONSULTA_CUIDADORES + " WHERE c.usuario_id=? GROUP BY c.usuario_id",
                              (cuidador_id,)).fetchone()
    if fila is None:
        abort(404)
    return completar(fila)


def completar(fila):
    db = conectar()
    cuidador = dict(fila)
    cuidador["especies"] = [f["especie"] for f in db.execute(
        "SELECT especie FROM cuidador_especies WHERE cuidador_id=?", (fila["id"],))]
    cuidador["tarifas"] = {f["servicio"]: f["precio"] for f in db.execute(
        "SELECT servicio, precio FROM tarifas WHERE cuidador_id=? ORDER BY servicio", (fila["id"],))}
    return cuidador


def leer_tarifa(texto):
    """Convierte «8000», «8.000» o «$8.000» en un número; devuelve None si no es una tarifa válida."""
    limpio = texto.replace("$", "").replace(" ", "")
    if not re.fullmatch(r"[0-9]{1,6}|[0-9]{1,3}\.[0-9]{3}", limpio):
        return None
    valor = int(limpio.replace(".", ""))
    return valor if TARIFA_MIN <= valor <= TARIFA_MAX else None


def leer_perfil(form, errores):
    """Valida los datos propios del cuidador (registro y edición)."""
    perfil = {"comuna": form.get("comuna", ""), "descripcion": form.get("descripcion", "").strip(),
              "especies": [e for e in form.getlist("especies") if e in ESPECIES], "tarifas": {}}
    if perfil["comuna"] not in COMUNAS:
        errores["comuna"] = "Elige tu comuna."
    if not 20 <= len(perfil["descripcion"]) <= 400:
        errores["descripcion"] = "Describe tu experiencia en 20 a 400 caracteres."
    if not perfil["especies"]:
        errores["especies"] = "Marca al menos un tipo de mascota."
    # Se conserva lo escrito para que una tarifa con error no se pierda al corregirla.
    perfil["escritas"] = {s: form.get(f"precio_{s}", "").strip() for s in SERVICIOS}
    for servicio, texto in perfil["escritas"].items():
        if texto:
            perfil["tarifas"][servicio] = leer_tarifa(texto)
            if perfil["tarifas"][servicio] is None:
                errores[f"precio_{servicio}"] = "Escribe un valor entre $1.000 y $200.000."
    if not perfil["tarifas"]:
        errores["tarifas"] = "Indica la tarifa de al menos un servicio."
    return perfil


def guardar_perfil(usuario_id, perfil):
    db = conectar()
    db.execute("INSERT INTO cuidadores VALUES (?,?,?) ON CONFLICT(usuario_id) DO UPDATE SET "
               "comuna=excluded.comuna, descripcion=excluded.descripcion",
               (usuario_id, perfil["comuna"], perfil["descripcion"]))
    db.execute("DELETE FROM cuidador_especies WHERE cuidador_id=?", (usuario_id,))
    db.execute("DELETE FROM tarifas WHERE cuidador_id=?", (usuario_id,))
    db.executemany("INSERT INTO cuidador_especies VALUES (?,?)", [(usuario_id, e) for e in perfil["especies"]])
    db.executemany("INSERT INTO tarifas VALUES (?,?,?)",
                   [(usuario_id, s, p) for s, p in perfil["tarifas"].items()])


def create_app(config=None):
    app = Flask(__name__)
    Path(app.instance_path).mkdir(exist_ok=True)
    app.config.update(DATABASE=os.path.join(app.instance_path, "pet_friendly_home.db"),
                      SESSION_COOKIE_SAMESITE="Lax")
    app.config.update(config or {})
    app.secret_key = app.config.get("SECRET_KEY") or clave_secreta(app.instance_path)
    app.teardown_appcontext(datos.cerrar)
    with app.app_context():
        datos.preparar()

    app.jinja_env.globals.update(COMUNAS=COMUNAS, ESPECIES=ESPECIES, SERVICIOS=SERVICIOS,
                                 ESTADOS=ESTADOS, REQUISITOS=REQUISITOS)
    app.jinja_env.filters["pesos"] = lambda n: "$" + f"{n:,}".replace(",", ".")
    app.jinja_env.filters["fecha"] = lambda t: date.fromisoformat(str(t)).strftime("%d\u2011%m\u2011%Y")
    app.jinja_env.filters["nota"] = lambda n: f"{n:.1f}".replace(".", ",")

    @app.before_request
    def preparar_peticion():
        g.usuario = None
        if "usuario_id" in session:
            g.usuario = conectar().execute("SELECT id, nombre, rol FROM usuarios WHERE id=?",
                                           (session["usuario_id"],)).fetchone()
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        if request.method == "POST" and not secrets.compare_digest(
                request.form.get("csrf", "").encode(), session["csrf"].encode()):
            abort(400)

    def entrar(usuario_id):
        especificaciones = session.get("especificaciones")
        session.clear()
        session["usuario_id"] = usuario_id
        if especificaciones:
            session["especificaciones"] = True

    # ---------- Búsqueda y perfiles ----------

    @app.get("/")
    def inicio():
        mejores = conectar().execute(CONSULTA_CUIDADORES + " GROUP BY c.usuario_id "
                                     "HAVING cantidad > 0 ORDER BY promedio DESC, cantidad DESC LIMIT 3")
        cuidadores = [completar(f) for f in mejores.fetchall()]
        for c in cuidadores:
            c["servicio_visto"] = min(c["tarifas"], key=c["tarifas"].get)
        return render_template("inicio.html", cuidadores=cuidadores, filtros={}, errores={}, hoy=date.today())

    @app.get("/cuidadores")
    def buscar():
        filtros = filtros_actuales()
        errores, donde, valores = {}, [], []
        if filtros["comuna"] in COMUNAS:
            donde.append("c.comuna=?")
            valores.append(filtros["comuna"])
        if filtros["especie"] in ESPECIES:
            donde.append("EXISTS (SELECT 1 FROM cuidador_especies x WHERE x.cuidador_id=c.usuario_id "
                         "AND x.especie=?)")
            valores.append(filtros["especie"])
        if filtros["servicio"] in SERVICIOS:
            donde.append("EXISTS (SELECT 1 FROM tarifas t WHERE t.cuidador_id=c.usuario_id AND t.servicio=?)")
            valores.append(filtros["servicio"])
        desde, hasta = leer_fecha(filtros["desde"]), leer_fecha(filtros["hasta"])
        if filtros["desde"] or filtros["hasta"]:
            validar_rango(desde, hasta, filtros["servicio"], errores)
        fechas_validas = not errores
        if filtros["orden"] == "precio" and filtros["servicio"] not in SERVICIOS:
            errores["orden"] = "Elige un servicio para comparar precios."
        filas = conectar().execute(
            CONSULTA_CUIDADORES + (" WHERE " + " AND ".join(donde) if donde else "")
            + " GROUP BY c.usuario_id", valores).fetchall()
        cuidadores = [completar(f) for f in filas] if fechas_validas else []
        if desde and hasta and fechas_validas:
            cuidadores = [c for c in cuidadores if not ocupado(c["id"], desde, hasta)]
        for c in cuidadores:
            servicio = filtros["servicio"]
            c["servicio_visto"] = servicio if servicio in SERVICIOS else min(c["tarifas"], key=c["tarifas"].get)
        if filtros["orden"] == "precio" and "orden" not in errores:
            cuidadores.sort(key=lambda c: c["tarifas"][c["servicio_visto"]])
        else:
            cuidadores.sort(key=lambda c: (-(c["promedio"] or 0), -c["cantidad"]))
        return render_template("buscar.html", cuidadores=cuidadores, filtros=filtros,
                               errores=errores, fechas_validas=fechas_validas, hoy=date.today())

    @app.get("/cuidadores/<int:cuidador_id>")
    def cuidador(cuidador_id):
        opiniones = conectar().execute(
            "SELECT e.nota, e.comentario, e.fecha, r.servicio, u.nombre FROM evaluaciones e "
            "JOIN reservas r ON r.id=e.reserva_id JOIN usuarios u ON u.id=r.dueno_id "
            "WHERE r.cuidador_id=? ORDER BY e.fecha DESC", (cuidador_id,)).fetchall()
        return render_template("cuidador.html", c=obtener_cuidador(cuidador_id), opiniones=opiniones,
                               filtros=filtros_actuales())

    # ---------- Cuentas ----------

    @app.route("/registro", methods=["GET", "POST"])
    def registro():
        errores, valores, perfil = {}, {"rol": "dueno"}, {"especies": [], "tarifas": {}}
        if request.method == "POST":
            f = request.form
            valores = {"nombre": f.get("nombre", "").strip(), "correo": f.get("correo", "").strip().lower(),
                       "rol": f.get("rol", "")}
            if not 3 <= len(valores["nombre"]) <= 60:
                errores["nombre"] = "Escribe tu nombre y apellido."
            usuario, _, dominio = valores["correo"].partition("@")
            if not usuario or "." not in dominio or " " in valores["correo"]:
                errores["correo"] = "Escribe un correo válido, por ejemplo nombre@correo.cl."
            if len(f.get("clave", "")) < 8:
                errores["clave"] = "La contraseña debe tener al menos 8 caracteres."
            if valores["rol"] not in ("dueno", "cuidador"):
                errores["rol"] = "Elige cómo usarás el sitio."
            if valores["rol"] == "cuidador":
                perfil = leer_perfil(f, errores)
            if not errores:
                db = conectar()
                try:
                    uid = db.execute("INSERT INTO usuarios (nombre, correo, clave, rol) VALUES (?,?,?,?)",
                                     (valores["nombre"], valores["correo"],
                                      generate_password_hash(f["clave"]), valores["rol"])).lastrowid
                except sqlite3.IntegrityError:
                    errores["correo"] = "Ya existe una cuenta con este correo. Prueba ingresando."
                else:
                    if valores["rol"] == "cuidador":
                        guardar_perfil(uid, perfil)
                    db.commit()
                    entrar(uid)
                    flash("Creaste tu cuenta.", "ok")
                    return redirect(url_for("reservas" if valores["rol"] == "cuidador" else "mascotas"))
        return render_template("registro.html", errores=errores, v=valores, p=perfil)

    @app.route("/ingresar", methods=["GET", "POST"])
    def ingresar():
        error, correo = None, ""
        siguiente = request.values.get("siguiente", "")
        if request.method == "POST":
            correo = request.form.get("correo", "").strip().lower()
            fila = conectar().execute("SELECT id, clave, rol FROM usuarios WHERE correo=?", (correo,)).fetchone()
            if fila and check_password_hash(fila["clave"], request.form.get("clave", "")):
                entrar(fila["id"])
                if not siguiente and fila["rol"] == "cuidador":
                    return redirect(url_for("reservas"))
                return redirect(destino_seguro(siguiente))
            error = "El correo o la contraseña no coinciden. Revísalos e intenta de nuevo."
        return render_template("ingresar.html", error=error, correo=correo, siguiente=siguiente)

    @app.post("/demo/<rol>")
    def demo(rol):
        """Acceso directo a las cuentas ficticias, para revisar el prototipo."""
        correos = {"dueno": "dueno1@example.com", "cuidador": "cuidador1@example.com"}
        if rol not in correos:
            abort(404)
        entrar(conectar().execute("SELECT id FROM usuarios WHERE correo=?", (correos[rol],)).fetchone()["id"])
        siguiente = request.form.get("siguiente")
        return redirect(destino_seguro(siguiente) if siguiente and rol == "dueno" else url_for("reservas"))

    @app.post("/salir")
    def salir():
        especificaciones = session.get("especificaciones")
        session.clear()
        if especificaciones:
            session["especificaciones"] = True
        flash("Cerraste tu sesión.", "ok")
        return redirect(url_for("inicio"))

    @app.route("/mi-perfil", methods=["GET", "POST"])
    @requiere("cuidador")
    def perfil():
        errores = {}
        p = obtener_cuidador(g.usuario["id"])
        if request.method == "POST":
            p = leer_perfil(request.form, errores)
            if not errores:
                guardar_perfil(g.usuario["id"], p)
                conectar().commit()
                flash("Guardaste los cambios de tu perfil.", "ok")
                return redirect(url_for("cuidador", cuidador_id=g.usuario["id"]))
        return render_template("perfil.html", p=p, errores=errores)

    # ---------- Mascotas ----------

    @app.route("/mascotas", methods=["GET", "POST"])
    @requiere("dueno")
    def mascotas():
        db, errores = conectar(), {}
        siguiente = request.values.get("siguiente", "")
        v = {k: request.form.get(k, "").strip() for k in ("nombre", "especie", "cuidados")}
        if request.method == "POST":
            if not 1 <= len(v["nombre"]) <= 40:
                errores["nombre"] = "Escribe el nombre de tu mascota."
            if v["especie"] not in ESPECIES:
                errores["especie"] = "Elige el tipo de mascota."
            if len(v["cuidados"]) > 300:
                errores["cuidados"] = "Usa hasta 300 caracteres."
            if not errores:
                db.execute("INSERT INTO mascotas (dueno_id, nombre, especie, cuidados) VALUES (?,?,?,?)",
                           (g.usuario["id"], v["nombre"], v["especie"], v["cuidados"]))
                db.commit()
                flash(f"Registraste a {v['nombre']}.", "ok")
                return redirect(destino_seguro(siguiente) if siguiente else url_for("mascotas"))
        lista = db.execute("SELECT * FROM mascotas WHERE dueno_id=? ORDER BY nombre", (g.usuario["id"],)).fetchall()
        return render_template("mascotas.html", mascotas=lista, errores=errores, v=v, siguiente=siguiente)

    # ---------- Contratación ----------

    @app.route("/contratar/<int:cuidador_id>", methods=["GET", "POST"])
    @requiere("dueno")
    def contratar(cuidador_id):
        db, errores = conectar(), {}
        c = obtener_cuidador(cuidador_id)
        propias = db.execute("SELECT * FROM mascotas WHERE dueno_id=? ORDER BY nombre", (g.usuario["id"],)).fetchall()
        compatibles = [m for m in propias if m["especie"] in c["especies"]]
        origen = request.form if request.method == "POST" else request.args
        v = {k: origen.get(k, "").strip() for k in ("mascota", "servicio", "desde", "hasta", "mensaje")}
        paso = request.form.get("paso")
        if request.method == "POST" and paso in ("revisar", "enviar"):
            mascota = next((m for m in compatibles if str(m["id"]) == v["mascota"]), None)
            if mascota is None:
                errores["mascota"] = "Elige la mascota que necesita cuidado."
            if v["servicio"] not in c["tarifas"]:
                errores["servicio"] = "Elige un servicio."
            desde, hasta = leer_fecha(v["desde"]), leer_fecha(v["hasta"])
            validar_rango(desde, hasta, v["servicio"], errores)
            if len(v["mensaje"]) > 300:
                errores["mensaje"] = "Usa hasta 300 caracteres."
            if not errores and ocupado(cuidador_id, desde, hasta):
                errores["desde"] = f"{c['nombre']} ya tiene un servicio en esas fechas. Prueba con otras."
            if not errores and solicitud_repetida(cuidador_id, mascota["id"], desde, hasta):
                errores["desde"] = (f"Ya tienes una solicitud vigente para {mascota['nombre']} en esas fechas. "
                                    "Revísala en «Mis reservas».")
            if not errores:
                cantidad = unidades(v["servicio"], desde, hasta)
                total = cantidad * c["tarifas"][v["servicio"]]
                total_visto = request.form.get("total")
                if paso == "revisar" or total_visto != str(total):
                    if paso == "enviar":
                        flash("El total cambió. Revísalo antes de enviar la solicitud.", "error")
                    return render_template("confirmar.html", c=c, v=v, mascota=mascota,
                                           cantidad=cantidad, total=total)
                db.execute("INSERT INTO reservas (dueno_id, cuidador_id, mascota_id, servicio, desde, hasta, "
                           "mensaje, total) VALUES (?,?,?,?,?,?,?,?)",
                           (g.usuario["id"], cuidador_id, mascota["id"], v["servicio"], v["desde"],
                            v["hasta"], v["mensaje"], total))
                db.commit()
                flash(f"Enviaste tu solicitud a {c['nombre']}.", "ok")
                return redirect(url_for("reservas"))
        return render_template("contratar.html", c=c, mascotas=compatibles, v=v, filtros=filtros_actuales(),
                               errores=errores, hoy=date.today())

    @app.get("/reservas")
    @requiere()
    def reservas():
        propia, otra = (("dueno_id", "cuidador_id") if g.usuario["rol"] == "dueno"
                        else ("cuidador_id", "dueno_id"))
        filas = conectar().execute(
            f"SELECT r.*, u.nombre AS persona, u.correo, m.nombre AS mascota, m.especie, m.cuidados, e.nota "
            f"FROM reservas r JOIN usuarios u ON u.id=r.{otra} JOIN mascotas m ON m.id=r.mascota_id "
            f"LEFT JOIN evaluaciones e ON e.reserva_id=r.id WHERE r.{propia}=? "
            "ORDER BY r.estado NOT IN ('pendiente','aceptada'), r.desde DESC", (g.usuario["id"],)).fetchall()
        return render_template("reservas.html", reservas=filas, hoy=date.today().isoformat())

    @app.post("/reservas/<int:reserva_id>/<accion>")
    @requiere()
    def cambiar_estado(reserva_id, accion):
        if accion not in TRANSICIONES:
            abort(404)
        rol, origenes, final, aviso = TRANSICIONES[accion]
        db = conectar()
        db.execute("BEGIN IMMEDIATE")  # reserva la escritura: evita dos aceptaciones simultáneas cruzadas
        r = db.execute("SELECT * FROM reservas WHERE id=?", (reserva_id,)).fetchone()
        if r is None or g.usuario["rol"] != rol or r[f"{rol}_id"] != g.usuario["id"]:
            abort(404)
        desde, hasta = date.fromisoformat(r["desde"]), date.fromisoformat(r["hasta"])
        if r["estado"] not in origenes:
            flash("La reserva cambió de estado. Revisa su situación actual.", "error")
        elif accion == "aceptar" and desde < date.today():
            flash("La solicitud venció porque su fecha de inicio ya pasó. Puedes rechazarla.", "error")
        elif accion == "aceptar" and ocupado(g.usuario["id"], desde, hasta):
            flash("Ya aceptaste otro servicio en esas fechas.", "error")
        elif accion == "finalizar" and date.today() < hasta:
            flash("Podrás finalizar el servicio desde su fecha de término.", "error")
        elif accion == "cancelar" and r["estado"] == "aceptada" and date.today() >= desde:
            flash("El servicio ya comenzó. Coordina cualquier cambio con el cuidador.", "error")
        else:
            db.execute("UPDATE reservas SET estado=? WHERE id=?", (final, reserva_id))
            db.commit()
            flash(aviso, "ok")
        return redirect(url_for("reservas"))

    @app.route("/reservas/<int:reserva_id>/evaluar", methods=["GET", "POST"])
    @requiere("dueno")
    def evaluar(reserva_id):
        db, errores = conectar(), {}
        r = db.execute(
            "SELECT r.*, u.nombre AS persona, m.nombre AS mascota, e.nota FROM reservas r "
            "JOIN usuarios u ON u.id=r.cuidador_id JOIN mascotas m ON m.id=r.mascota_id "
            "LEFT JOIN evaluaciones e ON e.reserva_id=r.id WHERE r.id=? AND r.dueno_id=?",
            (reserva_id, g.usuario["id"])).fetchone()
        if r is None:
            abort(404)
        if r["estado"] != "finalizada" or r["nota"]:
            flash("Solo puedes evaluar una vez cada servicio finalizado.", "error")
            return redirect(url_for("reservas"))
        v = {"nota": request.form.get("nota", ""), "comentario": request.form.get("comentario", "").strip()}
        if request.method == "POST":
            if v["nota"] not in ("1", "2", "3", "4", "5"):
                errores["nota"] = "Elige una nota de 1 a 5 estrellas."
            if not 10 <= len(v["comentario"]) <= 400:
                errores["comentario"] = "Escribe un comentario de 10 a 400 caracteres."
            if not errores:
                db.execute("INSERT INTO evaluaciones VALUES (?,?,?,?)",
                           (reserva_id, int(v["nota"]), v["comentario"], date.today().isoformat()))
                db.commit()
                flash("Publicaste tu evaluación.", "ok")
                return redirect(url_for("cuidador", cuidador_id=r["cuidador_id"]))
        return render_template("evaluar.html", r=r, v=v, errores=errores)

    # ---------- Apoyo ----------

    @app.get("/ayuda")
    def ayuda():
        return render_template("ayuda.html")

    @app.get("/especificaciones")
    def especificaciones():
        return render_template("especificaciones.html")

    @app.get("/diseno")
    def diseno():
        return render_template("diseno.html")

    @app.post("/especificaciones/modo")
    def modo_especificaciones():
        session["especificaciones"] = not session.get("especificaciones")
        return redirect(url_for("especificaciones"))

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def error(e):
        textos = {
            400: ("El formulario venció", "Vuelve a la página anterior, recárgala y envía los datos otra vez."),
            403: ("Esta página es para otro tipo de cuenta", "Ingresa con el perfil que corresponde."),
            404: ("No encontramos esta página", "Puede que el enlace esté incompleto o que ya no exista."),
        }
        return render_template("error.html", titulo=textos[e.code][0], texto=textos[e.code][1]), e.code

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.environ.get("PORT", 5000)))
