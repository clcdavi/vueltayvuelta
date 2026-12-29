import copy
import random

import pytest

from juego import config as c
from juego import logica as l


@pytest.fixture
def rng():
    return random.Random(7)


@pytest.fixture
def estado(rng):
    e = l.nuevo_estado(1000, rng)
    e["tablero"] = [None] * c.CELDAS
    return e


def falla(codigo, fn, *args):
    """La jugada se rechaza y no toca el estado."""
    antes = copy.deepcopy(args[0])
    with pytest.raises(l.JugadaInvalida) as err:
        fn(*args)
    assert err.value.codigo == codigo
    assert args[0] == antes


def test_catalogo():
    assert (c.COLUMNAS, c.FILAS) == (6, 7)
    assert len(c.CADENAS) == 3
    assert all(len(n) == 8 for n in c.CADENAS.values())


# --- fusión ---

@pytest.mark.parametrize("cadena", c.CADENAS)
@pytest.mark.parametrize("nivel", range(1, 8))
def test_fusiona_iguales(estado, cadena, nivel):
    item = l.armar(cadena, nivel)
    estado["tablero"][0] = estado["tablero"][41] = item
    r = l.mover(estado, 0, 41, item, item)
    assert r == {"tipo": "fusion", "item": l.armar(cadena, nivel + 1)}
    assert estado["tablero"][0] is None
    assert estado["tablero"][41] == l.armar(cadena, nivel + 1)


def test_nivel_maximo_no_fusiona(estado):
    estado["tablero"][0] = estado["tablero"][1] = "mate:8"
    assert l.mover(estado, 0, 1, "mate:8", "mate:8")["tipo"] == "intercambio"
    assert estado["tablero"][:2] == ["mate:8", "mate:8"]


def test_distintos_se_intercambian(estado):
    estado["tablero"][0], estado["tablero"][1] = "carnes:1", "mate:1"
    assert l.mover(estado, 0, 1, "carnes:1", "mate:1")["tipo"] == "intercambio"
    assert estado["tablero"][:2] == ["mate:1", "carnes:1"]


def test_mueve_a_celda_vacia(estado):
    estado["tablero"][0] = "carnes:1"
    assert l.mover(estado, 0, 5, "carnes:1", None)["tipo"] == "movimiento"
    assert estado["tablero"][0] is None and estado["tablero"][5] == "carnes:1"


@pytest.mark.parametrize("desde,hasta", [
    (-1, 0), (0, 42), ("0", 1), (None, 1), (0, 1.0), (True, 0), ([], 0)])
def test_celdas_invalidas(estado, desde, hasta):
    estado["tablero"][0] = "carnes:1"
    falla("celda", l.mover, estado, desde, hasta, "carnes:1", None)


def test_rechaza_jugadas_tramposas(estado):
    estado["tablero"][0], estado["tablero"][1] = "carnes:1", "carnes:2"
    falla("movimiento", l.mover, estado, 0, 0, "carnes:1", "carnes:1")
    falla("movimiento", l.mover, estado, 9, 0, None, "carnes:1")
    falla("desincronizado", l.mover, estado, 0, 1, "carnes:2", "carnes:2")
    falla("desincronizado", l.mover, estado, 0, 1, "carnes:1", None)


# --- heladera ---

def test_generar_gasta_carga(estado, rng):
    r = l.generar(estado, 1000, rng)
    assert estado["cargas"] == 99
    assert estado["tablero"][r["celda"]] == r["item"]
    assert l.partir(r["item"])[1] in (1, 2)


def test_recarga_cada_seis_segundos(estado):
    estado.update(cargas=10, cargas_desde=1000)
    l.recargar(estado, 1005.9)
    assert estado["cargas"] == 10
    l.recargar(estado, 1006)
    assert estado["cargas"] == 11
    l.recargar(estado, 1021)          # 15 s: dos cargas, sobran 3 s
    assert (estado["cargas"], estado["cargas_desde"]) == (13, 1018)


def test_recarga_tope_y_reloj_atrasado(estado):
    estado.update(cargas=98, cargas_desde=1000)
    l.recargar(estado, 500)
    assert estado["cargas"] == 98
    l.recargar(estado, 999999)
    assert (estado["cargas"], estado["cargas_desde"]) == (100, 999999)


