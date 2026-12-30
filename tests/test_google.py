"""Guardar y recuperar la partida con Google, con un Google falso."""
import base64
import json
import random
import sqlite3
from urllib.parse import parse_qs, urlsplit

import pytest

from app import create_app
from juego import base, google

AHORA = 1_798_600_000


class Falso(google.Google):
    def __init__(self, disponible=True):
        self.cliente, self.secreto = ("cli", "sec") if disponible else ("", "")
        self.cuenta, self.nonce, self.cambios, self.canjes = "ana", None, {}, []

    def direccion(self, vuelta, estado, nonce, desafio):
        self.nonce = nonce
        return super().direccion(vuelta, estado, nonce, desafio)

    def canjear(self, codigo, vuelta, prueba):
        self.canjes.append((codigo, vuelta, prueba))
        if codigo == "roto":
            raise OSError("sin red")
        return {"iss": "https://accounts.google.com", "aud": "cli", "exp": AHORA + 3600,
                "sub": self.cuenta, "nonce": self.nonce, **self.cambios}


class Reloj:
    t = AHORA

    def __call__(self):
        return self.t


@pytest.fixture
def mundo(tmp_path):
    m = type("Mundo", (), {})()
    m.ruta, m.google, m.reloj = str(tmp_path / "g.db"), Falso(), Reloj()
    m.app = create_app(m.ruta, m.reloj, random.Random(1), m.google)
    return m


def aparato(m, xp=0):
    cl = m.app.test_client()
    cl.apodo = cl.post("/api/entrar", json={}).json["apodo"]
    if xp:
        con = sqlite3.connect(m.ruta)
        con.execute("UPDATE partidas SET estado = json_set(estado, '$.xp', ?) WHERE usuario_id = (SELECT MAX(id) FROM usuarios)", (xp,))
        con.commit()
        con.close()
    return cl


def ir(cl):
    return parse_qs(urlsplit(cl.post("/api/google/empezar", json={}).json["ir"]).query)


def volver(cl, estado, **mas):
    return cl.get("/google/volver", query_string={"state": estado, "code": "ok", **mas}).headers["Location"]


def guardar(cl):
    return volver(cl, ir(cl)["state"][0])


def ver(cl):
    r = cl.post("/api/entrar", json={}).json
    return r["apodo"], r["google"]


def test_pide_lo_minimo(mundo):
    q = ir(aparato(mundo))
    assert q["scope"] == ["openid"] and q["response_type"] == ["code"]
    assert q["redirect_uri"] == ["http://localhost/google/volver"]
    assert q["code_challenge_method"] == ["S256"] and q["nonce"] and "sec" not in str(q)


def test_guarda_y_recupera_en_otro_aparato(mundo):
    a = aparato(mundo, 900)
    assert guardar(a) == "/?google=listo"
    assert ver(a)[1] == {"disponible": True, "vinculada": True, "elegir": None}
    b = aparato(mundo)
    assert guardar(b) == "/?google=recuperada"
    assert ver(b)[0] == a.apodo and ver(a)[0] == a.apodo      # los dos siguen adentro
    assert a.post("/api/generar", json={}).status_code == 200
    assert b.post("/api/generar", json={}).status_code == 200


def test_base_no_guarda_el_identificador(mundo):
    mundo.google.cuenta = "123456789012345678901"
    guardar(aparato(mundo))
    con = sqlite3.connect(mundo.ruta)
    assert mundo.google.cuenta not in "\n".join(con.iterdump())


def test_dos_partidas_seguir_la_guardada(mundo):
    a, b = aparato(mundo, 900), aparato(mundo, 100)
    guardar(a)
    assert guardar(b) == "/?google=elegir"
    apodo, g = ver(b)
    assert apodo == b.apodo and not g["vinculada"]            # nada cambia hasta que elija
    assert g["elegir"]["guardada"]["apodo"] == a.apodo and g["elegir"]["guardada"]["nivel"] > g["elegir"]["esta"]["nivel"]
    assert b.post("/api/google/elegir", json={"cual": "guardada"}).status_code == 200
    assert ver(b)[0] == a.apodo and ver(b)[1]["elegir"] is None


def test_dos_partidas_seguir_esta(mundo):
    a, b = aparato(mundo, 900), aparato(mundo, 100)
    guardar(a)
    guardar(b)
    assert b.post("/api/google/elegir", json={"cual": "esta"}).status_code == 200
    assert ver(b) == (b.apodo, {"disponible": True, "vinculada": True, "elegir": None})
    assert ver(a)[0] == a.apodo and not ver(a)[1]["vinculada"]
    assert b.post("/api/google/elegir", json={"cual": "esta"}).status_code == 409      # una sola vez


