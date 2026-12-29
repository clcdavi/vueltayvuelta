"""Eventos, sesiones y cálculos del panel.

No guarda datos personales: ni IP, ni navegador completo, ni apodo. Del
dispositivo queda solo la familia (iPhone, Android...).
"""
import calendar
import json
import re
import secrets
import statistics
from datetime import date, timedelta

from . import config as c
from . import proveedores
from .logica import JugadaInvalida, dia

TIPOS = {"instalacion", "sesion_inicio", "sesion_fin", "fusion", "pedido", "nivel",
         "mision", "anuncio_ofrecido", "anuncio_visto", "compra", "compartir", "error"}
# Lo demás lo mide el servidor: el navegador no puede inventar pedidos ni compras.
DEL_CLIENTE = {"compartir": ("canal",), "error": ("mensaje", "lugar"),
               "anuncio_ofrecido": ("motivo",)}
MAX_POR_SESION = 50
PAUSA_SESION = 30 * 60          # media hora sin jugar cierra la sesión


# ---------- registro ----------

def registrar(con, user_id, session_id, tipo, datos, ahora):
    assert tipo in TIPOS, tipo
    con.execute("INSERT INTO events (user_id, session_id, tipo, datos, fecha) VALUES (?, ?, ?, ?, ?)",
                (user_id, session_id, tipo, json.dumps(datos, ensure_ascii=False), ahora))


def dispositivo(ua):
    for marca, nombre in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
                          ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux")):
        if marca in ua:
            return nombre
    return "Otro"


def limpiar_origen(texto):
    limpio = re.sub(r"[^a-z0-9._-]", "", texto.lower())[:40] if isinstance(texto, str) else ""
    return limpio or "directo"


def _abierta(con, user_id):
    return con.execute("SELECT * FROM sesiones WHERE cerrada = 0 AND user_id = ?",
                       (user_id,)).fetchone()


def _cerrar(con, s):
    con.execute("UPDATE sesiones SET cerrada = 1 WHERE id = ?", (s["id"],))
    registrar(con, s["user_id"], s["id"], "sesion_fin",
              {"duracion": round(s["vista"] - s["inicio"])}, s["vista"])


def tocar_sesion(con, user_id, ahora, equipo, origen=None, instalada=None):
    """Extiende la sesión abierta o empieza otra. Devuelve su id."""
    s = _abierta(con, user_id)
    if s and ahora - s["vista"] > PAUSA_SESION:
        _cerrar(con, s)
        s = None
    con.execute("INSERT OR IGNORE INTO dias_activos VALUES (?, ?)", (dia(ahora), user_id))
    if s:
        con.execute("UPDATE sesiones SET vista = MAX(vista, ?) WHERE id = ?", (ahora, s["id"]))
        return s["id"]
    sid = secrets.token_hex(8)
    con.execute("INSERT INTO sesiones (id, user_id, inicio, vista) VALUES (?, ?, ?, ?)",
                (sid, user_id, ahora, ahora))
    datos = {"dispositivo": equipo}
    if origen is not None:
        datos.update(origen=origen, instalada=bool(instalada))
    registrar(con, user_id, sid, "sesion_inicio", datos, ahora)
    return sid


def ver_sesion(con, user_id, ahora):
    """Marca que seguía ahí, sin abrir una sesión nueva."""
    con.execute("UPDATE sesiones SET vista = MAX(vista, ?) "
                "WHERE cerrada = 0 AND user_id = ? AND ? - vista <= ?",
                (ahora, user_id, ahora, PAUSA_SESION))


def cerrar_sesiones(con, ahora):
    for s in con.execute("SELECT * FROM sesiones WHERE cerrada = 0 AND vista < ?",
                         (ahora - PAUSA_SESION,)).fetchall():
        _cerrar(con, s)


def subir_nivel(con, user_id, session_id, antes, despues, ahora):
    for n in range(antes + 1, despues + 1):
        registrar(con, user_id, session_id, "nivel", {"nivel": n}, ahora)
    if despues > antes:
        con.execute("UPDATE usuarios SET nivel = ? WHERE id = ?", (despues, user_id))


