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

## Estructura

| Archivo | Contenido |
| --- | --- |
| `app.py` | Rutas, validaciones y reglas de negocio |
| `db.py` | Esquema de la base de datos y datos de demostración |
| `especificaciones.py` | Requisitos y su relación con las pantallas |
| `templates/`, `static/` | Pantallas HTML, estilos y logo |
| `tests/` | Pruebas automatizadas |
| `docs/` | Diagramas y capturas del informe |

## Pruebas

```powershell
python -m unittest discover -s tests
```

## Límites del prototipo

No procesa pagos, no envía correos y no verifica la identidad de los cuidadores. El acceso de
demostración sin contraseña debe quitarse antes de cualquier uso real.
