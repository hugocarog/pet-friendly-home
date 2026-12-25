"""Especificaciones del sistema y pantalla donde se evidencia cada una.

Es la única fuente de la matriz de trazabilidad: la usa la página
/especificaciones y las etiquetas del «modo especificaciones».
"""

# código: (especificación, pantalla, elemento de interfaz, endpoint para abrirla)
REQUISITOS = {
    "RF-01": ("Buscar cuidadores por comuna, tipo de mascota, servicio, apoyo y fechas.",
              "Buscar cuidadores", "Formulario de filtros con listas desplegables y calendario", "buscar"),
    "RF-02": ("Comparar resultados por precio y evaluación.",
              "Buscar cuidadores", "Tarjetas con tarifa, promedio y selector de orden", "buscar"),
    "RF-03": ("Consultar el perfil, las tarifas y las evaluaciones de un cuidador.",
              "Perfil del cuidador", "Ficha con tabla de tarifas y lista de opiniones", "buscar"),
    "RF-04": ("Registrarse e iniciar sesión como dueño o como cuidador.",
              "Crear cuenta / Ingresar", "Formulario con selección de perfil y campos obligatorios", "registro"),
    "RF-05": ("Registrar, editar y retirar las mascotas del dueño.",
              "Mis mascotas", "Lista con «Editar» y «Retirar», y formulario de ingreso", "mascotas"),
    "RF-06": ("Solicitar la contratación de un servicio y conocer su costo total.",
              "Contratar", "Formulario de contratación; el total se muestra en «Confirmar solicitud»", "buscar"),
    "RF-07": ("Confirmar los datos antes de enviar la solicitud.",
              "Confirmar solicitud", "Resumen con opciones «Enviar solicitud» y «Corregir datos»", "buscar"),
    "RF-08": ("Permitir al cuidador aceptar, rechazar y finalizar servicios.",
              "Solicitudes recibidas", "Botones de acción según el estado de la reserva", "reservas"),
    "RF-09": ("Seguir el estado de una reserva y cancelarla.",
              "Mis reservas", "Grupos por estado, próximo paso y botón «Cancelar»", "reservas"),
    "RF-10": ("Evaluar al cuidador de 1 a 5, una sola vez y con el servicio finalizado.",
              "Evaluar cuidador", "Selector de estrellas y comentario", "reservas"),
    "RF-11": ("Administrar la descripción, las mascotas aceptadas y las tarifas del cuidador.",
              "Mi perfil de cuidador", "Formulario de perfil con tarifa por servicio", "perfil"),
    "RF-12": ("Ofrecer ayuda en línea.",
              "Ayuda", "Preguntas frecuentes enlazadas desde todas las pantallas", "ayuda"),
    "RF-13": ("Publicar los apoyos que ofrece el cuidador y buscar según ellos.",
              "Mi perfil / Buscar / Perfil", "Casillas de apoyos, filtro «Apoyo que necesitas» y lista en el perfil",
              "buscar"),
    "RF-14": ("Repetir una contratación o buscar un reemplazo sin volver a ingresar los datos.",
              "Mis reservas", "Botones «Contratar de nuevo» y «Buscar otro cuidador»", "reservas"),
    "RNF-01": ("Adaptarse a computador y teléfono.",
               "Todas", "Una sola columna en pantallas angostas y controles de al menos 44 píxeles", "inicio"),
    "RNF-02": ("Ser accesible: etiquetas visibles, uso con teclado y contraste suficiente.",
               "Todas", "Etiquetas asociadas, foco visible y enlace para saltar al contenido", "inicio"),
    "RNF-03": ("Proteger las cuentas y restringir las acciones según el perfil.",
               "Todas", "Menú distinto por perfil y sesión obligatoria para contratar", "ingresar"),
    "RNF-04": ("Informar resultados y errores con mensajes claros.",
               "Todas", "Avisos de resultado, resumen de errores con enlaces y mensaje junto a cada campo", "registro"),
    "RNF-05": ("Adaptar la visualización a las preferencias del usuario.",
               "Accesibilidad", "Opciones de tamaño de texto, contraste y espaciado", "accesibilidad"),
}
