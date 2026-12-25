# Pet Friendly Home

Prototipo web para buscar, contratar y evaluar cuidadores de mascotas. Desarrollado para el
Taller de Diseño de Sistemas (ISI601), AIEP.

Usa Python con Flask, plantillas HTML (Jinja), CSS y una base de datos SQLite.

## Ejecutar

Requiere Python 3.10 o superior. Desde esta carpeta, en PowerShell:

```powershell
python -m pip install -r requirements.txt
python app.py
```

Abre <http://127.0.0.1:5000>. La primera vez se crea la carpeta `instance/` con la base de datos y
datos ficticios. Para volver al estado inicial, detén el programa y borra `instance/pet_friendly_home.db`.

## Recorrido sugerido

1. En «Especificaciones del prototipo» (pie de página), activa el **modo especificaciones**.
2. Busca un cuidador, abre su perfil y presiona **Contratar**.
3. Elige **Entrar como dueña**, completa el formulario, revisa el total y envía la solicitud.
4. En **Mis reservas**, evalúa el servicio finalizado.
5. Sal e ingresa con **Entrar como cuidadora** para aceptar, rechazar o finalizar servicios.

También puedes ingresar con los correos `dueno1@example.com` o `cuidador1@example.com`. La contraseña
de demostración está en `CLAVE_DEMO`, dentro de `db.py`.

La página «Diseño del sistema» (pie de página) muestra la arquitectura, la base de datos, el flujo de datos
físico y la frontera hombre/máquina.

## Inclusión y ergonomía

- **Accesibilidad** (menú): tamaño de texto, contraste y espaciado. Se guardan en el navegador, sin necesidad de cuenta.
- **Apoyos**: cada cuidador declara los que ofrece y el dueño busca con «Apoyo que necesitas», de a un apoyo por búsqueda.
- **Errores**: registro, perfil, mascotas, búsqueda, contratación y evaluación resumen los errores con enlaces a los
  campos. «Ingresar» muestra un solo aviso, para no revelar si falló el correo o la contraseña.
- **Controles** de al menos 44 píxeles, salvo los enlaces dentro de un texto.
- **Mis mascotas** permite editar y retirar; **Mis reservas** se divide en grupos y permite contratar de nuevo.

Si ya tenías una base de datos de una versión anterior, se actualiza sola al iniciar y conserva tus datos.

## Estructura

| Archivo | Contenido |
| --- | --- |
| `app.py` | Rutas, validaciones y reglas de negocio |
| `db.py` | Esquema de la base de datos y datos de demostración |
| `especificaciones.py` | Requisitos y su relación con las pantallas |
| `templates/`, `static/` | Pantallas HTML, estilos y logo |
| `tests/` | Pruebas automatizadas |
| `docs/` | Diagramas y capturas, con los scripts que los generan (`tecnicos.py` crea los de `static/diagramas/`) |

## Pruebas

```powershell
python -m unittest discover -s tests
```

## Capturas

`docs/capturas/generar.py` recorre el prototipo en Chrome con Playwright y vuelve a crear las capturas.
Usa una base de datos temporal, por lo que no modifica tus datos.

```powershell
python -m pip install playwright
python docs/capturas/generar.py
```

`antes-despues-movil.png` y `22-controles-antes-despues.png` comparan una versión anterior y por eso no se regeneran.

## Medición de accesibilidad

`docs/accesibilidad/medir.py` cuenta los controles menores de 44 píxeles, las pantallas con desborde horizontal y las
fallas que detecta axe-core. Requiere Google Chrome, Playwright y axe-core, que se descarga con npm:

```powershell
npm pack axe-core@4.14.1
tar -xf axe-core-4.14.1.tgz
python docs/accesibilidad/medir.py package/axe.min.js
```

Para medir otra versión, agrega al final la carpeta donde está. Las herramientas automáticas no detectan todas las
barreras: falta probar con un lector de pantalla y con personas con discapacidad.

## Límites del prototipo

No procesa pagos, no envía correos y no verifica la identidad de los cuidadores. El acceso de
demostración sin contraseña debe quitarse antes de cualquier uso real.
