"""Anuncios con premio y tienda. Reglas puras sobre el estado.

Nada de lo que se compra da XP ni cargas: no mueve el ranking.
"""
import secrets

from . import config as c
from . import proveedores
from .logica import JugadaInvalida, con_pase


# ---------- anuncios ----------

def _revisar(estado, motivo):
    t = estado["tienda"]
    if not isinstance(motivo, str) or motivo not in c.ANUNCIOS_POR_DIA:
        raise JugadaInvalida("formato", "Ese anuncio no existe.")
    if t["vistos"][motivo] >= c.ANUNCIOS_POR_DIA[motivo]:
        raise JugadaInvalida("anuncio", "Por hoy no hay más. Volvé mañana.")
    if motivo == "llenar" and estado["cargas"] >= c.HELADERA_MAX:
        raise JugadaInvalida("anuncio", "La heladera ya está llena.")
    if motivo == "duplicar" and not t["duplicable"]:
        raise JugadaInvalida("anuncio", "No hay premio para duplicar.")


def pedir_anuncio(estado, motivo, ahora):
    _revisar(estado, motivo)
    t = estado["tienda"]
    t["boleto"] = {"id": secrets.token_hex(8), "motivo": motivo, "desde": ahora}
    return {"boleto": t["boleto"]["id"], "motivo": motivo,
            "segundos": 0 if t["sin_anuncios"] else c.ANUNCIO_SEGUNDOS}


def cobrar_anuncio(estado, boleto_id, ahora):
    """Entrega el premio una sola vez, si el anuncio se vio entero."""
    t = estado["tienda"]
    b = t["boleto"]
    if b is None or b["id"] != boleto_id:
        raise JugadaInvalida("anuncio", "Ese anuncio ya no vale.")
    if not t["sin_anuncios"] and not proveedores.terminado(b, ahora):
        raise JugadaInvalida("anuncio", "Faltó ver el anuncio entero.")
    _revisar(estado, b["motivo"])
    t["boleto"] = None
    t["vistos"][b["motivo"]] += 1
    monedas = 0
    if b["motivo"] == "llenar":
        estado["cargas"], estado["cargas_desde"] = c.HELADERA_MAX, ahora
    else:
        monedas, t["duplicable"] = t["duplicable"], 0
        estado["monedas"] += monedas                 # solo monedas: la XP no se duplica
    return {"motivo": b["motivo"], "monedas": monedas, "visto": not t["sin_anuncios"]}


# ---------- tienda ----------

def comprar(estado, producto, ahora):
    if not isinstance(producto, str) or producto not in c.PRODUCTOS:
        raise JugadaInvalida("tienda", "Ese producto no existe.")
    nombre, precio, _, adornos = c.PRODUCTOS[producto]
    t = estado["tienda"]
    if producto == "pase":
        if con_pase(estado, ahora):
            raise JugadaInvalida("tienda", "Tu pase sigue activo.")
    elif producto == "sin_anuncios":
        if t["sin_anuncios"]:
            raise JugadaInvalida("tienda", "Ya lo tenés.")
    elif all(a in estado["adornos"] for a in adornos):
        raise JugadaInvalida("tienda", "Ya lo tenés.")

    pago = proveedores.cobrar(producto, precio)
    if not pago["aprobado"]:
        raise JugadaInvalida("tienda", "El pago no pasó. Probá de nuevo.")

    if producto == "pase":
        t["pase_hasta"] = ahora + c.PASE_DIAS * 86400
    elif producto == "sin_anuncios":
        t["sin_anuncios"] = True
    for a in adornos:
        if a not in estado["adornos"]:
            estado["adornos"].append(a)
            estado["puesto"][c.ESPECIALES[a][0]] = a
    return {"producto": producto, "nombre": nombre, "precio": precio, "simulado": pago["simulado"]}
