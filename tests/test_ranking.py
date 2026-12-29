import random
import sqlite3

import pytest

from app import COOKIE, create_app
from juego import base, config as c, logica as l, ranking as r

LUNES = 1_798_426_800            # lunes 2026-12-28, 0 h en Argentina
SEMANA = 7 * 86400


@pytest.fixture
def con(tmp_path):
    ruta = str(tmp_path / "r.db")
    base.iniciar(ruta)
    con = base.conectar(ruta)
    yield con
    con.close()


def crear(con, n, liga=0):
    ids = [base.crear_usuario(con, f"t{liga}-{i}", f"J{i}", {"xp": 0}, LUNES) for i in range(n)]
    con.execute(f"UPDATE usuarios SET liga = {liga} WHERE id >= {ids[0]}")
    return ids


def ligas(con, ids):
    return [con.execute("SELECT liga FROM usuarios WHERE id = ?", (i,)).fetchone()[0] for i in ids]


def test_semana_empieza_lunes_argentino():
    assert l.semana(LUNES) == "2026-12-28"
    assert l.semana(LUNES - 1) == "2026-12-21"
    assert l.semana(LUNES + SEMANA - 1) == "2026-12-28"
    assert l.fin_de_semana(LUNES) == SEMANA and l.fin_de_semana(LUNES + SEMANA - 1) == 1


def test_movimientos():
    assert r.movimientos(30) == (5, 5)
    assert r.movimientos(12) == (2, 2)
    assert r.movimientos(1) == (1, 0)
    assert all(sum(r.movimientos(n)) <= n for n in range(1, 31))


def test_grupos_de_treinta(con):
    for i in crear(con, 65):
        r.sumar(con, i, 10, LUNES)
    assert [f[0] for f in con.execute("SELECT miembros FROM grupos ORDER BY id")] == [30, 30, 5]


def test_ligas_no_se_mezclan(con):
    a, b = crear(con, 1, 0), crear(con, 1, 1)
    r.sumar(con, a[0], 5, LUNES)
    r.sumar(con, b[0], 5, LUNES)
    assert con.execute("SELECT COUNT(*) FROM grupos").fetchone()[0] == 2


@pytest.mark.parametrize("liga,esperado", [
    (0, [1] * 5 + [0] * 25), (1, [2] * 5 + [1] * 20 + [0] * 5), (3, [3] * 25 + [2] * 5)])
def test_suben_cinco_bajan_cinco(con, liga, esperado):
    ids = crear(con, 30, liga)
    for pos, i in enumerate(ids):
        r.sumar(con, i, 100 - pos, LUNES + pos)
    r.cerrar_semanas(con, LUNES + SEMANA - 1)
    assert ligas(con, ids) == [liga] * 30
    r.cerrar_semanas(con, LUNES + SEMANA)
    r.cerrar_semanas(con, LUNES + SEMANA)          # repetir no mueve dos veces
    assert ligas(con, ids) == esperado


def test_empate_gana_quien_llego_antes(con):
    a, b = crear(con, 2)
    r.sumar(con, b, 10, LUNES + 1)
    r.sumar(con, a, 10, LUNES + 2)
    for tipo in ("liga", "semana", "global"):
        assert [f["apodo"] for f in r.ver(con, a, tipo, LUNES + 3)["filas"]] == ["J1", "J0"]


def test_semana_nueva_puntos_en_cero(con):
    a, = crear(con, 1)
    r.sumar(con, a, 50, LUNES)
    r.sumar(con, a, 7, LUNES + SEMANA)
    assert r.ver(con, a, "semana", LUNES + SEMANA)["filas"][0]["puntos"] == 7
    assert r.ver(con, a, "global", LUNES + SEMANA)["filas"][0]["puntos"] == 57
    assert r.ver(con, a, "liga", LUNES + SEMANA)["liga"] == 1


def test_aviso_una_sola_vez(con):
    a, = crear(con, 1)
    r.sumar(con, a, 50, LUNES)
    assert r.aviso(con, a) is None
    r.cerrar_semanas(con, LUNES + SEMANA)
    assert r.aviso(con, a) == {"puesto": 1, "resultado": "sube", "liga": "Plata"}
    assert r.aviso(con, a) is None


def test_mi_puesto_fuera_de_los_primeros(con):
    ids = crear(con, 60)
    for pos, i in enumerate(ids):
        r.sumar(con, i, 100 - pos, LUNES)
    for tipo in ("semana", "global"):
        filas = r.ver(con, ids[57], tipo, LUNES)["filas"]
        assert len(filas) == c.FILAS_RANKING + 1
        assert filas[-1]["yo"] and filas[-1]["puesto"] == 58
        assert len(r.ver(con, ids[3], tipo, LUNES)["filas"]) == c.FILAS_RANKING


