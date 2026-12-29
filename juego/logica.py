"""Reglas del juego. Funciones puras: sin red, sin base, sin reloj propio.

El estado es un dict serializable a JSON. Cada jugada lo modifica en el lugar
o levanta JugadaInvalida antes de tocar nada.
"""
import math
import unicodedata
from datetime import datetime, timedelta, timezone

from . import config as c


class JugadaInvalida(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


# ---------- ítems ----------

def armar(cadena, nivel):
    return f"{cadena}:{nivel}"


def partir(item):
    cadena, nivel = item.split(":")
    return cadena, int(nivel)


def unidades(nivel):
    """Cargas de heladera que cuesta un ítem de ese nivel."""
    return 2 ** (nivel - 1)


# ---------- experiencia ----------

def xp_para_subir(nivel):
    """XP necesaria para pasar de `nivel` a `nivel + 1`."""
    return round(c.XP_BASE * nivel ** c.XP_EXPONENTE)


def progreso(xp_total):
    """Devuelve (nivel, xp dentro del nivel, xp que pide el nivel)."""
    nivel = 1
    while xp_total >= xp_para_subir(nivel):
        xp_total -= xp_para_subir(nivel)
        nivel += 1
    return nivel, xp_total, xp_para_subir(nivel)


# ---------- estado ----------

def nuevo_estado(ahora, rng):
    tablero = [None] * c.CELDAS
    for celda, item in c.TABLERO_INICIAL.items():
        tablero[celda] = item
    estado = {
        "tablero": tablero,
        "cargas": c.HELADERA_MAX,
        "cargas_desde": ahora,
        "monedas": 0,
        "xp": 0,
        "pedidos": [],
        "proximo_pedido": 1,
    }
    migrar(estado, cadenas_previas=())
    completar_pedidos(estado, rng)
    primero = estado["pedidos"][0]
    primero.update(c.PRIMER_PEDIDO, monedas=2 * c.MONEDAS_POR_UNIDAD, xp=2 * c.XP_POR_UNIDAD)
    for p, cliente in zip(estado["pedidos"][1:], ("tano", "sofi")):
        p["cliente"] = cliente
    poner_al_dia(estado, ahora, rng)
    return estado


def migrar(estado, cadenas_previas=tuple(c.CADENAS)):
    """Completa partidas guardadas antes de la Fase 2.

    Quien ya jugaba conserva las tres cadenas y sus pedidos entregados.
    """
    if "progreso" in estado:
        gratis = [i for i, a in c.ADORNOS.items() if a[3] == 0 and i not in estado["adornos"]]
        if gratis:
            estado["adornos"] += gratis
            if estado["puesto"]["parrilla"] == "azulejo":      # era la inicial
                estado["puesto"]["parrilla"] = c.PUESTO_INICIAL["parrilla"]
        return
    entregados = max(0, estado["proximo_pedido"] - 1 - len(estado["pedidos"]))
    estado["cadenas_previas"] = list(cadenas_previas)
    estado["progreso"] = {"fusiones": 0, "pedidos": entregados, "racha": 0}
    estado["descubiertos"] = sorted({i for i in estado["tablero"] if i})
    estado["logros_cobrados"] = []
    estado["racha"] = {"dias": 0, "ultimo": None}
    estado["misiones"] = {"dia": None, "lista": []}
    estado["adornos"] = [i for i, a in c.ADORNOS.items() if a[3] == 0]
    estado["puesto"] = dict(c.PUESTO_INICIAL)


def poner_al_dia(estado, ahora, rng):
    """Va antes de cada jugada: migra, recarga y renueva las misiones."""
    migrar(estado)
    recargar(estado, ahora)
    hoy = dia(ahora)
    t = estado.setdefault("tienda", {"sin_anuncios": False, "pase_hasta": 0, "dia": None})
    if t["dia"] != hoy:
        t.update(dia=hoy, vistos={k: 0 for k in c.ANUNCIOS_POR_DIA}, duplicable=0, boleto=None)
    if estado["misiones"]["dia"] != hoy:
        estado["misiones"] = {"dia": hoy, "lista": crear_misiones(estado, rng)}


def dia(ahora):
    huso = timezone(timedelta(hours=c.HUSO_HORAS))
    return datetime.fromtimestamp(ahora, huso).date().isoformat()


def semana(ahora):
    """Lunes de la semana en curso, hora argentina."""
    hoy = datetime.fromisoformat(dia(ahora))
    return (hoy - timedelta(days=hoy.weekday())).date().isoformat()


def fin_de_semana(ahora):
    """Segundos hasta el próximo lunes a las 0."""
    lunes = datetime.fromisoformat(semana(ahora)) + timedelta(days=7)
    huso = timezone(timedelta(hours=c.HUSO_HORAS))
    return lunes.replace(tzinfo=huso).timestamp() - ahora


def controlar_ritmo(estado, ahora):
    """Frena programas que juegan más rápido que una persona."""
    desde, cuantas = estado.get("ritmo", [ahora, 0])
    if not 0 <= ahora - desde < c.RITMO_VENTANA:
        desde, cuantas = ahora, 0
    if cuantas >= c.RITMO_MAX:
        raise JugadaInvalida("ritmo", "Demasiado rápido. Esperá unos segundos.")
    estado["ritmo"] = [desde, cuantas + 1]


def nivel_de(estado):
    return progreso(estado["xp"])[0]


def cadenas_activas(estado):
    nivel = nivel_de(estado)
    return [x for x in c.CADENAS
            if c.NIVEL_CADENA[x] <= nivel or x in estado["cadenas_previas"]]


def con_pase(estado, ahora):
    return estado["tienda"]["pase_hasta"] > ahora


def premiar(estado, monedas, xp=0):
    """Suma el premio y dice si subió de nivel."""
    antes = nivel_de(estado)
    estado["monedas"] += monedas
    estado["xp"] += xp
    return nivel_de(estado) > antes


def recargar(estado, ahora):
    """Suma las cargas ganadas desde la última cuenta."""
    if estado["cargas"] >= c.HELADERA_MAX:
        estado["cargas_desde"] = ahora
        return
    pasado = max(0, ahora - estado["cargas_desde"])
    ganadas = int(pasado // c.HELADERA_SEGUNDOS)
    estado["cargas"] = min(c.HELADERA_MAX, estado["cargas"] + ganadas)
    if estado["cargas"] >= c.HELADERA_MAX:
        estado["cargas_desde"] = ahora
    else:
        estado["cargas_desde"] += ganadas * c.HELADERA_SEGUNDOS


# ---------- jugadas ----------

def _celda(valor):
    if type(valor) is not int or not 0 <= valor < c.CELDAS:
        raise JugadaInvalida("celda", "Esa celda no existe.")
    return valor


def generar(estado, ahora, rng):
    recargar(estado, ahora)
    if estado["cargas"] < 1:
        raise JugadaInvalida("sin_cargas", "Heladera vacía. Esperá unos segundos.")
    libres = [i for i, item in enumerate(estado["tablero"]) if item is None]
    if not libres:
        raise JugadaInvalida("tablero_lleno", "Parrilla llena. Juntá iguales o entregá.")
    celda = rng.choice(libres)
    cadena = rng.choice(cadenas_activas(estado))
    item = armar(cadena, 2 if rng.random() < c.PROB_NIVEL_2 else 1)
    estado["tablero"][celda] = item
    estado["cargas"] -= 1
    descubrir(estado, item)
    anotar(estado, "sacar")
    return {"celda": celda, "item": item}


def mover(estado, desde, hasta, item_desde, item_hasta):
    """Mueve, intercambia o fusiona.

    El cliente manda qué cree que hay en cada celda. Si no coincide con el
    servidor, la jugada se rechaza y el cliente se resincroniza.
    """
    desde, hasta = _celda(desde), _celda(hasta)
    tablero = estado["tablero"]
    if desde == hasta or tablero[desde] is None:
        raise JugadaInvalida("movimiento", "Movimiento inválido.")
    if tablero[desde] != item_desde or tablero[hasta] != item_hasta:
        raise JugadaInvalida("desincronizado", "El tablero cambió. Ya lo actualizamos.")
    origen, destino = tablero[desde], tablero[hasta]
    if origen == destino:
        cadena, nivel = partir(origen)
        if nivel < c.NIVEL_MAX_ITEM:
            tablero[desde] = None
            tablero[hasta] = armar(cadena, nivel + 1)
            estado["progreso"]["fusiones"] += 1
            descubrir(estado, tablero[hasta])
            anotar(estado, "fusionar", cadena=cadena)
            anotar(estado, "crear", nivel=nivel + 1)
            return {"tipo": "fusion", "item": tablero[hasta]}
    tablero[desde], tablero[hasta] = destino, origen
    return {"tipo": "movimiento" if destino is None else "intercambio"}


# ---------- pedidos ----------

def nivel_max_pedido(nivel_jugador):
    return min(c.NIVEL_MAX_ITEM, 2 + nivel_jugador // 2)


def crear_pedido(numero, nivel_jugador, rng, clientes_ocupados=(), activas=tuple(c.CADENAS)):
    tope = nivel_max_pedido(nivel_jugador)
    cantidad = 1 if nivel_jugador == 1 else rng.choice([1, 2, 2])
    cadenas = rng.sample(list(activas), min(cantidad, len(activas)))
    items = [armar(cadena, rng.randint(max(1, tope - 2), tope)) for cadena in cadenas]
    total = sum(unidades(partir(i)[1]) for i in items)
    libres = [x for x in c.CLIENTES if x not in clientes_ocupados]
    return {
        "id": numero,
        "cliente": rng.choice(libres or c.CLIENTES),
        "items": items,
        "monedas": total * c.MONEDAS_POR_UNIDAD,
        "xp": total * c.XP_POR_UNIDAD,
    }


def completar_pedidos(estado, rng):
    nivel = progreso(estado["xp"])[0]
    while len(estado["pedidos"]) < c.PEDIDOS_ACTIVOS:
        ocupados = [p["cliente"] for p in estado["pedidos"]]
        estado["pedidos"].append(
            crear_pedido(estado["proximo_pedido"], nivel, rng, ocupados, cadenas_activas(estado)))
        estado["proximo_pedido"] += 1


def entregar(estado, pedido_id, rng):
    lugar = next((i for i, p in enumerate(estado["pedidos"])
                  if type(pedido_id) is int and p["id"] == pedido_id), None)
    if lugar is None:
        raise JugadaInvalida("pedido", "Ese pedido ya no está.")
    pedido = estado["pedidos"][lugar]
    celdas = []
    for item in pedido["items"]:
        celda = next((i for i, x in enumerate(estado["tablero"])
                      if x == item and i not in celdas), None)
        if celda is None:
            raise JugadaInvalida("faltan_items", "Todavía faltan cosas para ese pedido.")
        celdas.append(celda)

    for celda in celdas:
        estado["tablero"][celda] = None
    estado["progreso"]["pedidos"] += 1
    anotar(estado, "entregar")
    anotar(estado, "monedas", pedido["monedas"])
    subio = premiar(estado, pedido["monedas"], pedido["xp"])
    # El pedido nuevo ocupa el mismo lugar en pantalla.
    estado["pedidos"].pop(lugar)
    completar_pedidos(estado, rng)
    estado["pedidos"].insert(lugar, estado["pedidos"].pop())
    return {
        "celdas": celdas,
        "monedas": pedido["monedas"],
        "xp": pedido["xp"],
        "subio_nivel": subio,
    }


# ---------- misiones ----------

def crear_misiones(estado, rng):
    n = nivel_de(estado)
    cadena = rng.choice(cadenas_activas(estado))
    posibles = [
        {"tipo": "fusionar", "meta": 20 + 4 * min(n, 15)},
        {"tipo": "fusionar", "meta": 10 + 2 * min(n, 15), "cadena": cadena},
        {"tipo": "entregar", "meta": 4 + min(n, 12) // 2},
        {"tipo": "sacar", "meta": 30 + 5 * min(n, 10)},
        {"tipo": "crear", "meta": 2, "nivel": min(7, 3 + n // 3)},
        {"tipo": "monedas", "meta": 50 + 30 * min(n, 20)},
    ]
    return [{**m, "id": i, "valor": 0, "cobrada": False,
             "monedas": 30 + 10 * n, "xp": 10 + 5 * n}
            for i, m in enumerate(rng.sample(posibles, c.MISIONES_POR_DIA))]


def anotar(estado, tipo, cantidad=1, cadena=None, nivel=None):
    """Avanza las misiones de hoy que cuenten esta jugada."""
    for m in estado["misiones"]["lista"]:
        if m["tipo"] != tipo or m.get("cadena", cadena) != cadena:
            continue
        if m.get("nivel", nivel) != nivel:
            continue
        m["valor"] = min(m["meta"], m["valor"] + cantidad)


def cobrar_mision(estado, dia_mision, mision_id):
    hoy = estado["misiones"]
    m = next((m for m in hoy["lista"] if type(mision_id) is int and m["id"] == mision_id), None)
    if m is None or dia_mision != hoy["dia"]:
        raise JugadaInvalida("mision", "Esa misión ya venció. Hay nuevas.")
    if m["cobrada"] or m["valor"] < m["meta"]:
        raise JugadaInvalida("mision", "Esa misión no se puede cobrar.")
    m["cobrada"] = True
    estado["tienda"]["duplicable"] = m["monedas"]
    return {"tipo": m["tipo"], "monedas": m["monedas"], "xp": m["xp"],
            "subio_nivel": premiar(estado, m["monedas"], m["xp"])}


# ---------- racha ----------

def ver_racha(estado, ahora):
    """Días seguidos vigentes y premio de hoy."""
    r = estado["racha"]
    cobrada = r["ultimo"] == dia(ahora)
    vigente = cobrada or r["ultimo"] == dia(ahora - 86400)
    dias = r["dias"] if vigente else 0
    lugar = (dias - 1 if cobrada else dias) % len(c.PREMIOS_RACHA)
    return {"dias": dias, "cobrada": cobrada, "lugar": lugar,
            "premio": c.PREMIOS_RACHA[lugar] * (c.PASE_MULTIPLICA if con_pase(estado, ahora) else 1)}


def cobrar_racha(estado, ahora):
    r = ver_racha(estado, ahora)
    if r["cobrada"]:
        raise JugadaInvalida("racha", "El premio de hoy ya está cobrado.")
    if estado["racha"]["ultimo"] is not None and estado["racha"]["ultimo"] > dia(ahora):
        raise JugadaInvalida("racha", "Volvé mañana.")
    estado["racha"] = {"dias": r["dias"] + 1, "ultimo": dia(ahora)}
    estado["progreso"]["racha"] = max(estado["progreso"]["racha"], r["dias"] + 1)
    premiar(estado, r["premio"])
    estado["tienda"]["duplicable"] = r["premio"]
    return {"monedas": r["premio"], "dias": r["dias"] + 1}


# ---------- logros ----------

def descubrir(estado, item):
    if item not in estado["descubiertos"]:
        estado["descubiertos"].append(item)


def _medir(estado, que):
    if que in estado["progreso"]:
        return estado["progreso"][que]
    if que == "nivel":
        return nivel_de(estado)
    if que == "descubiertos":
        return len(estado["descubiertos"])
    if que == "adornos":
        return sum(a in c.ADORNOS and c.ADORNOS[a][3] > 0 for a in estado["adornos"])
    niveles = [n for x, n in map(partir, estado["descubiertos"]) if x == que]
    return max(niveles, default=0)


def ver_logros(estado):
    return {i: {"valor": min(meta, _medir(estado, que)),
                "cobrado": i in estado["logros_cobrados"]}
            for i, (_, que, meta, _) in c.LOGROS.items()}


def cobrar_logro(estado, logro_id):
    if not isinstance(logro_id, str) or logro_id not in c.LOGROS:
        raise JugadaInvalida("logro", "Ese logro no existe.")
    _, que, meta, monedas = c.LOGROS[logro_id]
    if logro_id in estado["logros_cobrados"] or _medir(estado, que) < meta:
        raise JugadaInvalida("logro", "Ese logro no se puede cobrar.")
    estado["logros_cobrados"].append(logro_id)
    premiar(estado, monedas)
    estado["tienda"]["duplicable"] = monedas
    return {"monedas": monedas}


# ---------- adornos ----------

def usar_adorno(estado, adorno_id):
    """Pone un adorno. Si falta comprarlo, lo compra."""
    if isinstance(adorno_id, str) and adorno_id in c.ESPECIALES:
        if adorno_id not in estado["adornos"]:
            raise JugadaInvalida("adorno", "Ese adorno está en la tienda.")
        estado["puesto"][c.ESPECIALES[adorno_id][0]] = adorno_id
        return {"comprado": False, "adorno": adorno_id, "precio": 0}
    if not isinstance(adorno_id, str) or adorno_id not in c.ADORNOS:
        raise JugadaInvalida("adorno", "Ese adorno no existe.")
    tipo, _, nivel, precio = c.ADORNOS[adorno_id]
    comprado = adorno_id not in estado["adornos"]
    if comprado:
        if nivel_de(estado) < nivel:
            raise JugadaInvalida("adorno", f"Se habilita en nivel {nivel}.")
        if estado["monedas"] < precio:
            raise JugadaInvalida("adorno", f"Te faltan ${precio - estado['monedas']}.")
        estado["monedas"] -= precio
        estado["adornos"].append(adorno_id)
    estado["puesto"][tipo] = adorno_id
    return {"comprado": comprado, "adorno": adorno_id, "precio": precio}


# ---------- vista ----------

def vista(estado, ahora):
    """Lo que recibe el navegador."""
    recargar(estado, ahora)
    nivel, xp, xp_meta = progreso(estado["xp"])
    falta = 0
    if estado["cargas"] < c.HELADERA_MAX:
        falta = max(0, c.HELADERA_SEGUNDOS - (ahora - estado["cargas_desde"]))
    return {
        "tablero": estado["tablero"],
        "cargas": estado["cargas"],
        "proxima_carga": round(falta, 2),
        "monedas": estado["monedas"],
        "nivel": nivel,
        "xp": xp,
        "xp_meta": xp_meta,
        "pedidos": estado["pedidos"],
        "misiones": estado["misiones"],
        "racha": ver_racha(estado, ahora),
        "logros": ver_logros(estado),
        "adornos": estado["adornos"],
        "puesto": estado["puesto"],
        "tienda": {
            "sin_anuncios": estado["tienda"]["sin_anuncios"],
            "pase_dias": max(0, math.ceil((estado["tienda"]["pase_hasta"] - ahora) / 86400)),
            "duplicable": estado["tienda"]["duplicable"],
            "quedan": {k: tope - estado["tienda"]["vistos"][k]
                       for k, tope in c.ANUNCIOS_POR_DIA.items()},
        },
    }


def _ofensivo(apodo):
    """Compara palabra por palabra, sin tildes ni números disfrazados de letras."""
    plano = unicodedata.normalize("NFKD", apodo.lower())
    plano = "".join(x for x in plano if not unicodedata.combining(x))
    plano = plano.translate(str.maketrans("0134578", "oieastb"))
    palabras = "".join(x if x.isalnum() else " " for x in plano).split()
    return bool(c.APODOS_PROHIBIDOS & {*palabras, "".join(palabras)})


def limpiar_apodo(texto):
    if not isinstance(texto, str):
        raise JugadaInvalida("apodo", "Escribí un apodo.")
    apodo = " ".join(texto.split())
    if not c.APODO_MIN <= len(apodo) <= c.APODO_MAX:
        raise JugadaInvalida("apodo", f"Usá entre {c.APODO_MIN} y {c.APODO_MAX} letras.")
    if not all(x.isalnum() or x in " -_." for x in apodo):
        raise JugadaInvalida("apodo", "Usá solo letras, números y espacios.")
    if _ofensivo(apodo):
        raise JugadaInvalida("apodo", "Ese apodo no se puede usar. Probá con otro.")
    return apodo
