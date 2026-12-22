"""Pruebas del flujo completo. Ejecutar con: python -m unittest"""
import os
import re
import sys
import tempfile
import threading
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402
from especificaciones import REQUISITOS  # noqa: E402


def dia(n):
    return (date.today() + timedelta(n)).isoformat()


class Flujo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app({"DATABASE": os.path.join(self.tmp.name, "t.db"),
                               "SECRET_KEY": "solo-pruebas", "TESTING": True})
        self.c = self.app.test_client()

    def ver(self, ruta, estado=200):
        r = self.c.get(ruta)
        self.assertEqual(r.status_code, estado, ruta)
        return r.get_data(as_text=True)

    def enviar(self, ruta, estado=200, **campos):
        self.c.get("/")
        with self.c.session_transaction() as s:
            campos["csrf"] = s["csrf"]
        r = self.c.post(ruta, data=campos, follow_redirects=True)
        self.assertEqual(r.status_code, estado, ruta)
        return r.get_data(as_text=True)

    def sql(self, consulta, *valores):
        import sqlite3
        db = sqlite3.connect(self.app.config["DATABASE"])
        try:
            with db:
                return db.execute(consulta, valores).fetchall()
        finally:
            db.close()

    def solicitar(self, paso="enviar", **cambios):
        datos = {"mascota": 1, "servicio": "alojamiento", "desde": dia(30), "hasta": dia(33), "paso": paso, **cambios}
        if paso == "enviar":  # como en pantalla: primero se revisa y luego se envía el total mostrado
            html = self.enviar("/contratar/1", **{**datos, "paso": "revisar"})
            total = re.search(r'name="total" value="(\d+)"', html)
            if not total:
                return html
            datos["total"] = total[1]
        return self.enviar("/contratar/1", **datos)

    def test_busqueda_filtra_y_ordena(self):
        html = self.ver("/cuidadores?comuna=Ñuñoa&especie=gato")
        self.assertIn("2 cuidadores encontrados", html)
        html = self.ver("/cuidadores?servicio=alojamiento&orden=precio")
        self.assertLess(html.index("Joaquín Morales"), html.index("Valentina Soto"))

    def test_busqueda_excluye_ocupados(self):
        self.enviar("/demo/cuidador")
        rid = self.sql("SELECT id FROM reservas WHERE estado='pendiente'")[0][0]
        self.enviar(f"/reservas/{rid}/aceptar")
        self.assertNotIn("Camila Rojas</a>", self.ver(f"/cuidadores?desde={dia(11)}&hasta={dia(12)}"))
        self.assertIn("Camila Rojas</a>", self.ver(f"/cuidadores?desde={dia(20)}&hasta={dia(22)}"))

    def test_contratar_aceptar_finalizar_evaluar(self):
        self.enviar("/demo/dueno")
        self.assertIn("$54.000", self.solicitar("revisar"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM reservas WHERE desde=?", dia(30))[0][0], 0)
        self.assertIn("Enviaste tu solicitud", self.solicitar())
        rid = self.sql("SELECT id FROM reservas WHERE desde=?", dia(30))[0][0]
        self.assertIn("Solo puedes evaluar", self.enviar(f"/reservas/{rid}/evaluar", nota=5, comentario="Muy buen servicio"))
        self.enviar("/demo/cuidador")
        self.assertIn("Aceptaste", self.enviar(f"/reservas/{rid}/aceptar"))
        self.assertIn("desde su fecha de término", self.enviar(f"/reservas/{rid}/finalizar"))
        lista = self.sql("SELECT id FROM reservas WHERE estado='aceptada' AND hasta<=?", dia(0))[0][0]
        self.assertIn("como finalizado", self.enviar(f"/reservas/{lista}/finalizar"))
        self.enviar("/demo/dueno")
        self.assertIn("Elige una nota", self.enviar(f"/reservas/{lista}/evaluar", nota=9, comentario="Muy buen servicio"))
        self.assertIn("Publicaste tu evaluación", self.enviar(f"/reservas/{lista}/evaluar", nota=5, comentario="Muy buen servicio"))
        self.assertIn("Solo puedes evaluar una vez", self.enviar(f"/reservas/{lista}/evaluar", nota=1, comentario="Otra vez lo mismo"))

    def test_validaciones_de_contratacion(self):
        self.enviar("/demo/dueno")
        self.assertIn("anterior a hoy", self.solicitar(desde=dia(-1)))
        self.assertIn("igual o posterior", self.solicitar(hasta=dia(29)))
        self.assertIn("al menos una noche", self.solicitar(hasta=dia(30)))
        self.assertIn("Elige un servicio", self.solicitar(servicio="visita"))
        self.assertIn("Elige la mascota", self.solicitar(mascota=3))  # mascota de otra persona
        self.assertIn(dia(30), self.solicitar("corregir"))  # conserva los datos

    def test_no_acepta_dos_servicios_cruzados(self):
        self.enviar("/demo/dueno")
        self.solicitar()
        self.solicitar(mascota=2, desde=dia(31), hasta=dia(34))
        a, b = [f[0] for f in self.sql("SELECT id FROM reservas WHERE desde>=? ORDER BY id", dia(30))]
        self.enviar("/demo/cuidador")
        self.enviar(f"/reservas/{a}/aceptar")
        self.assertIn("Ya aceptaste otro servicio", self.enviar(f"/reservas/{b}/aceptar"))

    def test_ordenar_por_precio_exige_servicio(self):
        self.assertIn("Elige un servicio para comparar precios", self.ver("/cuidadores?orden=precio"))
        self.assertNotIn("Elige un servicio para", self.ver("/cuidadores?orden=precio&servicio=paseo"))

    def test_fechas_invalidas_no_muestran_resultados(self):
        html = self.ver(f"/cuidadores?desde={dia(5)}&hasta={dia(3)}")
        self.assertIn("igual o posterior", html)
        self.assertNotIn("cuidadores encontrados", html)

    def test_no_repite_solicitudes_vigentes(self):
        self.enviar("/demo/dueno")
        self.solicitar()
        self.assertIn("Ya tienes una solicitud vigente", self.solicitar(desde=dia(32), hasta=dia(35)))
        rid = self.sql("SELECT id FROM reservas WHERE desde=?", dia(30))[0][0]
        self.enviar(f"/reservas/{rid}/cancelar")
        self.assertIn("Enviaste tu solicitud", self.solicitar())

    def test_cancelar_solo_antes_del_inicio(self):
        self.enviar("/demo/dueno")
        iniciada = self.sql("SELECT id FROM reservas WHERE estado='aceptada'")[0][0]
        self.assertNotIn(f"/reservas/{iniciada}/cancelar", self.ver("/reservas"))
        self.assertIn("El servicio ya comenzó", self.enviar(f"/reservas/{iniciada}/cancelar"))
        self.solicitar()
        futura = self.sql("SELECT id FROM reservas WHERE desde=?", dia(30))[0][0]
        self.enviar("/demo/cuidador")
        self.enviar(f"/reservas/{futura}/aceptar")
        self.enviar("/demo/dueno")
        self.assertIn("Cancelaste la reserva", self.enviar(f"/reservas/{futura}/cancelar"))

    def test_tarifa_con_punto_de_miles(self):
        self.enviar("/demo/cuidador")
        datos = {"comuna": "Ñuñoa", "especies": "perro", "descripcion": "Paseos cortos por el barrio."}
        html = self.enviar("/mi-perfil", precio_alojamiento="18.000", precio_paseo="8.00", **datos)
        self.assertIn('id="error-precio_paseo"', html)
        self.assertIn('value="8.00"', html)  # conserva lo escrito
        self.assertEqual(len(self.sql("SELECT * FROM tarifas WHERE cuidador_id=1")), 2)
        self.enviar("/mi-perfil", precio_alojamiento="$18.000", precio_paseo="8.500", **datos)
        self.assertEqual(self.sql("SELECT servicio, precio FROM tarifas WHERE cuidador_id=1 ORDER BY servicio"),
                         [("alojamiento", 18000), ("paseo", 8500)])

    def test_no_acepta_solicitudes_vencidas(self):
        rid = self.sql("SELECT id FROM reservas WHERE estado='pendiente'")[0][0]
        self.sql("UPDATE reservas SET desde=?, hasta=? WHERE id=?", dia(-5), dia(-3), rid)
        self.enviar("/demo/cuidador")
        self.assertNotIn(f"/reservas/{rid}/aceptar", self.ver("/reservas"))
        self.assertIn("La solicitud venció", self.enviar(f"/reservas/{rid}/aceptar"))
        self.assertIn("Rechazaste la solicitud", self.enviar(f"/reservas/{rid}/rechazar"))

    def test_avisa_si_cambia_el_total(self):
        self.enviar("/demo/dueno")
        datos = {"mascota": 1, "servicio": "alojamiento", "desde": dia(30), "hasta": dia(33), "paso": "enviar"}
        self.assertIn("El total cambió", self.enviar("/contratar/1", total=1000, **datos))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM reservas WHERE desde=?", dia(30))[0][0], 0)
        self.assertIn("Enviaste tu solicitud", self.enviar("/contratar/1", total=54000, **datos))

    def test_aceptaciones_simultaneas(self):
        self.enviar("/demo/dueno")
        self.solicitar()
        self.solicitar(mascota=2, desde=dia(31), hasta=dia(34))
        ids = [f[0] for f in self.sql("SELECT id FROM reservas WHERE desde>=?", dia(30))]
        clientes = []
        for _ in ids:
            c = self.app.test_client()
            c.get("/")
            with c.session_transaction() as s:
                s["usuario_id"] = 1
                clientes.append((c, s["csrf"]))
        barrera = threading.Barrier(len(ids))

        def aceptar(rid, cliente, token):
            barrera.wait()
            cliente.post(f"/reservas/{rid}/aceptar", data={"csrf": token})

        for _ in range(5):
            self.sql("UPDATE reservas SET estado='pendiente' WHERE desde>=?", dia(30))
            hilos = [threading.Thread(target=aceptar, args=(r, *c)) for r, c in zip(ids, clientes)]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()
            aceptadas = self.sql("SELECT COUNT(*) FROM reservas WHERE estado='aceptada' AND desde>=?", dia(30))
            self.assertEqual(aceptadas[0][0], 1)

    def test_conserva_los_filtros_hasta_contratar(self):
        consulta = f"servicio=paseo&amp;desde={dia(20)}&amp;hasta={dia(21)}"
        ruta = consulta.replace("&amp;", "&")
        self.assertIn(f'href="/cuidadores/1?{consulta}"', self.ver(f"/cuidadores?{ruta}"))
        html = self.ver(f"/cuidadores/1?{ruta}")
        self.assertIn(f'href="/contratar/1?{consulta}"', html)
        self.assertIn(f'href="/cuidadores?{consulta}"', html)
        self.enviar("/demo/dueno")
        html = self.ver(f"/contratar/1?{ruta}")
        self.assertIn(f'value="{dia(20)}"', html)
        self.assertRegex(html, r'value="paseo" checked')
        # Lo que se escribe en el formulario prevalece sobre la dirección.
        html = self.enviar(f"/contratar/1?{ruta}", mascota=1, servicio="alojamiento", desde=dia(30),
                           hasta=dia(33), paso="revisar")
        self.assertIn("$54.000", html)

    def test_contacto_solo_si_fue_aceptada(self):
        self.enviar("/demo/dueno")
        self.assertEqual(self.ver("/reservas").count("Contacto:"), 1)
        self.assertIn("cuidador1@example.com", self.ver("/reservas"))

    def test_permisos(self):
        self.assertIn("Ingresa a tu cuenta", self.c.get("/reservas", follow_redirects=True).get_data(as_text=True))
        self.enviar("/demo/cuidador")
        self.ver("/contratar/2", 403)
        ajena = self.sql("SELECT id FROM reservas WHERE cuidador_id<>1")[0][0]
        self.enviar(f"/reservas/{ajena}/aceptar", 404)
        self.assertEqual(self.c.post("/salir").status_code, 400)  # sin token CSRF

    def test_registro_de_ambos_perfiles(self):
        base = {"nombre": "Ana Prueba", "correo": "ana@example.com", "clave": "clave-larga"}
        self.assertIn("al menos 8", self.enviar("/registro", **{**base, "clave": "corta", "rol": "dueno"}))
        self.assertIn("Registra a tu primera mascota", self.enviar("/registro", rol="dueno", **base))
        self.assertIn("Ya existe una cuenta", self.enviar("/registro", rol="dueno", **base))
        base["correo"] = "ana2@example.com"
        self.assertIn("Elige tu comuna", self.enviar("/registro", rol="cuidador", **base))
        self.assertIn("Todavía no recibes solicitudes", self.enviar(
            "/registro", rol="cuidador", comuna="Maipú", especies="gato", precio_visita="9000",
            descripcion="Cuido gatos en su propia casa.", **base))
        self.enviar("/salir")
        self.assertIn("no coinciden", self.enviar("/ingresar", correo=base["correo"], clave="otra"))
        self.assertIn("Salir", self.enviar("/ingresar", correo=base["correo"], clave="clave-larga"))

    def test_perfil_y_mascota(self):
        self.enviar("/demo/cuidador")
        self.assertIn("entre $1.000 y $200.000", self.enviar("/mi-perfil", precio_paseo="gratis"))
        self.assertIn("$9.500", self.enviar("/mi-perfil", comuna="Santiago", especies="perro", precio_paseo="9500",
                                            descripcion="Paseos cortos por el centro."))
        self.enviar("/demo/dueno")
        self.assertIn("Registraste a Coco", self.enviar("/mascotas", nombre="Coco", especie="ave"))

    def test_redireccion_solo_interna(self):
        self.c.get("/")
        with self.c.session_transaction() as s:
            token = s["csrf"]
        for ruta in ("//malo.example", "https://malo.example", "/\\malo.example"):
            with self.subTest(ruta):
                r = self.c.post("/ingresar", data={"csrf": token, "correo": "dueno1@example.com",
                                                   "clave": "demo1234", "siguiente": ruta})
                self.assertEqual(r.location, "/")
                with self.c.session_transaction() as s:
                    s["csrf"] = token

    def test_cada_requisito_funcional_tiene_etiqueta(self):
        self.enviar("/especificaciones/modo")
        rutas = {"dueno": ["/", "/cuidadores", "/cuidadores/1", "/mascotas", "/contratar/1", "/reservas",
                           "/ayuda", "/registro"], "cuidador": ["/reservas", "/mi-perfil"]}
        html = ""
        for rol, lista in rutas.items():
            self.enviar(f"/demo/{rol}")
            html += "".join(self.ver(r) for r in lista)
        self.enviar("/demo/dueno")
        html += self.solicitar("revisar")
        vistos = set(re.findall(r'class="rf"[^>]*>(RF-\d+)<', html))
        self.assertEqual(vistos, {c for c in REQUISITOS if c.startswith("RF")})

    def test_diseno_muestra_los_diagramas(self):
        self.assertIn('href="/diseno"', self.ver("/"))
        archivos = re.findall(r'src="(/static/diagramas/[^"]+)"', self.ver("/diseno"))
        self.assertEqual(len(archivos), 4)
        for ruta in archivos:
            with self.c.get(ruta) as r:
                self.assertEqual(r.status_code, 200, ruta)


if __name__ == "__main__":
    unittest.main()
