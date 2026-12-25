"""Base de datos SQLite: esquema, catálogos y datos de demostración."""
import sqlite3
from datetime import date, timedelta

from flask import current_app, g
from werkzeug.security import generate_password_hash

COMUNAS = ["La Florida", "Las Condes", "Maipú", "Ñuñoa", "Providencia",
           "Puente Alto", "San Miguel", "Santiago"]
ESPECIES = {"perro": "Perro", "gato": "Gato", "ave": "Ave", "roedor": "Conejo o roedor"}
SERVICIOS = {  # clave: (nombre, unidad de cobro)
    "alojamiento": ("Alojamiento", "noche"),
    "paseo": ("Paseo", "día"),
    "visita": ("Visita a domicilio", "día"),
}
APOYOS = {  # apoyos que el cuidador declara ofrecer a dueños con distintas necesidades
    "retiro": "Retira y entrega a la mascota en tu domicilio",
    "escrito": "Coordina todo por escrito",
    "senas": "Se comunica en lengua de señas chilena",
    "acceso": "Recibe en un lugar sin escalones",
}
APOYOS_CORTOS = {"retiro": "Retiro a domicilio", "escrito": "Todo por escrito",
                 "senas": "Lengua de señas", "acceso": "Sin escalones"}  # para la lista del filtro

# Contraseña de las cuentas ficticias de demostración (solo para el prototipo).
CLAVE_DEMO = "demo1234"

ESQUEMA = """
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE,
    clave TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('dueno', 'cuidador'))
);
CREATE TABLE cuidadores (
    usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id),
    comuna TEXT NOT NULL,
    descripcion TEXT NOT NULL
);
CREATE TABLE cuidador_especies (
    cuidador_id INTEGER NOT NULL REFERENCES cuidadores(usuario_id),
    especie TEXT NOT NULL,
    PRIMARY KEY (cuidador_id, especie)
);
CREATE TABLE tarifas (
    cuidador_id INTEGER NOT NULL REFERENCES cuidadores(usuario_id),
    servicio TEXT NOT NULL,
    precio INTEGER NOT NULL CHECK (precio > 0),
    PRIMARY KEY (cuidador_id, servicio)
);
CREATE TABLE mascotas (
    id INTEGER PRIMARY KEY,
    dueno_id INTEGER NOT NULL REFERENCES usuarios(id),
    nombre TEXT NOT NULL,
    especie TEXT NOT NULL,
    cuidados TEXT NOT NULL DEFAULT '',
    activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1))
);
CREATE TABLE reservas (
    id INTEGER PRIMARY KEY,
    dueno_id INTEGER NOT NULL REFERENCES usuarios(id),
    cuidador_id INTEGER NOT NULL REFERENCES cuidadores(usuario_id),
    mascota_id INTEGER NOT NULL REFERENCES mascotas(id),
    servicio TEXT NOT NULL,
    desde TEXT NOT NULL,
    hasta TEXT NOT NULL,
    mensaje TEXT NOT NULL DEFAULT '',
    total INTEGER NOT NULL,
    estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN
        ('pendiente', 'aceptada', 'rechazada', 'cancelada', 'finalizada'))
);
CREATE TABLE evaluaciones (
    reserva_id INTEGER PRIMARY KEY REFERENCES reservas(id),
    nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
    comentario TEXT NOT NULL,
    fecha TEXT NOT NULL
);
"""
ESQUEMA_APOYOS = """
CREATE TABLE cuidador_apoyos (
    cuidador_id INTEGER NOT NULL REFERENCES cuidadores(usuario_id),
    apoyo TEXT NOT NULL,
    PRIMARY KEY (cuidador_id, apoyo)
);
"""
APOYOS_DEMO = {1: ("retiro", "escrito"), 3: ("escrito", "senas"), 4: ("acceso",), 5: ("retiro", "acceso")}


