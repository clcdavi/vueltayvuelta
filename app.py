"""Servidor del juego."""
import hashlib
import logging
import os
import random
import secrets
import time

from flask import Flask, g, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from juego import admin, base, config, google, logica, metricas, ranking, tienda

COOKIE = "parrilla"
UN_ANIO = 365 * 24 * 3600


def create_app(ruta_db=None, reloj=time.time, rng=None, cuenta=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 4096
    app.json.ensure_ascii = False
    if os.environ.get("PARRILLA_PROXY") == "1":      # detrás de un proxy propio con HTTPS
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.jinja_env.globals["NOMBRE"] = config.NOMBRE
    if ruta_db is None:
        ruta_db = os.environ.get("PARRILLA_DB")
    if ruta_db is None:
        os.makedirs(app.instance_path, exist_ok=True)
        ruta_db = os.path.join(app.instance_path, "parrilla.db")
    base.iniciar(ruta_db)
    rng = rng or random.SystemRandom()
    cuenta = cuenta or google.Google()
    nuevos = {}                                      # conexión -> altas de la última hora

    def controlar_altas(ahora):
        """Frena programas que crean invitados en serie."""
        ip = request.remote_addr
        if len(nuevos) > 5000:
            nuevos.clear()
        recientes = [t for t in nuevos.get(ip, []) if ahora - t < 3600]
        if len(recientes) >= config.INVITADOS_POR_HORA:
            raise logica.JugadaInvalida("ritmo", "Muchas partidas nuevas desde tu red. Probá más tarde.")
        nuevos[ip] = recientes + [ahora]

    def archivos():
        """Todo lo que arma la pantalla del juego, para guardarlo en el teléfono."""
        lista = []
        for carpeta, _, nombres in os.walk(app.static_folder):
            for n in nombres:
                ruta = os.path.relpath(os.path.join(carpeta, n), app.static_folder).replace(os.sep, "/")
                if not n.startswith((".", "admin")) and not n.endswith(".txt"):
                    lista.append(ruta)
        return sorted(lista)

    def con():
        if "con" not in g:
            g.con = base.conectar(ruta_db)
        return g.con

    @app.teardown_appcontext
    def cerrar(_):
        if "con" in g:
            g.pop("con").close()

    def usuario_actual():
        token = request.cookies.get(COOKIE)
        usuario = base.buscar_usuario(con(), token) if token else None
        if usuario is None:
            raise logica.JugadaInvalida("sin_sesion", "Recargá para seguir jugando.")
        return usuario

    def cuerpo():
        # Exigir JSON también frena formularios de otros sitios (CSRF).
        datos = request.get_json(silent=True) if request.is_json else None
        if not isinstance(datos, dict):
            raise logica.JugadaInvalida("formato", "Pedido inválido.")
        return datos

    def recordar(r, token):
        if token:
            r.set_cookie(COOKIE, token, max_age=UN_ANIO, httponly=True,
                         samesite="Lax", secure=request.is_secure)
        return r

    def dispositivo():
        return metricas.dispositivo(request.headers.get("User-Agent", ""))

    def jugar(accion, medir=lambda resultado: None):
        """Lee, valida, aplica, mide y guarda dentro de una sola transacción.

        `medir` recibe el resultado y devuelve (tipo, datos) del evento, o None.
        """
        usuario = usuario_actual()
        datos = cuerpo()
        with base.transaccion(con()):
            ahora = reloj()
            estado = base.leer_partida(con(), usuario["id"])
            logica.controlar_ritmo(estado, ahora)
            logica.poner_al_dia(estado, ahora, rng)
            sesion = metricas.tocar_sesion(con(), usuario["id"], ahora, dispositivo())
            xp_antes, nivel_antes = estado["xp"], logica.nivel_de(estado)
            resultado = accion(estado, datos, ahora)
            ranking.sumar(con(), usuario["id"], estado["xp"] - xp_antes, ahora)
            evento = medir(resultado)
            if evento:
                metricas.registrar(con(), usuario["id"], sesion, *evento, ahora)
            metricas.subir_nivel(con(), usuario["id"], sesion, nivel_antes, logica.nivel_de(estado), ahora)
            vista = logica.vista(estado, ahora)
            base.guardar_partida(con(), usuario["id"], estado, ahora)
        return jsonify(resultado=resultado, estado=vista)

    @app.errorhandler(logica.JugadaInvalida)
    def invalida(e):
        if e.codigo in ("ritmo", "desincronizado"):      # rastro de trampas o de fallas
            anotar_error({"mensaje": e.codigo, "lugar": request.path})
        estado_http = {"sin_sesion": 401, "formato": 400, "ritmo": 429}.get(e.codigo, 409)
        return jsonify(error=e.codigo, mensaje=e.mensaje), estado_http

    def anotar_error(datos):
        token = request.cookies.get(COOKIE)
        usuario = base.buscar_usuario(con(), token) if token else None
        with base.transaccion(con()):
            metricas.registrar_error(con(), usuario and usuario["id"], datos, reloj())

    @app.errorhandler(Exception)
    def inesperado(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.exception("Error en %s", request.path)
        try:
            anotar_error({"mensaje": type(e).__name__, "lugar": f"servidor {request.path}"})
        except Exception:                    # la base puede ser justamente lo que falló
            logging.exception("No se pudo anotar el error")
        return jsonify(error="servidor", mensaje="El servidor no responde."), 500

    @app.before_request
    def siempre_https():
        # El proxy avisa con esta cabecera. El control de salud interno no la trae.
        if os.environ.get("PARRILLA_PROXY") == "1" and request.headers.get("X-Forwarded-Proto") == "http":
            return redirect(request.url.replace("http://", "https://", 1), 308)

    @app.after_request
    def cabeceras(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; "
            "img-src 'self' data:; frame-ancestors 'self'")
        r.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.is_secure:
            r.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.get("/")
    def inicio():
        return render_template("index.html")

    @app.get("/privacidad")
    def privacidad():
        return render_template("privacidad.html", contacto=os.environ.get("PARRILLA_CONTACTO", "").strip())

    @app.get("/manifest.webmanifest")
    def manifiesto():
        def icono(archivo, lado, uso):
            return {"src": f"/static/iconos/{archivo}.png", "sizes": f"{lado}x{lado}",
                    "type": "image/png", "purpose": uso}
        r = jsonify(
            id="/", name=config.NOMBRE, short_name=config.NOMBRE, lang="es-AR", dir="ltr",
            description="Juntá carnes, facturas y mates. Atendé los pedidos del barrio.",
            start_url="/", scope="/", display="standalone",
            background_color="#17438c", theme_color="#17438c", categories=["games"],
            icons=[icono("icono-192", 192, "any"), icono("icono-512", 512, "any"),
                   icono("mascara-512", 512, "maskable")])
        r.mimetype = "application/manifest+json"
        return r

    @app.get("/sw.js")
    def trabajador():
        lista = archivos()
        huella = hashlib.sha256()
        for ruta in lista:
            with open(os.path.join(app.static_folder, ruta), "rb") as f:
                huella.update(ruta.encode() + f.read())
        r = app.response_class(
            render_template("sw.js", archivos=lista, version=huella.hexdigest()[:12]),
            mimetype="text/javascript")
        r.headers["Cache-Control"] = "no-cache"
        return r

    @app.get("/salud")
    def salud():
        con().execute("SELECT 1 FROM usuarios LIMIT 1")
        return "ok"

    @app.post("/api/entrar")
    def entrar():
        """Devuelve la partida. Si no hay invitado, lo crea."""
        datos = cuerpo()
        ahora = reloj()
        aviso = None
        origen = metricas.limpiar_origen(datos.get("origen"))
        instalada = datos.get("instalada") is True
        token = request.cookies.get(COOKIE)
        usuario = base.buscar_usuario(con(), token) if token else None
        if usuario is None:
            controlar_altas(ahora)
            token = secrets.token_urlsafe(32)
            apodo = f"{rng.choice(config.APODOS)} {rng.randint(100, 999)}"
            estado = logica.nuevo_estado(ahora, rng)
            with base.transaccion(con()):
                nuevo = base.crear_usuario(con(), token, apodo, estado, ahora)
                sesion = metricas.tocar_sesion(con(), nuevo, ahora, dispositivo(), origen, instalada)
                metricas.registrar(con(), nuevo, sesion, "instalacion",
                                   {"origen": origen, "dispositivo": dispositivo()}, ahora)
        else:
            apodo = usuario["apodo"]
            with base.transaccion(con()):
                estado = base.leer_partida(con(), usuario["id"])
                logica.poner_al_dia(estado, ahora, rng)
                base.guardar_partida(con(), usuario["id"], estado, ahora)
                metricas.tocar_sesion(con(), usuario["id"], ahora, dispositivo(), origen, instalada)
                ranking.cerrar_semanas(con(), ahora)
                aviso = ranking.aviso(con(), usuario["id"])
        r = jsonify(
            apodo=apodo,
            aviso_liga=aviso,
            google=google.ver(con(), cuenta, usuario["id"] if usuario else nuevo, ahora),
            estado=logica.vista(estado, ahora),
            reglas={
                "columnas": config.COLUMNAS, "filas": config.FILAS,
                "nivel_max": config.NIVEL_MAX_ITEM, "cadenas": config.CADENAS,
                "heladera_max": config.HELADERA_MAX,
                "heladera_segundos": config.HELADERA_SEGUNDOS,
                "nivel_cadena": config.NIVEL_CADENA,
                "premios_racha": config.PREMIOS_RACHA,
                "logros": [dict(id=i, nombre=n, que=q, meta=m, monedas=p)
                           for i, (n, q, m, p) in config.LOGROS.items()],
                "adornos": [dict(id=i, tipo=t, nombre=n, nivel=v, precio=p)
                            for i, (t, n, v, p) in config.ADORNOS.items()],
                "especiales": [dict(id=i, tipo=t, nombre=n)
                               for i, (t, n) in config.ESPECIALES.items()],
                "productos": [dict(id=i, nombre=n, precio=p, detalle=d, adornos=a)
                              for i, (n, p, d, a) in config.PRODUCTOS.items()],
            })
        return recordar(r, token)

    @app.post("/api/generar")
    def generar():
        return jugar(lambda e, d, ahora: logica.generar(e, ahora, rng))

    @app.post("/api/mover")
    def mover():
        return jugar(lambda e, d, ahora: logica.mover(
            e, d.get("desde"), d.get("hasta"), d.get("item_desde"), d.get("item_hasta")),
            lambda r: ("fusion", {"item": r["item"]}) if r["tipo"] == "fusion" else None)

    @app.post("/api/entregar")
    def entregar():
        return jugar(lambda e, d, ahora: logica.entregar(e, d.get("pedido"), rng),
                     lambda r: ("pedido", {"monedas": r["monedas"], "xp": r["xp"]}))

    @app.post("/api/cobrar/mision")
    def cobrar_mision():
        return jugar(lambda e, d, ahora: logica.cobrar_mision(e, d.get("dia"), d.get("id")),
                     lambda r: ("mision", {"tipo": r["tipo"], "monedas": r["monedas"]}))

    @app.post("/api/cobrar/racha")
    def cobrar_racha():
        return jugar(lambda e, d, ahora: logica.cobrar_racha(e, ahora))

    @app.post("/api/cobrar/logro")
    def cobrar_logro():
        return jugar(lambda e, d, ahora: logica.cobrar_logro(e, d.get("id")))

    @app.post("/api/adorno")
    def adorno():
        return jugar(lambda e, d, ahora: logica.usar_adorno(e, d.get("id")),
                     lambda r: ("compra", {"producto": r["adorno"], "moneda": "monedas",
                                           "monto": r["precio"]}) if r["comprado"] and r["precio"] else None)

    @app.post("/api/anuncio/pedir")
    def pedir_anuncio():
        return jugar(lambda e, d, ahora: tienda.pedir_anuncio(e, d.get("motivo"), ahora))

    @app.post("/api/anuncio/cobrar")
    def cobrar_anuncio():
        return jugar(lambda e, d, ahora: tienda.cobrar_anuncio(e, d.get("boleto"), ahora),
                     lambda r: ("anuncio_visto", {"motivo": r["motivo"]}) if r["visto"] else None)

    @app.post("/api/comprar")
    def comprar():
        return jugar(lambda e, d, ahora: tienda.comprar(e, d.get("producto"), ahora),
                     lambda r: ("compra", {"producto": r["producto"], "moneda": "ars",
                                           "monto": r["precio"], "simulado": r["simulado"]}))

    @app.post("/api/evento")
    def evento():
        """Lo único que cuenta el navegador: compartir, anuncio ofrecido y errores."""
        usuario = usuario_actual()
        datos = cuerpo()
        with base.transaccion(con()):
            metricas.registrar_del_cliente(con(), usuario["id"], datos.get("tipo"),
                                           datos.get("datos"), reloj(), dispositivo())
        return jsonify(ok=True)

    @app.post("/api/salir")
    def salir():
        """Aviso de pantalla oculta: marca hasta cuándo duró la sesión."""
        usuario = usuario_actual()
        cuerpo()
        with base.transaccion(con()):
            metricas.ver_sesion(con(), usuario["id"], reloj())
        return jsonify(ok=True)

    @app.post("/api/ranking")
    def ver_ranking():
        usuario = usuario_actual()
        tipo = cuerpo().get("tipo")
        with base.transaccion(con()):
            return jsonify(ranking.ver(con(), usuario["id"], tipo, reloj()))

    @app.post("/api/amigos/agregar")
    def agregar_amigo():
        usuario = usuario_actual()
        codigo = cuerpo().get("codigo")
        with base.transaccion(con()):
            return jsonify(apodo=ranking.agregar_amigo(con(), usuario["id"], codigo))

    @app.post("/api/amigos/quitar")
    def quitar_amigo():
        usuario = usuario_actual()
        codigo = cuerpo().get("codigo")
        with base.transaccion(con()):
            ranking.quitar_amigo(con(), usuario["id"], codigo)
        return jsonify(ok=True)

    @app.post("/api/apodo")
    def apodo():
        usuario = usuario_actual()
        nuevo = logica.limpiar_apodo(cuerpo().get("apodo"))
        base.cambiar_apodo(con(), usuario["id"], nuevo)
        return jsonify(apodo=nuevo)

    @app.post("/api/google/empezar")
    def google_empezar():
        usuario = usuario_actual()
        cuerpo()
        if not cuenta.disponible:
            raise logica.JugadaInvalida("google", "Google no está disponible ahora.")
        with base.transaccion(con()):
            return jsonify(ir=google.empezar(con(), cuenta, usuario["id"],
                                             url_for("google_volver", _external=True), reloj()))

    @app.get("/google/volver")
    def google_volver():
        """Google manda acá al jugador. Vale solo con el pase que pidió este mismo aparato."""
        token = request.cookies.get(COOKIE)
        usuario = base.buscar_usuario(con(), token) if token else None
        ahora = reloj()
        pase = None
        if usuario and cuenta.disponible:
            with base.transaccion(con()):
                pase = google.usar_pase(con(), usuario["id"], request.args.get("state", ""), ahora)
        if pase is None:
            return redirect("/?google=fallo")
        if "code" not in request.args:
            return redirect("/?google=cancelado")
        try:
            datos = cuenta.canjear(request.args["code"], url_for("google_volver", _external=True), pase["prueba"])
            huella = google.huella(datos, cuenta.cliente, pase["nonce"], ahora)
        except (OSError, ValueError, KeyError, IndexError, AttributeError) as e:
            app.logger.warning("Google no validó la entrada: %s", type(e).__name__)
            anotar_error({"mensaje": f"google {type(e).__name__}", "lugar": "google"})
            return redirect("/?google=fallo")
        with base.transaccion(con()):
            que, nuevo = google.volver(con(), usuario["id"], huella, ahora)
        return recordar(redirect(f"/?google={que}"), nuevo)

    @app.post("/api/google/elegir")
    def google_elegir():
        usuario = usuario_actual()
        cual = cuerpo().get("cual")
        with base.transaccion(con()):
            nuevo = google.elegir(con(), usuario["id"], cual, reloj())
        return recordar(jsonify(ok=True), nuevo)

    @app.post("/api/google/desvincular")
    def google_desvincular():
        usuario = usuario_actual()
        cuerpo()
        with base.transaccion(con()):
            google.desvincular(con(), usuario["id"])
        return jsonify(ok=True)

    app.register_blueprint(admin.crear(ruta_db, reloj))
    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
