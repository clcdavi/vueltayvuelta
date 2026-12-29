import random
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import COOKIE, create_app


class Reloj:
    t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def reloj():
    return Reloj()


@pytest.fixture
def ruta(tmp_path):
    return str(tmp_path / "test.db")


@pytest.fixture
def app(ruta, reloj):
    return create_app(ruta, reloj, random.Random(1))


@pytest.fixture
def cliente(app):
    cl = app.test_client()
    cl.post("/api/entrar", json={})
    return cl


def test_portada(cliente):
    assert cliente.get("/").status_code == 200


def test_invitado_automatico_y_guardado(app, cliente, ruta, reloj):
    r = cliente.post("/api/generar", json={}).get_json()
    # Otro proceso, misma base: la partida sigue.
    otro = create_app(ruta, reloj).test_client()
    otro.set_cookie(COOKIE, cliente.get_cookie(COOKIE).value)
    d = otro.post("/api/entrar", json={}).get_json()
    assert d["estado"]["tablero"] == r["estado"]["tablero"]
    assert d["estado"]["cargas"] == 99


def test_token_no_se_guarda_en_claro(cliente, ruta):
    token = cliente.get_cookie(COOKIE).value
    filas = sqlite3.connect(ruta).execute("SELECT * FROM usuarios").fetchall()
    assert len(filas) == 1 and token not in str(filas)


def test_fusion_por_api(cliente):
    datos = {"desde": 14, "hasta": 16, "item_desde": "carnes:1", "item_hasta": "carnes:1"}
    r = cliente.post("/api/mover", json=datos)
    assert r.get_json()["resultado"] == {"tipo": "fusion", "item": "carnes:2"}
    # Repetir la misma jugada no duplica nada.
    assert cliente.post("/api/mover", json=datos).status_code == 409


def test_partidas_separadas(app, cliente):
    cliente.post("/api/generar", json={})
    otro = app.test_client()
    assert otro.post("/api/entrar", json={}).get_json()["estado"]["cargas"] == 100


def test_sin_sesion_y_formato(app, cliente):
    assert app.test_client().post("/api/generar", json={}).status_code == 401
    assert cliente.post("/api/generar", data="x=1").status_code == 400
    assert cliente.post("/api/generar", json=[1]).status_code == 400


def test_cliente_no_puede_inventar_estado(cliente):
    r = cliente.post("/api/generar", json={"cargas": 999, "monedas": 999, "item": "mate:8"})
    assert r.get_json()["estado"]["monedas"] == 0
    assert cliente.post("/api/entregar", json={"pedido": 99}).status_code == 409


def test_jugadas_simultaneas(app, cliente):
    token = cliente.get_cookie(COOKIE).value

    def uno(_):
        cl = app.test_client()
        cl.set_cookie(COOKIE, token)
        return cl.post("/api/generar", json={}).status_code

    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(uno, range(24))) == {200}
    e = cliente.post("/api/entrar", json={}).get_json()["estado"]
    assert e["cargas"] == 76
    assert sum(x is not None for x in e["tablero"]) == 6 + 24


def test_apodo(cliente):
    assert cliente.post("/api/apodo", json={"apodo": "Ñato"}).get_json()["apodo"] == "Ñato"
    assert cliente.post("/api/entrar", json={}).get_json()["apodo"] == "Ñato"
    assert cliente.post("/api/apodo", json={"apodo": "x"}).status_code == 409
