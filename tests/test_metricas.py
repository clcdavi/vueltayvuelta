import csv
import io
import json
import random
import sqlite3

import pytest

from app import create_app
from juego import base, metricas as m

H = 3600
D = 86400
HOY = 1_798_426_800 + 12 * H          # lunes 2026-12-28, 12 h en Argentina
CLAVE = "clave-de-prueba"
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 19_0)"}


class Reloj:
    t = HOY

    def __call__(self):
        return self.t


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def ruta(tmp_path):
    return str(tmp_path / "m.db")


@pytest.fixture
def app(ruta, reloj, monkeypatch):
    monkeypatch.setenv("PARRILLA_ADMIN_CLAVE", CLAVE)
    return create_app(ruta, reloj, random.Random(1))


@pytest.fixture
def con(app, ruta):
    con = base.conectar(ruta)
    yield con
    con.close()


def jugador(app, **datos):
    cl = app.test_client()
    cl.post("/api/entrar", json=datos, headers=UA)
    return cl


def eventos(con, tipo=None):
    return [(f["tipo"], json.loads(f["datos"])) for f in con.execute("SELECT * FROM events ORDER BY id")
            if tipo in (None, f["tipo"])]


# --- registro ---

def test_columnas_pedidas(con):
    assert [f["name"] for f in con.execute("PRAGMA table_info(events)")] == [
        "id", "user_id", "session_id", "tipo", "datos", "fecha"]


def test_recorrido_completo(app, con):
    cl = jugador(app, origen="Instagram", instalada=True)
    cl.post("/api/mover", json={"desde": 14, "hasta": 16, "item_desde": "carnes:1", "item_hasta": "carnes:1"})
    cl.post("/api/entregar", json={"pedido": 1})
    con.execute("UPDATE partidas SET estado = json_set(estado, '$.xp', 49, '$.monedas', 900)")
    cl.post("/api/mover", json={"desde": 20, "hasta": 21, "item_desde": "carnes:1", "item_hasta": "carnes:1"})
    con.execute("UPDATE partidas SET estado = json_set(estado, '$.pedidos[0].items', json('[\"carnes:2\"]'))")
    p = json.loads(con.execute("SELECT estado FROM partidas").fetchone()[0])["pedidos"][0]["id"]
    cl.post("/api/entregar", json={"pedido": p})
    cl.post("/api/adorno", json={"id": "bodegon"})
    cl.post("/api/evento", json={"tipo": "compartir", "datos": {"canal": "menu"}})
    tipos = [t for t, _ in eventos(con)]
    assert tipos == ["sesion_inicio", "instalacion", "fusion", "pedido", "fusion", "pedido",
                     "nivel", "compra", "compartir"]
    assert eventos(con, "instalacion")[0][1] == {"origen": "instagram", "dispositivo": "iPhone"}
    assert eventos(con, "nivel")[0][1] == {"nivel": 2}
    assert eventos(con, "compra")[0][1] == {"producto": "bodegon", "moneda": "monedas", "monto": 50}
    assert len({f[0] for f in con.execute("SELECT session_id FROM events")}) == 1
    assert con.execute("SELECT nivel FROM usuarios").fetchone()[0] == 2


def test_sesion_se_corta_a_la_media_hora(app, con, reloj):
    cl = jugador(app)
    reloj.t += 300
    cl.post("/api/generar", json={})
    reloj.t += 60
    cl.post("/api/salir", json={})
    reloj.t += 29 * 60
    cl.post("/api/generar", json={})
    assert len(eventos(con, "sesion_inicio")) == 1
    reloj.t += 31 * 60
    cl.post("/api/generar", json={})
    assert len(eventos(con, "sesion_inicio")) == 2
    assert eventos(con, "sesion_fin") == [("sesion_fin", {"duracion": 360 + 29 * 60})]


