"""Números y catálogo del juego. Ajustar balance acá."""

NOMBRE = "Vuelta y Vuelta"      # único lugar donde se escribe el nombre

COLUMNAS = 6
FILAS = 7
CELDAS = COLUMNAS * FILAS

NIVEL_MAX_ITEM = 8
CADENAS = {
    "carnes": [
        "Salchicha", "Chorizo", "Morcilla", "Choripán",
        "Bife", "Vacío", "Tira de asado", "Parrillada completa",
    ],
    "panaderia": [
        "Harina", "Bollo", "Pan", "Medialuna",
        "Bola de fraile", "Alfajor", "Pastafrola", "Torta rogel",
    ],
    "mate": [
        "Hoja de yerba", "Yerba", "Bombilla", "Mate",
        "Pava", "Termo", "Canasta matera", "Mate imperial",
    ],
}

HELADERA_MAX = 100
HELADERA_SEGUNDOS = 6          # una carga cada 6 s
PROB_NIVEL_2 = 0.12            # la heladera a veces saca un nivel 2

PEDIDOS_ACTIVOS = 3
MONEDAS_POR_UNIDAD = 5         # unidad = una carga de heladera
XP_POR_UNIDAD = 4
XP_BASE = 50
XP_EXPONENTE = 1.5

CLIENTES = ["rosa", "tano", "nico", "marta", "sofi", "julio"]
APODOS = ["Cacho", "Tito", "Beto", "Coca", "Pocha", "Chola", "Quique", "Nelly"]
APODO_MIN = 3
APODO_MAX = 16

TABLERO_INICIAL = {
    14: "carnes:1", 16: "carnes:1",
    20: "carnes:1", 21: "carnes:1",
    25: "carnes:1", 28: "carnes:1",
}
# El primer pedido enseña a juntar: pide lo que sale de dos salchichas.
PRIMER_PEDIDO = {"cliente": "rosa", "items": ["carnes:2"]}

# ---------- progresión ----------

NIVEL_CADENA = {"carnes": 1, "panaderia": 2, "mate": 4}

HUSO_HORAS = -3                # el día cambia a medianoche argentina

# Premio en monedas por día seguido. Tras el séptimo vuelve a empezar.
PREMIOS_RACHA = [20, 30, 40, 50, 60, 80, 150]

MISIONES_POR_DIA = 3

# id: (nombre, qué se cuenta, meta, monedas)
LOGROS = {
    "fusion_1": ("Primer fuego", "fusiones", 1, 10),
    "fusion_100": ("Mano de asador", "fusiones", 100, 80),
    "fusion_1000": ("Dueño de las brasas", "fusiones", 1000, 500),
    "pedido_1": ("Primer cliente", "pedidos", 1, 10),
    "pedido_50": ("Casa llena", "pedidos", 50, 150),
    "pedido_500": ("Toda la cuadra", "pedidos", 500, 1000),
    "nivel_5": ("Vecino conocido", "nivel", 5, 100),
    "nivel_10": ("Clásico del barrio", "nivel", 10, 400),
    "nivel_20": ("Leyenda porteña", "nivel", 20, 1500),
    "racha_3": ("Tres al hilo", "racha", 3, 50),
    "racha_7": ("Semana completa", "racha", 7, 200),
    "racha_30": ("No falta nunca", "racha", 30, 1000),
    "carnes_8": ("Maestro parrillero", "carnes", 8, 600),
    "panaderia_8": ("Maestro panadero", "panaderia", 8, 600),
    "mate_8": ("Cebador de ley", "mate", 8, 600),
    "album_24": ("Carta completa", "descubiertos", 24, 1000),
    "adornos_3": ("Buen gusto", "adornos", 3, 100),
}

# id: (tipo, nombre, nivel que lo habilita, precio). Solo estética.
ADORNOS = {
    "brasas": ("parrilla", "Parrilla", 1, 0),
    "azulejo": ("parrilla", "Azulejo", 1, 0),
    "hierro": ("parrilla", "Hierro", 3, 150),
    "madera": ("parrilla", "Tabla de asado", 5, 500),
    "damero": ("parrilla", "Damero", 8, 1500),
    "cobre": ("parrilla", "Cobre", 12, 4000),
    "esmalte": ("pared", "Esmalte azul", 1, 0),
    "bodegon": ("pared", "Bodegón verde", 2, 50),
    "ladrillo": ("pared", "Ladrillo", 4, 250),
    "noche": ("pared", "Noche de quincho", 7, 900),
    "cancha": ("pared", "Canchita", 10, 2500),
    "sin": ("guirnalda", "Sin guirnalda", 1, 0),
    "banderines": ("guirnalda", "Banderines", 3, 120),
    "luces": ("guirnalda", "Lamparitas", 6, 600),
    "faroles": ("guirnalda", "Farolitos", 9, 1800),
}
PUESTO_INICIAL = {"parrilla": "brasas", "pared": "esmalte", "guirnalda": "sin"}

# ---------- anuncios y tienda ----------

# Mismo tope diario para todos, paguen o no: nadie compra ventaja.
ANUNCIO_SEGUNDOS = 5
ANUNCIOS_POR_DIA = {"llenar": 3, "duplicar": 5}

# Decoración que no se compra con monedas. id: (tipo, nombre)
ESPECIALES = {
    "celeste": ("parrilla", "Celeste y blanca"),
    "fileteado": ("pared", "Fileteado"),
    "camisetas": ("guirnalda", "Camisetas"),
    "dorada": ("parrilla", "Dorada"),
    "empedrado": ("pared", "Empedrado"),
}
PASE_DIAS = 30
PASE_MULTIPLICA = 2            # premio diario en monedas; nunca XP

# id: (nombre, precio en pesos, qué da, adornos que entrega)
PRODUCTOS = {
    "sin_anuncios": ("Quitar anuncios", 4999, "Cobrás los premios de anuncios sin mirarlos. Mismo tope diario.", []),
    "pase": ("Pase del mes", 3999, "30 días con premio diario doble. Las dos decoraciones quedan tuyas. No se renueva solo.",
             ["dorada", "empedrado"]),
    "skin_celeste": ("Celeste y blanca", 1999, "Para tu parrilla.", ["celeste"]),
    "skin_fileteado": ("Fileteado", 1999, "Para tu pared.", ["fileteado"]),
    "skin_camisetas": ("Camisetas", 1999, "Guirnalda para tu toldo.", ["camisetas"]),
}

# ---------- ranking ----------

LIGAS = ["Bronce", "Plata", "Oro", "Maestro"]
GRUPO_LIGA = 30
MOVIMIENTOS_LIGA = 5           # con el grupo completo: suben 5, bajan 5
FILAS_RANKING = 50
AMIGOS_MAX = 100
LETRAS_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # sin I, L, O, 0, 1
LARGO_CODIGO = 6

# Anti-trampa: más jugadas que estas por ventana no las hace una persona.
RITMO_VENTANA = 10
RITMO_MAX = 150
INVITADOS_POR_HORA = 60         # partidas nuevas por conexión (los celulares comparten IP)

APODOS_PROHIBIDOS = {
    "puto", "puta", "putos", "putas", "mierda", "concha", "conchuda", "conchudo",
    "pija", "pijas", "verga", "poronga", "forro", "forra", "trolo", "trola",
    "negrodemierda", "hijodeputa", "hdp", "culo", "orto", "garcha", "nazi", "hitler",
    "violador", "pedofilo", "admin", "administrador", "moderador", "soporte",
}