def test_heladera_llena_no_acumula_tiempo(estado, rng):
    l.generar(estado, 5000, rng)
    assert l.vista(estado, 5000)["proxima_carga"] == 6
    assert l.vista(estado, 5005)["cargas"] == 99


def test_heladera_vacia(estado, rng):
    estado.update(cargas=0, cargas_desde=1000)
    falla("sin_cargas", l.generar, estado, 1001, rng)


def test_tablero_lleno(estado, rng):
    estado["tablero"] = ["mate:8"] * c.CELDAS
    falla("tablero_lleno", l.generar, estado, 1000, rng)


# --- experiencia ---

def test_formula_xp():
    assert [l.xp_para_subir(n) for n in (1, 2, 4, 9)] == [50, 141, 400, 1350]


def test_progreso():
    assert l.progreso(0) == (1, 0, 50)
    assert l.progreso(49) == (1, 49, 50)
    assert l.progreso(50) == (2, 0, 141)
    assert l.progreso(191) == (3, 0, l.xp_para_subir(3))


# --- pedidos ---

def test_tres_pedidos_con_clientes_distintos(estado):
    assert len(estado["pedidos"]) == 3
    assert len({p["cliente"] for p in estado["pedidos"]}) == 3


@pytest.mark.parametrize("nivel", [1, 2, 5, 12, 60])
def test_pedidos_siempre_posibles(nivel, rng):
    for n in range(200):
        p = l.crear_pedido(n, nivel, rng)
        assert 1 <= len(p["items"]) <= 2
        for item in p["items"]:
            cadena, nv = l.partir(item)
            assert cadena in c.CADENAS and 1 <= nv <= l.nivel_max_pedido(nivel)
        assert p["monedas"] > 0 and p["xp"] > 0


def test_entregar_paga_y_repone(estado, rng):
    estado["pedidos"][1] = {"id": 77, "cliente": "rosa", "monedas": 30, "xp": 60,
                            "items": ["carnes:2", "carnes:2"]}
    otros = [estado["pedidos"][0]["id"], estado["pedidos"][2]["id"]]
    estado["tablero"][3] = estado["tablero"][4] = estado["tablero"][5] = "carnes:2"
    r = l.entregar(estado, 77, rng)
    assert r["celdas"] == [3, 4] and r["subio_nivel"]
    assert estado["tablero"][3:6] == [None, None, "carnes:2"]
    assert (estado["monedas"], estado["xp"]) == (30, 60)
    assert [estado["pedidos"][0]["id"], estado["pedidos"][2]["id"]] == otros
    assert len({p["id"] for p in estado["pedidos"]}) == 3
    falla("pedido", l.entregar, estado, 77, rng)


def test_entregar_incompleto(estado, rng):
    estado["pedidos"][0]["items"] = ["carnes:2", "carnes:2"]
    estado["tablero"][3] = "carnes:2"
    falla("faltan_items", l.entregar, estado, estado["pedidos"][0]["id"], rng)


# --- partida larga ---

def test_partida_simulada_no_se_traba():
    """Un jugador simple progresa durante 6000 jugadas sin trabarse."""
    rng = random.Random(3)
    ahora = 0
    e = l.nuevo_estado(ahora, rng)
    for _ in range(6000):
        listo = next((p for p in e["pedidos"] if all(
            e["tablero"].count(i) >= p["items"].count(i) for i in p["items"])), None)
        if listo:
            l.entregar(e, listo["id"], rng)
            continue
        vistos, par = {}, None
        for i, item in enumerate(e["tablero"]):
            if item is None or l.partir(item)[1] == 8:
                continue
            if item in vistos:
                par = (vistos[item], i, item, item)
                break
            vistos[item] = i
        lleno = None not in e["tablero"]
        if par and (lleno or rng.random() < .7):
            l.mover(e, *par)
        else:
            assert not lleno, "tablero trabado"
            ahora += 6
            l.generar(e, ahora, rng)
        assert 0 <= e["cargas"] <= 100
    assert l.progreso(e["xp"])[0] >= 5


# --- apodo ---

def test_apodo():
    assert l.limpiar_apodo("  Ñato   10 ") == "Ñato 10"
    for malo in ("ab", "x" * 17, "<b>hola</b>", None, 5):
        with pytest.raises(l.JugadaInvalida):
            l.limpiar_apodo(malo)
