import json
import random

import pytest

from app import create_app
from juego import base, config as c, logica as l, metricas, tienda

AHORA = 1_798_470_000
D = 86400


@pytest.fixture
def rng():
    return random.Random(5)


@pytest.fixture
def estado(rng):
    return l.nuevo_estado(AHORA, rng)


def ver_anuncio(estado, motivo, ahora=AHORA):
    r = tienda.pedir_anuncio(estado, motivo, ahora)
    return tienda.cobrar_anuncio(estado, r["boleto"], ahora + r["segundos"])


def falla(fn, *args):
    with pytest.raises(l.JugadaInvalida):
        fn(*args)


# --- anuncios ---

def test_llenar_heladera(estado):
    estado["cargas"] = 3
    assert ver_anuncio(estado, "llenar") == {"motivo": "llenar", "monedas": 0, "visto": True}
    assert estado["cargas"] == c.HELADERA_MAX


def test_no_llena_lo_lleno(estado):
    falla(tienda.pedir_anuncio, estado, "llenar", AHORA)


def test_hay_que_verlo_entero(estado):
    estado["cargas"] = 0
    b = tienda.pedir_anuncio(estado, "llenar", AHORA)["boleto"]
    falla(tienda.cobrar_anuncio, estado, b, AHORA + 2)
    assert estado["cargas"] == 0


def test_boleto_sirve_una_vez(estado):
    estado["cargas"] = 0
    b = tienda.pedir_anuncio(estado, "llenar", AHORA)["boleto"]
    tienda.cobrar_anuncio(estado, b, AHORA + 5)
    estado["cargas"] = 0
    falla(tienda.cobrar_anuncio, estado, b, AHORA + 9)
    for raro in (None, "x", 3, ["a"]):
        falla(tienda.cobrar_anuncio, estado, raro, AHORA + 9)


def test_duplicar_da_monedas_y_no_xp(estado, rng):
    m = estado["misiones"]["lista"][0]
    m["valor"] = m["meta"]
    l.cobrar_mision(estado, estado["misiones"]["dia"], m["id"])
    xp, monedas = estado["xp"], estado["monedas"]
    assert ver_anuncio(estado, "duplicar")["monedas"] == m["monedas"]
    assert estado["monedas"] == monedas + m["monedas"] and estado["xp"] == xp
    falla(tienda.pedir_anuncio, estado, "duplicar", AHORA)


@pytest.mark.parametrize("pago", [False, True])
def test_tope_diario_igual_para_todos(estado, rng, pago):
    if pago:
        tienda.comprar(estado, "sin_anuncios", AHORA)
    for _ in range(c.ANUNCIOS_POR_DIA["llenar"]):
        estado["cargas"] = 0
        assert ver_anuncio(estado, "llenar")["visto"] is not pago
    estado["cargas"] = 0
    falla(tienda.pedir_anuncio, estado, "llenar", AHORA)
    l.poner_al_dia(estado, AHORA + D, rng)
    estado["cargas"] = 0
    ver_anuncio(estado, "llenar", AHORA + D)


# --- tienda ---

@pytest.mark.parametrize("producto", c.PRODUCTOS)
def test_nada_comprable_mueve_el_ranking(estado, producto):
    antes = {k: json.dumps(estado[k]) for k in ("xp", "cargas", "tablero", "pedidos", "monedas")}
    tienda.comprar(estado, producto, AHORA)
    assert antes == {k: json.dumps(estado[k]) for k in antes}
    falla(tienda.comprar, estado, producto, AHORA)


def test_pase_duplica_solo_monedas_y_vence(estado):
    tienda.comprar(estado, "pase", AHORA)
    assert l.vista(estado, AHORA)["tienda"]["pase_dias"] == 30
    assert l.cobrar_racha(estado, AHORA)["monedas"] == 2 * c.PREMIOS_RACHA[0]
    assert estado["xp"] == 0
    despues = AHORA + 30 * D
    assert l.ver_racha(estado, despues)["premio"] == c.PREMIOS_RACHA[0]
    assert "dorada" in estado["adornos"]
    tienda.comprar(estado, "pase", despues)