def conectar():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def cerrar(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def unidades(servicio, desde, hasta):
    """Noches para alojamiento; días, contando ambos extremos, para el resto."""
    dias = (hasta - desde).days
    return dias if servicio == "alojamiento" else dias + 1


def crear_apoyos(db):
    """Crea la tabla de apoyos y la completa para los cuidadores ficticios."""
    db.execute(ESQUEMA_APOYOS)
    for numero, apoyos in APOYOS_DEMO.items():
        db.executemany("INSERT INTO cuidador_apoyos SELECT id, ? FROM usuarios WHERE correo=?",
                       [(a, f"cuidador{numero}@example.com") for a in apoyos])


def actualizar(db):
    """Agrega lo que falta en una base creada con una versión anterior, sin perder sus datos."""
    if "activa" not in [c["name"] for c in db.execute("PRAGMA table_info(mascotas)")]:
        db.execute("ALTER TABLE mascotas ADD COLUMN activa INTEGER NOT NULL DEFAULT 1 CHECK (activa IN (0, 1))")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'cuidador_apoyos'").fetchone():
        crear_apoyos(db)
    db.commit()


def preparar():
    """Crea las tablas y carga la demostración si la base está vacía."""
    db = conectar()
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'usuarios'").fetchone():
        actualizar(db)
        return
    db.executescript(ESQUEMA)
    clave = generate_password_hash(CLAVE_DEMO)

    def usuario(nombre, correo, rol):
        return db.execute("INSERT INTO usuarios (nombre, correo, clave, rol) VALUES (?,?,?,?)",
                          (nombre, correo, clave, rol)).lastrowid

    cuidadores = [
        ("Camila Rojas", "Ñuñoa", "Vivo en casa con patio cerrado y tengo experiencia con perros mayores "
         "que toman medicamentos. Envío un reporte cada tarde.",
         ["perro", "gato"], {"alojamiento": 18000, "paseo": 8000}),
        ("Matías Fuentes", "Providencia", "Paseo perros en grupos de máximo tres. Conozco bien los parques "
         "del sector y ajusto el recorrido a la energía de cada uno.",
         ["perro"], {"paseo": 7000}),
        ("Antonia Vera", "Ñuñoa", "Me especializo en gatos tímidos: voy a tu casa para que no cambien de "
         "ambiente. Limpio la arena, juego con ellos y dejo registro.",
         ["gato", "ave"], {"visita": 10000}),
        ("Diego Sandoval", "Maipú", "Recibo una sola familia de mascotas a la vez. Departamento con mallas "
         "de seguridad en ventanas y balcón.",
         ["perro", "gato", "roedor"], {"alojamiento": 15000, "visita": 9000}),
        ("Valentina Soto", "Las Condes", "Técnica veterinaria. Puedo administrar medicamentos y cuidar "
         "mascotas en recuperación.",
         ["perro", "gato", "ave", "roedor"], {"alojamiento": 26000, "visita": 14000}),
        ("Joaquín Morales", "Santiago", "Trabajo desde casa y acompaño a las mascotas durante todo el día. "
         "Acepto conejos y roedores con su propia jaula.",
         ["gato", "roedor"], {"alojamiento": 13000, "visita": 8000}),
    ]
    ids = {}
    for i, (nombre, comuna, texto, especies, tarifas) in enumerate(cuidadores, 1):
        uid = ids[nombre] = usuario(nombre, f"cuidador{i}@example.com", "cuidador")
        db.execute("INSERT INTO cuidadores VALUES (?,?,?)", (uid, comuna, texto))
        db.executemany("INSERT INTO cuidador_especies VALUES (?,?)", [(uid, e) for e in especies])
        db.executemany("INSERT INTO tarifas VALUES (?,?,?)", [(uid, s, p) for s, p in tarifas.items()])

    crear_apoyos(db)

    def mascota(dueno, nombre, especie, cuidados=""):
        return db.execute("INSERT INTO mascotas (dueno_id, nombre, especie, cuidados) VALUES (?,?,?,?)",
                          (dueno, nombre, especie, cuidados)).lastrowid

    paula = usuario("Paula Herrera", "dueno1@example.com", "dueno")
    luna = mascota(paula, "Luna", "perro", "Toma medicamento para la artritis a las 20:00.")
    milo = mascota(paula, "Milo", "gato", "Se esconde con las visitas.")
    andres = usuario("Andrés Pino", "dueno2@example.com", "dueno")
    toby = mascota(andres, "Toby", "perro")
    nube = mascota(andres, "Nube", "roedor")
    kiwi = mascota(andres, "Kiwi", "ave")

    hoy = date.today()

    def reserva(dueno, cuidador, animal, servicio, inicio, fin, estado, nota=None, comentario=""):
        cid = ids[cuidador]
        desde, hasta = hoy + timedelta(inicio), hoy + timedelta(fin)
        precio = db.execute("SELECT precio FROM tarifas WHERE cuidador_id=? AND servicio=?",
                            (cid, servicio)).fetchone()[0]
        rid = db.execute(
            "INSERT INTO reservas (dueno_id, cuidador_id, mascota_id, servicio, desde, hasta, total, estado)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (dueno, cid, animal, servicio, desde.isoformat(), hasta.isoformat(),
             precio * unidades(servicio, desde, hasta), estado)).lastrowid
        if nota:
            db.execute("INSERT INTO evaluaciones VALUES (?,?,?,?)",
                       (rid, nota, comentario, hasta.isoformat()))

    reserva(paula, "Camila Rojas", luna, "alojamiento", -60, -56, "finalizada", 5,
            "Luna volvió tranquila y con sus medicamentos al día. Los reportes de la tarde ayudan mucho.")
    reserva(andres, "Camila Rojas", toby, "paseo", -40, -38, "finalizada", 4,
            "Muy puntual. Me habría gustado recibir más fotos.")
    reserva(andres, "Matías Fuentes", toby, "paseo", -30, -28, "finalizada", 4,
            "Toby llega cansado y contento.")
    reserva(paula, "Diego Sandoval", milo, "alojamiento", -90, -87, "finalizada", 4,
            "Departamento seguro. Milo tardó en adaptarse, pero Diego tuvo paciencia.")
    reserva(andres, "Valentina Soto", kiwi, "visita", -20, -18, "finalizada", 5,
            "Se nota su experiencia, siguió las indicaciones del veterinario.")
    reserva(andres, "Joaquín Morales", nube, "alojamiento", -15, -12, "finalizada", 3,
            "Buen trato, aunque costó coordinar la entrega.")
    # Casos abiertos para recorrer el flujo completo.
    reserva(paula, "Antonia Vera", milo, "visita", -6, -4, "finalizada")
    reserva(paula, "Camila Rojas", luna, "paseo", -2, 0, "aceptada")
    reserva(andres, "Camila Rojas", toby, "alojamiento", 10, 13, "pendiente")
    db.commit()