def test_cliente_no_inventa_eventos(app, con):
    cl = jugador(app)
    for tipo in ("compra", "anuncio_visto", "pedido", None, ["error"]):
        assert cl.post("/api/evento", json={"tipo": tipo, "datos": {"monto": 9999}}).status_code == 400
    cl.post("/api/evento", json={"tipo": "error", "datos": {"mensaje": "x" * 999, "lugar": 3, "extra": 1}})
    assert eventos(con, "error")[0][1] == {"mensaje": "x" * 200, "lugar": "3"}
    for _ in range(60):
        cl.post("/api/evento", json={"tipo": "error", "datos": {}})
    assert len(eventos(con, "error")) == m.MAX_POR_SESION


def test_error_del_servidor_queda_anotado(app, con, monkeypatch):
    cl = jugador(app)
    monkeypatch.setattr("juego.logica.generar", lambda *a: 1 / 0)
    assert cl.post("/api/generar", json={}).status_code == 500
    assert eventos(con, "error")[0][1] == {"mensaje": "ZeroDivisionError", "lugar": "servidor /api/generar"}
    assert app.test_client().get("/nada").status_code == 404


def test_sin_datos_personales(app, con):
    jugador(app, origen="<script>Juan Perez</script>")
    todo = str([tuple(f) for f in con.execute("SELECT * FROM events")])
    assert "Mozilla" not in todo and "127.0.0.1" not in todo and "<" not in todo


# --- cálculos ---

def sembrar(con, instalado_hace, activo_en=(), nivel=1):
    """Usuario instalado hace N días, activo en los días +n indicados."""
    n = con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    t = HOY - instalado_hace * D
    u = base.crear_usuario(con, f"s{n}", "X", {"xp": 0}, t)
    con.execute("UPDATE usuarios SET nivel = ? WHERE id = ?", (nivel, u))
    for d in (0, *activo_en):
        m.tocar_sesion(con, u, t + d * D, "Android")
    return u


def test_retencion(con):
    sembrar(con, 8, (1, 7))
    sembrar(con, 8, (1,))
    sembrar(con, 8)
    sembrar(con, 1)                      # su D1 es hoy, que todavía no terminó
    r = {x["dia"]: (x["vuelven"], x["base"]) for x in m.resumen(con, HOY, 30)["retencion"]}
    assert r == {1: (2, 3), 7: (1, 3), 30: (0, 0)}


def test_dau_mau_y_dias_vacios(con):
    sembrar(con, 0)
    sembrar(con, 20, (20,))
    sembrar(con, 40)
    r = m.resumen(con, HOY, 7)
    assert (r["dau"], r["mau"], r["activos"]) == (2, 2, 2)
    assert [d["activos"] for d in r["por_dia"]] == [0] * 6 + [2]
    assert len(m.resumen(con, HOY, 90)["por_dia"]) == 90


def test_dia_cambia_a_medianoche_argentina(con):
    m.tocar_sesion(con, 1, HOY - 12 * H - 1, "Mac")
    m.tocar_sesion(con, 1, HOY - 12 * H, "Mac")
    r = m.resumen(con, HOY, 7)
    assert [d["activos"] for d in r["por_dia"]][-2:] == [1, 1]
    assert r["por_dia"][-2]["sesiones"] == 1 and r["por_dia"][-1]["sesiones"] == 0


def test_duracion_embudo_y_plata(con):
    a = sembrar(con, 1, nivel=3)
    sembrar(con, 1, nivel=1)
    m.tocar_sesion(con, a, HOY - D + 100, "Android")
    for moneda, monto in (("ars", 1500), ("ars", 500), ("monedas", 99999)):
        m.registrar(con, a, "s", "compra", {"producto": "p", "moneda": moneda, "monto": monto}, HOY)
    r = m.resumen(con, HOY, 30)
    assert r["duracion"] == 50 and r["sesiones_usuario"] == 1.0
    assert [x["cantidad"] for x in r["embudo"]] == [2, 1, 1]
    assert r["ingresos"] == 2000


