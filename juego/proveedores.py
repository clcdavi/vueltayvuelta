"""Anuncios y cobros SIMULADOS. Es lo único que hay que cambiar para usar reales.

Anuncios: `terminado` decide si el anuncio se vio entero. Con una red real,
debe consultar la confirmación que esa red manda de servidor a servidor.
La parte visible está en `static/js/anuncio.js`.

Cobros: `cobrar` aprueba siempre y no mueve plata. Con un medio de pago real,
el producto se entrega recién cuando ese medio confirma el pago.
"""
from . import config as c

SIMULADO = True


def terminado(boleto, ahora):
    # Medio segundo de tolerancia: el reloj del teléfono y el del servidor difieren.
    return ahora - boleto["desde"] >= c.ANUNCIO_SEGUNDOS - 0.5


def cobrar(producto, monto):
    return {"aprobado": True, "simulado": SIMULADO}