def test_sin_puntos_no_aparece(con):
    a, = crear(con, 1)
    assert all(r.ver(con, a, t, LUNES)["filas"] == [] for t in ("liga", "semana", "global"))
    with pytest.raises(l.JugadaInvalida):
        r.ver(con, a, "otro", LUNES)


def test_amigos(con):
    a, b, _ = crear(con, 3)
    codigo = {i: con.execute("SELECT codigo FROM usuarios WHERE id = ?", (i,)).fetchone()[0] for i in (a, b)}
    assert r.agregar_amigo(con, a, f" {codigo[b].lower()} ") == "J1"
    r.sumar(con, b, 9, LUNES)
    for yo in (a, b):
        assert [f["apodo"] for f in r.ver(con, yo, "amigos", LUNES)["filas"]] == ["J1", "J0"]
    for malo in (codigo[a], codigo[b], "ZZZ", None, ["x"]):
        with pytest.raises(l.JugadaInvalida):
            r.agregar_amigo(con, a, malo)
    r.quitar_amigo(con, b, codigo[a])
    assert len(r.ver(con, a, "amigos", LUNES)["filas"]) == 1


# --- por la API ---

def test_puntos_solo_por_jugar(tmp_path):
    app = create_app(str(tmp_path / "a.db"), lambda: LUNES, random.Random(2))
    cl = app.test_client()
    cl.post("/api/entrar", json={})
    cl.post("/api/generar", json={"puntos": 999, "xp": 999})
    ver = lambda: cl.post("/api/ranking", json={"tipo": "liga"}).get_json()
    assert ver()["filas"] == []
    e = cl.post("/api/entrar", json={}).get_json()["estado"]
    cl.post("/api/mover", json={"desde": 14, "hasta": 16, "item_desde": "carnes:1", "item_hasta": "carnes:1"})
    listo = e["pedidos"][0]
    cl.post("/api/entregar", json={"pedido": listo["id"], "xp": 999})
    assert [f["puntos"] for f in ver()["filas"]] == [listo["xp"]]
    assert "id" not in ver()["filas"][0] and "codigo" not in ver()["filas"][0]


def test_ritmo_inhumano(tmp_path):
    t = [LUNES]
    app = create_app(str(tmp_path / "b.db"), lambda: t[0], random.Random(2))
    cl = app.test_client()
    cl.post("/api/entrar", json={})
    ida = {"desde": 14, "hasta": 0, "item_desde": "carnes:1", "item_hasta": None}
    vuelta = {**ida, "desde": 0, "hasta": 14}
    codigos = [cl.post("/api/mover", json=(ida, vuelta)[n % 2]).status_code
               for n in range(c.RITMO_MAX + 5)]
    assert codigos == [200] * c.RITMO_MAX + [429] * 5
    t[0] += c.RITMO_VENTANA
    assert cl.post("/api/mover", json=ida).status_code == 200


def test_migra_base_de_fase_2(tmp_path):
    ruta = str(tmp_path / "v.db")
    v = sqlite3.connect(ruta)
    v.executescript("""
        CREATE TABLE usuarios (id INTEGER PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
            apodo TEXT NOT NULL, creado REAL NOT NULL, visto REAL NOT NULL);
        CREATE TABLE partidas (usuario_id INTEGER PRIMARY KEY, estado TEXT NOT NULL, actualizada REAL NOT NULL);
        INSERT INTO usuarios VALUES (1, 'a', 'Coca', 1, 2), (2, 'b', 'Tito', 1, 3);
        INSERT INTO partidas VALUES (1, '{"xp": 308}', 2), (2, '{"xp": 0}', 3);""")
    v.close()
    base.iniciar(ruta)
    base.iniciar(ruta)
    con = base.conectar(ruta)
    filas = con.execute("SELECT puntos, liga, length(codigo) FROM usuarios ORDER BY id").fetchall()
    assert [tuple(f) for f in filas] == [(308, 0, 6), (0, 0, 6)]


@pytest.mark.parametrize("malo", ["Puto", "La Put4", "h d p", "MIÉRDA", "Admin"])
def test_apodo_ofensivo(malo):
    with pytest.raises(l.JugadaInvalida):
        l.limpiar_apodo(malo)


@pytest.mark.parametrize("bueno", ["Diputado", "Conchita", "Ñoqui 29", "Culotte"])
def test_apodo_inocente(bueno):
    assert l.limpiar_apodo(bueno) == bueno