def test_eleccion_invalida_o_vencida(mundo):
    a, b = aparato(mundo, 900), aparato(mundo, 100)
    guardar(a)
    guardar(b)
    assert b.post("/api/google/elegir", json={"cual": "otra"}).status_code == 400
    assert ver(b)[1]["elegir"]
    mundo.reloj.t += google.VIDA_ELECCION + 1
    assert ver(b)[1]["elegir"] is None
    assert b.post("/api/google/elegir", json={"cual": "guardada"}).status_code == 409


def test_nadie_elige_sin_pasar_por_google(mundo):
    guardar(aparato(mundo, 900))
    intruso = aparato(mundo)
    assert intruso.post("/api/google/elegir", json={"cual": "guardada"}).status_code == 409


def test_pase_ajeno_vencido_o_repetido(mundo):
    a, b = aparato(mundo), aparato(mundo)
    estado = ir(a)["state"][0]
    assert volver(b, estado) == "/?google=fallo"              # enlace pasado a otra persona
    assert mundo.app.test_client().get("/google/volver?code=x&state=" + estado).headers["Location"] == "/?google=fallo"
    assert mundo.google.canjes == []
    assert volver(a, estado) == "/?google=listo"
    assert volver(a, estado) == "/?google=fallo"
    estado = ir(a)["state"][0]
    mundo.reloj.t += google.VIDA_PASE + 1
    assert volver(a, estado) == "/?google=fallo"


@pytest.mark.parametrize("mal", [{"aud": "otro"}, {"iss": "https://malo.test"}, {"exp": AHORA - 999},
                                 {"nonce": "x"}, {"sub": ""}, {"exp": None}])
def test_ficha_invalida_no_guarda(mundo, mal):
    a = aparato(mundo)
    mundo.google.cambios = mal
    assert guardar(a) == "/?google=fallo" and not ver(a)[1]["vinculada"]


def test_cancelar_o_falla_de_red(mundo):
    a = aparato(mundo)
    estado = ir(a)["state"][0]
    r = a.get("/google/volver", query_string={"state": estado, "error": "access_denied"})
    assert r.headers["Location"] == "/?google=cancelado"
    assert volver(a, ir(a)["state"][0], code="roto") == "/?google=fallo"
    assert not ver(a)[1]["vinculada"]


def test_desvincular(mundo):
    a = aparato(mundo, 900)
    guardar(a)
    assert a.post("/api/google/desvincular", data="{}").status_code == 400            # formulario ajeno
    assert a.post("/api/google/desvincular", json={}).status_code == 200
    assert not ver(a)[1]["vinculada"]
    assert guardar(aparato(mundo)) == "/?google=listo"         # la cuenta quedó libre


def test_partida_ya_vinculada_no_se_pierde_sola(mundo):
    a, b = aparato(mundo, 900), aparato(mundo)
    guardar(a)
    mundo.google.cuenta = "beto"
    guardar(b)
    mundo.google.cuenta = "ana"
    assert guardar(b) == "/?google=elegir"


def test_apagado_sin_credencial(tmp_path):
    cl = create_app(str(tmp_path / "x.db"), cuenta=Falso(False)).test_client()
    assert cl.post("/api/entrar", json={}).json["google"] == {"disponible": False, "vinculada": False, "elegir": None}
    assert cl.post("/api/google/empezar", json={}).status_code == 409


def test_lee_la_ficha():
    medio = base64.urlsafe_b64encode(json.dumps({"sub": "ñ1"}).encode()).decode().rstrip("=")
    assert google.leer_ficha(f"a.{medio}.c") == {"sub": "ñ1"}


def test_migra_base_anterior(tmp_path):
    ruta = str(tmp_path / "v.db")
    base.iniciar(ruta)
    v = sqlite3.connect(ruta)
    v.executescript("DROP INDEX usuarios_google; ALTER TABLE usuarios DROP COLUMN google_hash; DROP TABLE llaves;")
    v.close()
    base.iniciar(ruta)
    cl = create_app(ruta, cuenta=Falso()).test_client()
    assert cl.post("/api/entrar", json={}).status_code == 200


def test_privacidad(mundo, monkeypatch):
    assert "canal de contacto" in mundo.app.test_client().get("/privacidad").text
    monkeypatch.setenv("PARRILLA_CONTACTO", "hola@juego.test")
    assert "mailto:hola@juego.test" in mundo.app.test_client().get("/privacidad").text