def test_sin_nadie(con):
    r = m.resumen(con, HOY, 30)
    assert r["dau"] == 0 and r["duracion"] is None and r["embudo"] == []


# --- panel ---

def entrar(app, clave=CLAVE):
    cl = app.test_client()
    return cl, cl.post("/admin", data={"clave": clave})


def test_panel_pide_clave(app):
    cl = app.test_client()
    assert cl.get("/admin").status_code == 401
    assert cl.get("/admin/datos").status_code == 401
    assert cl.get("/admin/eventos.csv").status_code == 303
    cl.set_cookie("parrilla_admin", "99999999999.abc", path="/admin")
    assert cl.get("/admin/datos").status_code == 401
    cl.set_cookie("parrilla_admin", "²ñ.ñ", path="/admin")
    assert cl.get("/admin").status_code == 401


def test_entrar_y_salir(app, reloj):
    cl, r = entrar(app)
    assert r.status_code == 303 and "HttpOnly" in r.headers["Set-Cookie"]
    assert cl.get("/admin").status_code == 200
    assert cl.get("/admin/datos?dias=7").get_json()["dias"] == 7
    assert cl.get("/admin/datos?dias=zz").get_json()["dias"] == 30
    reloj.t += 13 * H
    assert cl.get("/admin/datos").status_code == 401
    cl, _ = entrar(app)
    cl.post("/admin/salir")
    assert cl.get("/admin").status_code == 401


def test_frena_adivinadores(app, reloj):
    assert [entrar(app, "mala")[1].status_code for _ in range(6)] == [401] * 5 + [429]
    assert entrar(app)[1].status_code == 429
    reloj.t += 301
    assert entrar(app)[1].status_code == 303


def test_sin_clave_no_hay_panel(app, monkeypatch):
    monkeypatch.delenv("PARRILLA_ADMIN_CLAVE")
    cl, r = entrar(app, "")
    assert r.status_code == 503 and cl.get("/admin").status_code == 503
    assert cl.get("/admin/datos").status_code == 401


def test_csv(app, con):
    jugador(app, origen="amigo")
    m.registrar(con, 1, "=1+1", "error", {"mensaje": "ñandú, \"x\""}, HOY)
    cl, _ = entrar(app)
    leer = lambda u: list(csv.reader(io.StringIO(cl.get(u).get_data(as_text=True).lstrip("\ufeff"))))
    ev = leer("/admin/eventos.csv?dias=7")
    assert ev[0] == ["id", "user_id", "session_id", "tipo", "datos", "fecha"]
    assert ev[-1][2] == "'=1+1" and json.loads(ev[-1][4]) == {"mensaje": "ñandú, \"x\""}
    assert ev[-1][5] == "2026-12-28T12:00:00-03:00"
    d = leer("/admin/diario.csv?dias=7")
    assert len(d) == 8 and d[-1][:3] == ["2026-12-28", "1", "1"]
    assert cl.get("/admin/otro.csv").status_code == 404


def test_migra_jugadores_anteriores(tmp_path):
    ruta = str(tmp_path / "v.db")
    base.iniciar(ruta)
    v = sqlite3.connect(ruta)
    v.executescript("""ALTER TABLE usuarios DROP COLUMN nivel; DROP TABLE dias_activos; DROP TABLE events;
        INSERT INTO usuarios (id, token_hash, apodo, creado, visto, codigo) VALUES (1, 'a', 'Coca', 1798426800, 1798513200, 'AAAAAA');
        INSERT INTO partidas VALUES (1, '{"xp": 700}', 0);""")
    v.close()
    base.iniciar(ruta)
    base.iniciar(ruta)
    con = base.conectar(ruta)
    assert con.execute("SELECT nivel FROM usuarios").fetchone()[0] == 4
    assert [f[0] for f in con.execute("SELECT dia FROM dias_activos ORDER BY dia")] == ["2026-12-28", "2026-12-29"]
    assert eventos(con) == [("instalacion", {"origen": "sin dato"})]
