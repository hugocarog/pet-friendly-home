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
        for ruta in ("//malo.example", "https://malo.example", "/\\malo.example", "/\t/malo.example", "/\n/x"):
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

    def test_preferencias_de_visualizacion(self):
        self.assertIn('<html lang="es" class="">', self.ver("/"))
        html = self.enviar("/accesibilidad", texto="mayor", contraste="alto", espaciado="raro", siguiente="/ayuda")
        self.assertIn("Ayuda ·", html)
        self.assertIn('class="texto-mayor contraste-alto "', html)
        self.assertRegex(self.c.get_cookie("vista").value, r"^mayor\.alto\.normal$")
        self.assertEqual(self.c.get_cookie("vista").max_age, 365 * 24 * 3600)
        self.enviar("/demo/dueno")
        self.enviar("/salir")
        self.assertIn("contraste-alto", self.ver("/"))  # se conserva al cambiar de sesión
        self.assertNotIn("contraste-alto", self.enviar("/accesibilidad", accion="restablecer", contraste="alto"))
        self.c.set_cookie("vista", '"><script>.x.y')
        self.assertIn('class=""', self.ver("/"))

    def test_resumen_de_errores_enlaza_cada_campo(self):
        self.enviar("/demo/cuidador")
        casos = [self.enviar("/mi-perfil", precio_paseo="gratis"), self.enviar("/registro", rol=""),
                 self.enviar("/registro", rol="cuidador"), self.ver("/cuidadores?orden=precio&desde=x")]
        self.enviar("/demo/dueno")
        lista = self.sql("SELECT id FROM reservas WHERE estado='finalizada' AND dueno_id=7 ORDER BY id DESC")[0][0]
        casos += [self.enviar("/contratar/1", paso="revisar"), self.enviar("/mascotas"),
                  self.enviar("/mascotas/1/editar"), self.enviar(f"/reservas/{lista}/evaluar")]
        for i, html in enumerate(casos):
            with self.subTest(i):
                self.assertIn("<title>Error: ", html)
                resumen = re.search(r'role="alert".*?</div>', html, re.S)[0]
                enlaces = re.findall(r'href="#([^"]+)"', resumen)
                self.assertTrue(enlaces)
                for campo in enlaces:
                    self.assertEqual(html.count(f'id="{campo}"'), 1, campo)
                    self.assertIn(f'id="error-{campo}"', html)

    def test_apoyos_se_publican_y_filtran(self):
        html = self.ver("/cuidadores?apoyo=senas")
        self.assertIn("1 cuidador encontrado", html)
        self.assertIn("Antonia Vera", html)
        self.enviar("/demo/cuidador")
        datos = {"comuna": "Ñuñoa", "especies": "perro", "precio_paseo": "8000",
                 "descripcion": "Paseos cortos por el barrio."}
        datos["especies"] = ["perro", "perro"]  # un valor repetido no produce un error
        self.assertIn("lengua de señas", self.enviar("/mi-perfil", apoyos=["senas", "senas", "inventado"], **datos))
        self.assertEqual(self.sql("SELECT apoyo FROM cuidador_apoyos WHERE cuidador_id=1"), [("senas",)])
        self.assertIn("2 cuidadores encontrados", self.ver("/cuidadores?apoyo=senas"))
        self.enviar("/demo/dueno")
        self.assertIn('href="/contratar/1?apoyo=senas"', self.ver("/cuidadores/1?apoyo=senas"))

    def test_editar_y_retirar_mascota(self):
        self.enviar("/demo/dueno")
        self.assertIn("Guardaste los datos de Lunita", self.enviar(
            "/mascotas/1/editar", nombre="Lunita", cuidados="Medicamento a las 21:00.", especie="ave"))
        self.assertEqual(self.sql("SELECT nombre, especie FROM mascotas WHERE id=1"), [("Lunita", "perro")])
        self.ver("/mascotas/3/editar", 404)  # mascota de otra persona
        self.enviar("/mascotas/3/retirar", 404)
        self.assertIn("tiene una reserva vigente", self.enviar("/mascotas/1/retirar"))
        self.assertIn("Retiraste a Milo", self.enviar("/mascotas/2/retirar"))
        self.assertNotIn("Milo", self.ver("/mascotas"))
        self.assertIn("Milo", self.ver("/reservas"))  # conserva el historial
        self.assertIn("Elige la mascota", self.enviar("/contratar/1", mascota=2, servicio="paseo", desde=dia(30),
                                                      hasta=dia(31), paso="revisar"))
        self.enviar("/demo/cuidador")
        self.assertIn("Medicamento a las 21:00.", self.ver("/reservas"))
        self.ver("/mascotas/1/editar", 403)

    def test_reservas_por_grupo(self):
        self.enviar("/demo/dueno")
        html = self.ver("/reservas")
        for texto in ("Todas (4)", "Vigentes (1)", "Por evaluar (1)", "Cerradas (2)"):
            self.assertIn(texto, html)
        self.assertEqual(self.ver("/reservas?ver=por-evaluar").count('<article class="reserva"'), 1)
        self.assertEqual(self.ver("/reservas?ver=otro").count('<article class="reserva"'), 4)
        self.enviar("/demo/cuidador")
        self.assertIn("Por responder (1)", self.ver("/reservas"))
        self.sql("UPDATE reservas SET estado='rechazada' WHERE estado='pendiente'")
        self.assertIn("No tienes reservas en este grupo", self.ver("/reservas?ver=por-responder"))

    def test_contratar_de_nuevo_y_buscar_reemplazo(self):
        self.enviar("/demo/dueno")
        ruta = "/contratar/1?mascota=1&servicio=alojamiento"
        self.assertIn(ruta.replace("&", "&amp;"), self.ver("/reservas"))
        html = self.ver(ruta)
        self.assertRegex(html, r'value="1" selected')
        self.assertRegex(html, r'value="alojamiento" checked')
        self.solicitar()
        self.sql("UPDATE reservas SET estado='rechazada' WHERE desde=?", dia(30))
        self.assertIn(f"/cuidadores?especie=perro&amp;servicio=alojamiento&amp;desde={dia(30)}&amp;hasta={dia(33)}&amp;sin=1",
                      self.ver("/reservas"))
        html = self.ver(f"/cuidadores?especie=perro&servicio=alojamiento&desde={dia(30)}&hasta={dia(33)}&sin=1")
        self.assertIn("No se muestra a Camila Rojas", html)
        self.assertNotIn("Camila Rojas</a>", html)
        self.assertIn("6 cuidadores encontrados", self.ver("/cuidadores?sin=x"))

    def test_contratar_de_nuevo_con_mascota_retirada(self):
        self.enviar("/demo/dueno")
        self.enviar("/mascotas/2/retirar")
        html = self.ver("/contratar/4?mascota=2&servicio=alojamiento")
        self.assertIn("Milo: ya no está en tus mascotas. Elige otra.", html)
        self.assertNotRegex(html, r'value="1" selected')
        self.assertRegex(self.ver("/contratar/4"), r'value="1" selected')  # única opción, sin pedir otra
        self.assertNotIn("Toby", self.ver("/contratar/4?mascota=3"))  # no revela mascotas ajenas

    def test_cuidados_solo_en_reservas_vigentes(self):
        self.enviar("/demo/cuidador")
        self.assertIn("Cuidados:", self.ver("/reservas?ver=aceptadas"))
        self.assertNotIn("Cuidados:", self.ver("/reservas?ver=cerradas"))

    def test_responder_conserva_el_grupo(self):
        self.enviar("/demo/cuidador")
        rid = self.sql("SELECT id FROM reservas WHERE estado='pendiente'")[0][0]
        html = self.enviar(f"/reservas/{rid}/aceptar", ver="por-responder")
        self.assertIn("Aceptaste la solicitud", html)
        self.assertIn("No tienes reservas en este grupo", html)

    def test_no_evalua_reservas_ajenas(self):
        self.enviar("/demo/dueno")
        ajena = self.sql("SELECT id FROM reservas WHERE dueno_id<>7 AND estado='finalizada'")[0][0]
        self.enviar(f"/reservas/{ajena}/evaluar", 404, nota=1, comentario="No debería publicarse")

    def test_retirar_y_contratar_a_la_vez(self):
        clientes = []
        for _ in range(2):
            c = self.app.test_client()
            c.get("/")
            with c.session_transaction() as s:
                s["usuario_id"] = 7
                clientes.append((c, s["csrf"]))
        datos = {"mascota": 2, "servicio": "alojamiento", "desde": dia(30), "hasta": dia(33), "total": 54000,
                 "paso": "enviar"}
        for _ in range(8):
            self.sql("DELETE FROM reservas WHERE desde=?", dia(30))
            self.sql("UPDATE mascotas SET activa=1")
            barrera = threading.Barrier(2)

            def enviar(cliente, token, ruta, campos):
                barrera.wait()
                cliente.post(ruta, data={"csrf": token, **campos})

            hilos = [threading.Thread(target=enviar, args=(*clientes[0], "/contratar/1", datos)),
                     threading.Thread(target=enviar, args=(*clientes[1], "/mascotas/2/retirar", {}))]
            for h in hilos:
                h.start()
            for h in hilos:
                h.join()
            solicitudes = self.sql("SELECT COUNT(*) FROM reservas WHERE desde=?", dia(30))[0][0]
            activa = self.sql("SELECT activa FROM mascotas WHERE id=2")[0][0]
            self.assertEqual(solicitudes, activa)  # o se contrató, o se retiró; nunca ambas

    def test_actualiza_una_base_anterior(self):
        antes = self.sql("SELECT id, nombre, cuidados FROM mascotas")
        self.sql("DROP TABLE cuidador_apoyos")
        self.sql("ALTER TABLE mascotas DROP COLUMN activa")
        for _ in range(2):  # repetir la actualización no cambia nada
            create_app({"DATABASE": self.app.config["DATABASE"], "SECRET_KEY": "solo-pruebas"})
        self.assertEqual(self.sql("SELECT id, nombre, cuidados FROM mascotas WHERE activa=1"), antes)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cuidador_apoyos")[0][0], 7)

    def test_diseno_muestra_los_diagramas(self):
        self.assertIn('href="/diseno"', self.ver("/"))
        archivos = re.findall(r'src="(/static/diagramas/[^"]+)"', self.ver("/diseno"))
        self.assertEqual(len(archivos), 4)
        for ruta in archivos:
            with self.c.get(ruta) as r:
                self.assertEqual(r.status_code, 200, ruta)


if __name__ == "__main__":
    unittest.main()
