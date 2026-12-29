"""Puntos, ligas semanales y amigos.

Los puntos son la XP ganada jugando. Los calcula el servidor en cada jugada;
el navegador nunca los envía. Todas las funciones corren dentro de una
transacción abierta por quien llama.
"""
from . import config as c
from .logica import JugadaInvalida, fin_de_semana, semana

ORDEN = "puntos DESC, desde, usuario_id"


def movimientos(miembros):
    """(suben, bajan). Con 30 son 5 y 5; en grupos chicos, en proporción."""
    parte = c.GRUPO_LIGA // c.MOVIMIENTOS_LIGA
    return -(-miembros // parte), miembros // parte


# ---------- semana ----------

def cerrar_semanas(con, ahora):
    """Cierra los grupos de semanas pasadas y mueve a cada uno de liga."""
    viejos = con.execute("SELECT * FROM grupos WHERE cerrado = 0 AND semana < ? ORDER BY semana",
                         (semana(ahora),)).fetchall()
    for g in viejos:
        filas = con.execute(
            f"SELECT usuario_id FROM semanas WHERE grupo_id = ? ORDER BY {ORDEN}",
            (g["id"],)).fetchall()
        suben, bajan = movimientos(len(filas))
        for i, f in enumerate(filas):
            liga = g["liga"]
            if i < suben:
                liga = min(liga + 1, len(c.LIGAS) - 1)
            elif i >= len(filas) - bajan:
                liga = max(liga - 1, 0)
            resultado = ("sube" if liga > g["liga"] else
                         "baja" if liga < g["liga"] else "queda")
            con.execute("UPDATE semanas SET puesto = ?, resultado = ? "
                        "WHERE semana = ? AND usuario_id = ?",
                        (i + 1, resultado, g["semana"], f["usuario_id"]))
            con.execute("UPDATE usuarios SET liga = ? WHERE id = ?", (liga, f["usuario_id"]))
        con.execute("UPDATE grupos SET cerrado = 1 WHERE id = ?", (g["id"],))


def _entrar_en_grupo(con, usuario_id, ahora):
    liga = con.execute("SELECT liga FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()["liga"]
    g = con.execute(
        "SELECT id FROM grupos WHERE cerrado = 0 AND semana = ? AND liga = ? AND miembros < ? "
        "ORDER BY id LIMIT 1", (semana(ahora), liga, c.GRUPO_LIGA)).fetchone()
    grupo = g["id"] if g else con.execute(
        "INSERT INTO grupos (semana, liga) VALUES (?, ?)", (semana(ahora), liga)).lastrowid
    con.execute("UPDATE grupos SET miembros = miembros + 1 WHERE id = ?", (grupo,))
    return grupo


def sumar(con, usuario_id, puntos, ahora):
    """Suma puntos. La primera vez de la semana, entra en un grupo de su liga."""
    if puntos <= 0:
        return
    cerrar_semanas(con, ahora)
    con.execute("UPDATE usuarios SET puntos = puntos + ?, puntos_desde = ? WHERE id = ?",
                (puntos, ahora, usuario_id))
    ya = con.execute("UPDATE semanas SET puntos = puntos + ?, desde = ? "
                     "WHERE semana = ? AND usuario_id = ?",
                     (puntos, ahora, semana(ahora), usuario_id))
    if ya.rowcount == 0:
        con.execute("INSERT INTO semanas (semana, usuario_id, grupo_id, puntos, desde) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (semana(ahora), usuario_id, _entrar_en_grupo(con, usuario_id, ahora),
                     puntos, ahora))


def aviso(con, usuario_id):
    """Resultado de la última semana cerrada. Se entrega una sola vez."""
    f = con.execute(
        "SELECT s.semana, s.puesto, s.resultado, u.liga FROM semanas s "
        "JOIN usuarios u ON u.id = s.usuario_id "
        "WHERE s.usuario_id = ? AND s.resultado IS NOT NULL AND s.avisado = 0 "
        "ORDER BY s.semana DESC LIMIT 1", (usuario_id,)).fetchone()
    if f is None:
        return None
    con.execute("UPDATE semanas SET avisado = 1 WHERE usuario_id = ? AND resultado IS NOT NULL",
                (usuario_id,))
    return {"puesto": f["puesto"], "resultado": f["resultado"], "liga": c.LIGAS[f["liga"]]}


# ---------- tablas ----------

def _filas(filas, usuario_id, con_codigo=False):
    salida = []
    for i, f in enumerate(filas):
        fila = {"puesto": i + 1, "apodo": f["apodo"], "puntos": f["puntos"],
                "liga": f["liga"], "yo": f["usuario_id"] == usuario_id}
        if con_codigo:
            fila["codigo"] = f["codigo"]
        salida.append(fila)
    return salida


def _con_mi_fila(con, filas, usuario_id, tabla, args):
    """Si quedé fuera de la lista, agrega mi fila con mi puesto real."""
    salida = _filas(filas, usuario_id)
    if any(f["yo"] for f in salida):
        return salida
    yo = con.execute(f"SELECT * FROM ({tabla}) WHERE usuario_id = ?",
                     (*args, usuario_id)).fetchone()
    if yo is None or yo["puntos"] <= 0:
        return salida
    delante = con.execute(
        f"SELECT COUNT(*) FROM ({tabla}) WHERE (puntos, -desde, -usuario_id) > (?, ?, ?)",
        (*args, yo["puntos"], -yo["desde"], -usuario_id)).fetchone()[0]
    mia = _filas([yo], usuario_id)[0]
    return salida + [{**mia, "puesto": delante + 1}]


SEMANAL = ("SELECT s.usuario_id, s.puntos, s.desde, u.apodo, u.liga FROM semanas s "
           "JOIN usuarios u ON u.id = s.usuario_id WHERE s.semana = ?")
HISTORICO = ("SELECT id AS usuario_id, puntos, puntos_desde AS desde, apodo, liga, codigo "
             "FROM usuarios")


def ver(con, usuario_id, tipo, ahora):
    cerrar_semanas(con, ahora)
    yo = con.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    base = {"tipo": tipo, "liga": yo["liga"], "cierra_en": int(fin_de_semana(ahora))}
    esta = semana(ahora)

    if tipo == "liga":
        g = con.execute("SELECT grupo_id FROM semanas WHERE semana = ? AND usuario_id = ?",
                        (esta, usuario_id)).fetchone()
        if g is None:
            return {**base, "filas": [], "suben": 0, "bajan": 0}
        filas = con.execute(f"{SEMANAL} AND s.grupo_id = ? ORDER BY s.puntos DESC, s.desde, s.usuario_id",
                            (esta, g["grupo_id"])).fetchall()
        suben, bajan = movimientos(len(filas))
        return {**base, "filas": _filas(filas, usuario_id),
                "suben": suben if yo["liga"] < len(c.LIGAS) - 1 else 0,
                "bajan": bajan if yo["liga"] > 0 else 0}

    if tipo == "semana":
        filas = con.execute(f"{SEMANAL} ORDER BY s.puntos DESC, s.desde, s.usuario_id LIMIT ?",
                            (esta, c.FILAS_RANKING)).fetchall()
        return {**base, "filas": _con_mi_fila(con, filas, usuario_id, SEMANAL, (esta,))}

    if tipo == "global":
        filas = con.execute(f"SELECT * FROM ({HISTORICO}) WHERE puntos > 0 ORDER BY {ORDEN} LIMIT ?",
                            (c.FILAS_RANKING,)).fetchall()
        return {**base, "filas": _con_mi_fila(con, filas, usuario_id, HISTORICO, ())}

    if tipo == "amigos":
        filas = con.execute(
            f"SELECT h.usuario_id, h.apodo, h.liga, h.codigo, h.desde, COALESCE(s.puntos, 0) AS puntos "
            f"FROM ({HISTORICO}) h LEFT JOIN semanas s "
            f"ON s.usuario_id = h.usuario_id AND s.semana = ? "
            f"WHERE h.usuario_id = ? OR h.usuario_id IN "
            f"(SELECT amigo_id FROM amigos WHERE usuario_id = ?) "
            f"ORDER BY COALESCE(s.puntos, 0) DESC, COALESCE(s.desde, 0), h.usuario_id",
            (esta, usuario_id, usuario_id)).fetchall()
        return {**base, "codigo": yo["codigo"], "filas": _filas(filas, usuario_id, True)}

    raise JugadaInvalida("formato", "Ese ranking no existe.")


# ---------- amigos ----------

def _buscar_codigo(con, codigo):
    limpio = "".join(codigo.split()).upper() if isinstance(codigo, str) else ""
    f = con.execute("SELECT id, apodo FROM usuarios WHERE codigo = ?", (limpio,)).fetchone()
    if f is None:
        raise JugadaInvalida("amigo", "Ese código no existe. Revisalo.")
    return f


def agregar_amigo(con, usuario_id, codigo):
    """La amistad es mutua: quien comparte su código acepta."""
    otro = _buscar_codigo(con, codigo)
    if otro["id"] == usuario_id:
        raise JugadaInvalida("amigo", "Ese es tu código. Pasáselo a un amigo.")
    if con.execute("SELECT 1 FROM amigos WHERE usuario_id = ? AND amigo_id = ?",
                   (usuario_id, otro["id"])).fetchone():
        raise JugadaInvalida("amigo", f"Lo de {otro['apodo']} ya está en tu lista.")
    for alguien in (usuario_id, otro["id"]):
        n = con.execute("SELECT COUNT(*) FROM amigos WHERE usuario_id = ?", (alguien,)).fetchone()[0]
        if n >= c.AMIGOS_MAX:
            raise JugadaInvalida("amigo", f"El máximo es {c.AMIGOS_MAX} amigos.")
    con.executemany("INSERT INTO amigos VALUES (?, ?)",
                    [(usuario_id, otro["id"]), (otro["id"], usuario_id)])
    return otro["apodo"]


def quitar_amigo(con, usuario_id, codigo):
    otro = _buscar_codigo(con, codigo)["id"]
    con.execute("DELETE FROM amigos WHERE (usuario_id, amigo_id) IN (VALUES (?, ?), (?, ?))",
                (usuario_id, otro, otro, usuario_id))