def _hay_lugar(con, session_id, tipo):
    n = con.execute("SELECT COUNT(*) FROM events WHERE session_id = ? AND tipo = ?",
                    (session_id, tipo)).fetchone()[0]
    return n < MAX_POR_SESION


def registrar_del_cliente(con, user_id, tipo, datos, ahora, equipo):
    if not isinstance(tipo, str) or tipo not in DEL_CLIENTE:
        raise JugadaInvalida("formato", "Evento inválido.")
    datos = datos if isinstance(datos, dict) else {}
    limpio = {k: str(datos.get(k, ""))[:200] for k in DEL_CLIENTE[tipo]}
    sid = tocar_sesion(con, user_id, ahora, equipo)
    if _hay_lugar(con, sid, tipo):
        registrar(con, user_id, sid, tipo, limpio, ahora)


def registrar_error(con, user_id, datos, ahora):
    s = _abierta(con, user_id) if user_id else None
    sid = s["id"] if s else None
    if sid is None or _hay_lugar(con, sid, "error"):
        registrar(con, user_id, sid, "error", datos, ahora)


# ---------- cálculos ----------

DIA_SQL = f"date(fecha, 'unixepoch', '{c.HUSO_HORAS} hours')"


def _dias(ahora, cuantos):
    hoy = date.fromisoformat(dia(ahora))
    return [(hoy - timedelta(days=n)).isoformat() for n in range(cuantos - 1, -1, -1)]


def _inicio(ahora, dias):
    """Medianoche argentina del primer día del período."""
    y, m, d = map(int, _dias(ahora, dias)[0].split("-"))
    return calendar.timegm((y, m, d, 0, 0, 0)) - c.HUSO_HORAS * 3600


def _uno(con, sql, *args):
    return con.execute(sql, args).fetchone()[0]


def _retencion(con, ahora, dias, n):
    """De quienes instalaron n días antes, cuántos jugaron justo ese día.

    Cuenta los días del período ya terminados; hoy queda afuera.
    """
    lista = _dias(ahora, dias)
    f = con.execute(
        """SELECT COUNT(*) AS base, COUNT(a.user_id) AS vuelven FROM (
             SELECT id, date(creado, 'unixepoch', ?, ?) AS vuelta FROM usuarios) u
           LEFT JOIN dias_activos a ON a.user_id = u.id AND a.dia = u.vuelta
           WHERE u.vuelta >= ? AND u.vuelta < ?""",
        (f"{c.HUSO_HORAS} hours", f"+{n} days", lista[0], lista[-1])).fetchone()
    return {"dia": n, "base": f["base"], "vuelven": f["vuelven"]}


def _contar(con, sql, desde):
    return [{"nombre": f[0] or "sin dato", "cantidad": f[1]} for f in con.execute(sql, (desde,))]


def diario(con, ahora, dias):
    """Una fila por día, también los días sin nadie."""
    lista, desde = _dias(ahora, dias), _inicio(ahora, dias)
    filas = {d: dict(dia=d, activos=0, instalaciones=0, sesiones=0, juntadas=0, pedidos=0,
                     anuncios_ofrecidos=0, anuncios_vistos=0, ingresos=0, errores=0) for d in lista}
    for d, n in con.execute("SELECT dia, COUNT(*) FROM dias_activos WHERE dia >= ? GROUP BY dia", (lista[0],)):
        if d in filas:
            filas[d]["activos"] = n
    clave = {"instalacion": "instalaciones", "sesion_inicio": "sesiones", "fusion": "juntadas",
             "pedido": "pedidos", "anuncio_ofrecido": "anuncios_ofrecidos",
             "anuncio_visto": "anuncios_vistos", "error": "errores"}
    for d, tipo, n in con.execute(
            f"SELECT {DIA_SQL} AS d, tipo, COUNT(*) FROM events WHERE fecha >= ? GROUP BY d, tipo", (desde,)):
        if d in filas and tipo in clave:
            filas[d][clave[tipo]] = n
    for d, monto in con.execute(
            f"SELECT {DIA_SQL} AS d, SUM(json_extract(datos, '$.monto')) FROM events WHERE tipo = 'compra' "
            "AND json_extract(datos, '$.moneda') = 'ars' AND fecha >= ? GROUP BY d", (desde,)):
        if d in filas:
            filas[d]["ingresos"] = monto
    return list(filas.values())