def test_especial_se_usa_solo_si_es_mio(estado):
    falla(l.usar_adorno, estado, "celeste")
    tienda.comprar(estado, "skin_celeste", AHORA)
    assert estado["puesto"]["parrilla"] == "celeste"
    l.usar_adorno(estado, "azulejo")
    l.usar_adorno(estado, "celeste")
    assert estado["puesto"]["parrilla"] == "celeste"
    assert l.vista(estado, AHORA)["logros"]["adornos_3"]["valor"] == 0


def test_partida_anterior_recibe_tienda(estado, rng):
    del estado["tienda"]
    l.poner_al_dia(estado, AHORA, rng)
    assert l.vista(estado, AHORA)["tienda"]["quedan"] == c.ANUNCIOS_POR_DIA


# --- servidor ---

@pytest.fixture
def ruta(tmp_path):
    return str(tmp_path / "t.db")


@pytest.fixture
def cliente(ruta):
    cl = create_app(ruta, lambda: AHORA, random.Random(1)).test_client()
    cl.post("/api/entrar", json={})
    return cl


def test_compra_queda_como_ingreso_simulado(cliente, ruta):
    assert cliente.post("/api/comprar", json={"producto": "pase", "precio": 1}).status_code == 200
    assert cliente.post("/api/comprar", json={"producto": "pase"}).status_code == 409
    assert cliente.post("/api/comprar", json={"producto": ["pase"]}).status_code == 409
    r = metricas.resumen(base.conectar(ruta), AHORA, 7)
    assert r["ingresos"] == 3999 and r["simulado"] is True
    assert base.conectar(ruta).execute("SELECT puntos FROM usuarios").fetchone()[0] == 0


def test_navegador_no_puede_declarar_anuncio_visto(cliente, ruta):
    cliente.post("/api/evento", json={"tipo": "anuncio_ofrecido", "datos": {"motivo": "llenar"}})
    assert cliente.post("/api/evento", json={"tipo": "anuncio_visto"}).status_code == 400
    assert metricas.resumen(base.conectar(ruta), AHORA, 7)["anuncios"] == {"ofrecidos": 1, "vistos": 0}


def test_instalable(cliente):
    m = cliente.get("/manifest.webmanifest")
    assert m.mimetype == "application/manifest+json"
    assert m.json["name"] == c.NOMBRE and m.json["display"] == "standalone"
    for i in m.json["icons"]:
        assert cliente.get(i["src"]).status_code == 200
    sw = cliente.get("/sw.js").get_data(as_text=True)
    assert "/static/js/juego.js" in sw and "admin" not in sw
    assert cliente.get("/salud").get_data(as_text=True) == "ok"


def test_frena_invitados_en_serie(ruta):
    app = create_app(ruta, lambda: AHORA, random.Random(1))
    codigos = [app.test_client().post("/api/entrar", json={}).status_code
               for _ in range(c.INVITADOS_POR_HORA + 1)]
    assert codigos[-2:] == [200, 429]


def test_detras_de_proxy(ruta, monkeypatch):
    monkeypatch.setenv("PARRILLA_PROXY", "1")
    r = create_app(ruta).test_client().post("/api/entrar", json={}, headers={"X-Forwarded-Proto": "https"})
    assert "Secure" in r.headers["Set-Cookie"] and "Strict-Transport-Security" in r.headers


def test_http_pasa_a_https(ruta, monkeypatch):
    monkeypatch.setenv("PARRILLA_PROXY", "1")
    cl = create_app(ruta).test_client()
    r = cl.get("/?amigo=ABC123", headers={"X-Forwarded-Proto": "http", "Host": "juego.test"})
    assert r.status_code == 308 and r.headers["Location"] == "https://juego.test/?amigo=ABC123"
    assert cl.get("/salud").status_code == 200
    monkeypatch.delenv("PARRILLA_PROXY")
    assert create_app(ruta).test_client().get("/", headers={"X-Forwarded-Proto": "http"}).status_code == 200
