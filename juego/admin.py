"""Panel /admin. La clave sale de PARRILLA_ADMIN_CLAVE; sin ella, no hay panel."""
import csv
import hashlib
import hmac
import io
import json
import os
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, jsonify, redirect, render_template, request

from . import base, metricas
from . import config as c

COOKIE = "parrilla_admin"
DURA = 12 * 3600
PERIODOS = (7, 30, 90)
INTENTOS, VENTANA = 5, 300


def crear(ruta_db, reloj):
    bp = Blueprint("admin", __name__)
    fallos = {}                                   # ip -> momentos de clave errada

    def clave():
        return os.environ.get("PARRILLA_ADMIN_CLAVE", "")

    def firmar(vence):
        # La clave firma la cookie: si se cambia, se cierran todas las sesiones.
        return hmac.new(clave().encode(), f"admin:{vence}".encode(), hashlib.sha256).hexdigest()

    def adentro():
        vence, _, firma = request.cookies.get(COOKIE, "").partition(".")
        return (bool(clave()) and vence.isascii() and vence.isdigit() and int(vence) > reloj()
                and hmac.compare_digest(firma.encode(), firmar(vence).encode()))

    def periodo():
        try:
            dias = int(request.args.get("dias", 30))
        except ValueError:
            dias = 30
        return dias if dias in PERIODOS else 30

    @bp.after_request
    def privado(r):
        r.headers["Cache-Control"] = "no-store"
        r.headers["X-Robots-Tag"] = "noindex"
        return r

    @bp.get("/admin")
    def panel():
        if not clave():
            return render_template("admin_entrar.html", falta=True), 503
        if not adentro():
            return render_template("admin_entrar.html"), 401
        return render_template("admin.html", periodos=PERIODOS)

    @bp.post("/admin")
    def entrar():
        if not clave():
            return render_template("admin_entrar.html", falta=True), 503
        ahora, ip = reloj(), request.remote_addr
        recientes = [t for t in fallos.get(ip, []) if ahora - t < VENTANA]
        if len(recientes) >= INTENTOS:
            return render_template("admin_entrar.html", error="Demasiados intentos. Esperá 5 minutos."), 429
        if not hmac.compare_digest(request.form.get("clave", "").encode(), clave().encode()):
            if len(fallos) > 1000:
                fallos.clear()
            fallos[ip] = recientes + [ahora]
            return render_template("admin_entrar.html", error="Clave incorrecta."), 401
        fallos.pop(ip, None)
        vence = int(ahora + DURA)
        r = redirect("/admin", 303)
        r.set_cookie(COOKIE, f"{vence}.{firmar(vence)}", max_age=DURA, httponly=True,
                     samesite="Strict", secure=request.is_secure, path="/admin")
        return r

    @bp.post("/admin/salir")
    def salir():
        r = redirect("/admin", 303)
        r.delete_cookie(COOKIE, path="/admin")
        return r

    @bp.get("/admin/datos")
    def datos():
        if not adentro():
            return jsonify(error="sin_sesion"), 401
        con = base.conectar(ruta_db)
        try:
            with base.transaccion(con):
                return jsonify(metricas.resumen(con, reloj(), periodo()))
        finally:
            con.close()

    @bp.get("/admin/<que>.csv")
    def exportar(que):
        if not adentro():
            return redirect("/admin", 303)
        if que not in ("eventos", "diario"):
            return "No existe", 404
        ahora, dias = reloj(), periodo()
        filas = _eventos(ruta_db, ahora, dias) if que == "eventos" else _diario(ruta_db, ahora, dias)
        nombre = f"parrilla-{que}-{dias}d.csv"
        return Response(_csv(filas), mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

    return bp


def _seguro(v):
    """Evita que una planilla ejecute como fórmula un texto que llegó de afuera."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _csv(filas):
    yield "\ufeff"                                # Excel necesita esto para las tildes
    for fila in filas:
        salida = io.StringIO()
        csv.writer(salida).writerow([_seguro(v) for v in fila])
        yield salida.getvalue()


def _eventos(ruta_db, ahora, dias):
    con = base.conectar(ruta_db)
    huso = timezone(timedelta(hours=c.HUSO_HORAS))
    try:
        yield ["id", "user_id", "session_id", "tipo", "datos", "fecha"]
        for f in con.execute("SELECT * FROM events WHERE fecha >= ? ORDER BY id",
                             (metricas._inicio(ahora, dias),)):
            fecha = datetime.fromtimestamp(f["fecha"], huso).isoformat(timespec="seconds")
            datos = json.dumps(json.loads(f["datos"]), ensure_ascii=False)
            yield [f["id"], f["user_id"], f["session_id"], f["tipo"], datos, fecha]
    finally:
        con.close()


def _diario(ruta_db, ahora, dias):
    con = base.conectar(ruta_db)
    try:
        filas = metricas.diario(con, ahora, dias)
    finally:
        con.close()
    yield list(filas[0])
    for f in filas:
        yield list(f.values())
