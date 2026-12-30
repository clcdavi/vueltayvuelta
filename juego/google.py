"""Guardar la partida con Google. Pide solo `openid`: ni mail, ni nombre, ni foto.

El invitado sigue siendo invitado; Google es una llave más para volver a entrar.
"""
import base64
import hashlib
import json
import os
import secrets
import urllib.parse
import urllib.request

from . import logica
from .logica import JugadaInvalida

ENTRADA = "https://accounts.google.com/o/oauth2/v2/auth"
CANJE = "https://oauth2.googleapis.com/token"
EMISORES = ("https://accounts.google.com", "accounts.google.com")
VIDA_PASE = 600                # segundos para ir a Google y volver
VIDA_ELECCION = 24 * 3600      # para elegir entre dos partidas


class Google:
    """Lo único que habla con Google. Las pruebas ponen uno falso en su lugar."""

    def __init__(self):
        self.cliente = os.environ.get("GOOGLE_CLIENTE", "").strip()
        self.secreto = os.environ.get("GOOGLE_SECRETO", "").strip()

    @property
    def disponible(self):
        return bool(self.cliente and self.secreto)

    def direccion(self, vuelta, estado, nonce, desafio):
        return ENTRADA + "?" + urllib.parse.urlencode({
            "client_id": self.cliente, "redirect_uri": vuelta, "response_type": "code",
            "scope": "openid", "state": estado, "nonce": nonce, "prompt": "select_account",
            "code_challenge": desafio, "code_challenge_method": "S256", "hl": "es-419"})

    def canjear(self, codigo, vuelta, prueba):
        """Cambia el código por los datos firmados de la cuenta."""
        pedido = urllib.request.Request(CANJE, urllib.parse.urlencode({
            "client_id": self.cliente, "client_secret": self.secreto, "code": codigo,
            "redirect_uri": vuelta, "code_verifier": prueba,
            "grant_type": "authorization_code"}).encode())
        with urllib.request.urlopen(pedido, timeout=8) as r:
            return leer_ficha(json.load(r)["id_token"])


def leer_ficha(ficha):
    # Llega directo de Google por HTTPS con nuestro secreto: su guía permite no revisar la firma.
    medio = ficha.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(medio + "=" * (-len(medio) % 4)))


def _hash(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def huella(datos, cliente, nonce, ahora):
    """Comprueba los datos y devuelve la huella de la cuenta. Se guarda la huella, no la cuenta."""
    if (datos.get("iss") not in EMISORES or datos.get("aud") != cliente
            or not isinstance(datos.get("exp"), (int, float)) or datos["exp"] < ahora - 60
            or not secrets.compare_digest(str(datos.get("nonce", "")), nonce)
            or not datos.get("sub")):
        raise ValueError("ficha inválida")
    return _hash(f"google:{datos['sub']}")


def empezar(con, google, usuario_id, vuelta, ahora):
    """Abre un pase de un solo uso, atado a este invitado."""
    estado, nonce, prueba = (secrets.token_urlsafe(32) for _ in range(3))
    desafio = base64.urlsafe_b64encode(hashlib.sha256(prueba.encode()).digest()).decode().rstrip("=")
    con.execute("DELETE FROM google_pases WHERE usuario_id = ? OR creado < ?",
                (usuario_id, ahora - VIDA_PASE))
    con.execute("INSERT INTO google_pases VALUES (?, ?, ?, ?, ?)",
                (_hash(estado), usuario_id, nonce, prueba, ahora))
    return google.direccion(vuelta, estado, nonce, desafio)


def usar_pase(con, usuario_id, estado, ahora):
    f = con.execute("DELETE FROM google_pases WHERE estado_hash = ? AND usuario_id = ? RETURNING *",
                    (_hash(estado), usuario_id)).fetchall()
    return f[0] if f and ahora - f[0]["creado"] <= VIDA_PASE else None


def _duenio(con, h):
    return con.execute("SELECT id FROM usuarios WHERE google_hash = ?", (h,)).fetchone()


def _vincular(con, usuario_id, h):
    con.execute("UPDATE usuarios SET google_hash = NULL WHERE google_hash = ?", (h,))
    con.execute("UPDATE usuarios SET google_hash = ? WHERE id = ?", (h, usuario_id))


def _abrir(con, usuario_id, ahora):
    """Nueva llave para que este aparato entre a una partida ya guardada."""
    token = secrets.token_urlsafe(32)
    con.execute("INSERT INTO llaves VALUES (?, ?, ?)", (_hash(token), usuario_id, ahora))
    return token


def volver(con, usuario_id, h, ahora):
    """Devuelve (qué pasó, token nuevo o None)."""
    con.execute("DELETE FROM google_elegir WHERE usuario_id = ?", (usuario_id,))
    otro = _duenio(con, h)
    if otro is None or otro["id"] == usuario_id:
        _vincular(con, usuario_id, h)
        return "listo", None
    if _sin_jugar(con, usuario_id):
        return "recuperada", _abrir(con, otro["id"], ahora)
    con.execute("INSERT INTO google_elegir VALUES (?, ?, ?)", (usuario_id, h, ahora))
    return "elegir", None


def _estado(con, usuario_id):
    return json.loads(con.execute("SELECT estado FROM partidas WHERE usuario_id = ?",
                                  (usuario_id,)).fetchone()[0])


def _sin_jugar(con, usuario_id):
    """Partida recién abierta, sin nada que perder."""
    fila = con.execute("SELECT google_hash FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    e = _estado(con, usuario_id)
    return e["xp"] == 0 and e["monedas"] == 0 and fila["google_hash"] is None


def _eleccion(con, usuario_id, ahora):
    f = con.execute("SELECT huella FROM google_elegir WHERE usuario_id = ? AND creado >= ?",
                    (usuario_id, ahora - VIDA_ELECCION)).fetchone()
    otro = f and _duenio(con, f["huella"])
    return (f["huella"], otro["id"]) if otro and otro["id"] != usuario_id else None


def _ficha(con, usuario_id):
    apodo = con.execute("SELECT apodo FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()[0]
    e = _estado(con, usuario_id)
    return {"apodo": apodo, "nivel": logica.nivel_de(e), "monedas": e["monedas"]}


def ver(con, google, usuario_id, ahora):
    """Lo que la pantalla necesita saber."""
    f = con.execute("SELECT google_hash FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    elegir = _eleccion(con, usuario_id, ahora) if google.disponible else None
    return {"disponible": google.disponible, "vinculada": f["google_hash"] is not None,
            "elegir": elegir and {"guardada": _ficha(con, elegir[1]), "esta": _ficha(con, usuario_id)}}


def elegir(con, usuario_id, cual, ahora):
    """Con dos partidas para una misma cuenta, queda la elegida. Devuelve token nuevo o None."""
    if cual not in ("guardada", "esta"):
        raise JugadaInvalida("formato", "Elegí una de las dos.")
    pendiente = _eleccion(con, usuario_id, ahora)
    if not pendiente:
        raise JugadaInvalida("google", "Pasó mucho tiempo. Entrá con Google otra vez.")
    con.execute("DELETE FROM google_elegir WHERE usuario_id = ?", (usuario_id,))
    if cual == "guardada":
        return _abrir(con, pendiente[1], ahora)
    _vincular(con, usuario_id, pendiente[0])
    return None


def desvincular(con, usuario_id):
    con.execute("UPDATE usuarios SET google_hash = NULL WHERE id = ?", (usuario_id,))
    con.execute("DELETE FROM google_elegir WHERE usuario_id = ?", (usuario_id,))