def resumen(con, ahora, dias):
    cerrar_sesiones(con, ahora)
    desde, lista = _inicio(ahora, dias), _dias(ahora, dias)
    por_dia = diario(con, ahora, dias)
    duraciones = [f[0] for f in con.execute(
        "SELECT json_extract(datos, '$.duracion') FROM events WHERE tipo = 'sesion_fin' AND fecha >= ?", (desde,))]
    activos = _uno(con, "SELECT COUNT(DISTINCT user_id) FROM dias_activos WHERE dia >= ?", lista[0])
    sesiones = sum(d["sesiones"] for d in por_dia)
    nuevos = _uno(con, "SELECT COUNT(*) FROM usuarios WHERE creado >= ?", desde)
    tope = _uno(con, "SELECT COALESCE(MAX(nivel), 0) FROM usuarios WHERE creado >= ?", desde)
    embudo = [{"nivel": n, "cantidad": _uno(
        con, "SELECT COUNT(*) FROM usuarios WHERE creado >= ? AND nivel >= ?", desde, n)}
        for n in range(1, min(tope, 15) + 1)]
    return {
        "dias": dias,
        "dau": por_dia[-1]["activos"],
        "mau": _uno(con, "SELECT COUNT(DISTINCT user_id) FROM dias_activos WHERE dia >= ?", _dias(ahora, 30)[0]),
        "activos": activos,
        "nuevos": nuevos,
        "duracion": round(statistics.median(duraciones)) if duraciones else None,
        "sesiones_cerradas": len(duraciones),
        "sesiones": sesiones,
        "sesiones_usuario": round(sesiones / activos, 1) if activos else None,
        "retencion": [_retencion(con, ahora, dias, n) for n in (1, 7, 30)],
        "por_dia": por_dia,
        "embudo": embudo,
        "dispositivos": _contar(con, "SELECT json_extract(datos, '$.dispositivo'), COUNT(DISTINCT user_id) AS n "
                                     "FROM events WHERE tipo = 'sesion_inicio' AND fecha >= ? "
                                     "GROUP BY 1 ORDER BY n DESC LIMIT 7", desde),
        "origenes": _contar(con, "SELECT json_extract(datos, '$.origen'), COUNT(*) AS n FROM events "
                                 "WHERE tipo = 'instalacion' AND fecha >= ? GROUP BY 1 ORDER BY n DESC LIMIT 10", desde),
        "anuncios": {"ofrecidos": sum(d["anuncios_ofrecidos"] for d in por_dia),
                     "vistos": sum(d["anuncios_vistos"] for d in por_dia)},
        "simulado": proveedores.SIMULADO,
        "ingresos": sum(d["ingresos"] for d in por_dia),
        "compras": [dict(f) for f in con.execute(
            "SELECT json_extract(datos, '$.producto') AS producto, json_extract(datos, '$.moneda') AS moneda, "
            "COUNT(*) AS cantidad, SUM(json_extract(datos, '$.monto')) AS monto FROM events "
            "WHERE tipo = 'compra' AND fecha >= ? GROUP BY 1, 2 ORDER BY cantidad DESC LIMIT 12", (desde,))],
        "errores": [dict(f) for f in con.execute(
            "SELECT json_extract(datos, '$.mensaje') AS mensaje, json_extract(datos, '$.lugar') AS lugar, "
            "COUNT(*) AS cantidad, COUNT(DISTINCT user_id) AS usuarios, MAX(fecha) AS ultima FROM events "
            "WHERE tipo = 'error' AND fecha >= ? GROUP BY 1, 2 ORDER BY cantidad DESC LIMIT 20", (desde,))],
    }
