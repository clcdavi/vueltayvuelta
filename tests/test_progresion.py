import copy
import json
import random

import pytest

from juego import config as c
from juego import logica as l

DIA = 86400
MEDIODIA = 1_800_000_000 // DIA * DIA + 15 * 3600     # 12:00 en Argentina


@pytest.fixture
def rng():
    return random.Random(5)


@pytest.fixture
def estado(rng):
    return l.nuevo_estado(MEDIODIA, rng)


def xp_de_nivel(nivel):
    return sum(l.xp_para_subir(n) for n in range(1, nivel))


def falla(codigo, fn, *args):
    antes = copy.deepcopy(args[0])
    with pytest.raises(l.JugadaInvalida) as err:
        fn(*args)
    assert err.value.codigo == codigo and args[0] == antes


# --- cadenas por nivel ---

@pytest.mark.parametrize("nivel,cadenas", [
    (1, ["carnes"]), (2, ["carnes", "panaderia"]), (3, ["carnes", "panaderia"]),
    (4, ["carnes", "panaderia", "mate"])])
def test_cadenas_por_nivel(estado, rng, nivel, cadenas):
    estado["xp"] = xp_de_nivel(nivel)
    assert l.cadenas_activas(estado) == cadenas
    estado["pedidos"] = []
    l.completar_pedidos(estado, rng)
    pedidas = {l.partir(i)[0] for p in estado["pedidos"] for i in p["items"]}
    estado["tablero"] = [None] * c.CELDAS
    salidas = {l.partir(l.generar(estado, MEDIODIA, rng)["item"])[0] for _ in range(40)}
    assert pedidas <= set(cadenas) and salidas == set(cadenas)


# --- partidas de la Fase 1 ---

def test_migra_partida_vieja(rng):
    vieja = {
        "tablero": ["mate:3"] + [None] * 41, "cargas": 50, "cargas_desde": MEDIODIA,
        "monedas": 40, "xp": 60, "proximo_pedido": 9,
        "pedidos": [{"id": n, "cliente": "rosa", "items": ["mate:1"], "monedas": 5, "xp": 4}
                    for n in (6, 7, 8)]}
    l.poner_al_dia(vieja, MEDIODIA, rng)
    assert l.cadenas_activas(vieja) == list(c.CADENAS)
    assert (vieja["monedas"], vieja["xp"], vieja["progreso"]["pedidos"]) == (40, 60, 5)
    assert l.ver_logros(vieja)["mate_8"]["valor"] == 3
    antes = copy.deepcopy(vieja)
    l.poner_al_dia(vieja, MEDIODIA, rng)
    assert vieja == antes
    json.dumps(l.vista(vieja, MEDIODIA))


# --- misiones ---

def test_tres_misiones_que_duran_un_dia(estado, rng):
    primeras = copy.deepcopy(estado["misiones"])
    assert len(primeras["lista"]) == 3
    l.poner_al_dia(estado, MEDIODIA + 11 * 3600, rng)
    assert estado["misiones"] == primeras
    l.poner_al_dia(estado, MEDIODIA + 12 * 3600, rng)      # medianoche argentina
    assert estado["misiones"]["dia"] != primeras["dia"]


def poner_misiones(estado, *lista):
    estado["misiones"]["lista"] = [
        {"id": i, "valor": 0, "cobrada": False, "monedas": 40, "xp": 60, **m}
        for i, m in enumerate(lista)]
    return estado["misiones"]["lista"]


def test_misiones_cuentan_lo_que_dicen(estado, rng):
    m = poner_misiones(
        estado, {"tipo": "fusionar", "meta": 5}, {"tipo": "fusionar", "meta": 5, "cadena": "mate"},
        {"tipo": "crear", "meta": 2, "nivel": 2}, {"tipo": "crear", "meta": 2, "nivel": 3},
        {"tipo": "sacar", "meta": 5}, {"tipo": "entregar", "meta": 5}, {"tipo": "monedas", "meta": 25})
    l.mover(estado, 14, 16, "carnes:1", "carnes:1")
    l.generar(estado, MEDIODIA, rng)
    estado["pedidos"][0].update(items=["carnes:2"], monedas=30)
    l.entregar(estado, estado["pedidos"][0]["id"], rng)
    assert [x["valor"] for x in m] == [1, 0, 1, 0, 1, 1, 25]


def test_cobrar_mision_una_vez(estado):
    m = poner_misiones(estado, {"tipo": "sacar", "meta": 2})[0]
    hoy = estado["misiones"]["dia"]
    falla("mision", l.cobrar_mision, estado, hoy, 0)
    m["valor"] = 2
    falla("mision", l.cobrar_mision, estado, "2020-01-01", 0)
    falla("mision", l.cobrar_mision, estado, hoy, 9)
    assert l.cobrar_mision(estado, hoy, 0) == {
        "tipo": "sacar", "monedas": 40, "xp": 60, "subio_nivel": True}
    assert (estado["monedas"], estado["xp"]) == (40, 60)
    falla("mision", l.cobrar_mision, estado, hoy, 0)


# --- racha ---

def test_racha_siete_dias_y_vuelta(estado):
    premios = [l.cobrar_racha(estado, MEDIODIA + d * DIA)["monedas"] for d in range(8)]
    assert premios == c.PREMIOS_RACHA + [c.PREMIOS_RACHA[0]]
    assert estado["racha"]["dias"] == 8 and estado["progreso"]["racha"] == 8


def test_racha_una_por_dia(estado):
    l.cobrar_racha(estado, MEDIODIA)
    falla("racha", l.cobrar_racha, estado, MEDIODIA + 3600)
    falla("racha", l.cobrar_racha, estado, MEDIODIA - DIA)
    assert l.ver_racha(estado, MEDIODIA) == {"dias": 1, "cobrada": True, "lugar": 0, "premio": 20}


def test_racha_se_corta(estado):
    l.cobrar_racha(estado, MEDIODIA)
    l.cobrar_racha(estado, MEDIODIA + DIA)
    assert l.ver_racha(estado, MEDIODIA + 3 * DIA)["dias"] == 0
    assert l.cobrar_racha(estado, MEDIODIA + 3 * DIA) == {"monedas": 20, "dias": 1}
    assert estado["progreso"]["racha"] == 2


# --- logros ---

def test_logro_se_cobra_una_vez(estado):
    falla("logro", l.cobrar_logro, estado, "fusion_1")
    l.mover(estado, 14, 16, "carnes:1", "carnes:1")
    assert l.ver_logros(estado)["fusion_1"] == {"valor": 1, "cobrado": False}
    l.cobrar_logro(estado, "fusion_1")
    assert estado["monedas"] == 10
    falla("logro", l.cobrar_logro, estado, "fusion_1")
    falla("logro", l.cobrar_logro, estado, "nada")
    falla("logro", l.cobrar_logro, estado, ["x"])


def test_todos_los_logros_son_alcanzables(estado):
    estado["progreso"] = {"fusiones": 9999, "pedidos": 9999, "racha": 99}
    estado["xp"] = xp_de_nivel(25)
    estado["descubiertos"] = [l.armar(x, n) for x in c.CADENAS for n in range(1, 9)]
    estado["adornos"] = list(c.ADORNOS)
    for i in c.LOGROS:
        l.cobrar_logro(estado, i)


# --- adornos ---

def test_comprar_y_poner_adorno(estado):
    falla("adorno", l.usar_adorno, estado, "hierro")            # falta nivel
    estado["xp"] = xp_de_nivel(3)
    falla("adorno", l.usar_adorno, estado, "hierro")            # falta plata
    estado["monedas"] = 200
    assert l.usar_adorno(estado, "hierro")["comprado"]
    assert estado["monedas"] == 50 and estado["puesto"]["parrilla"] == "hierro"
    l.usar_adorno(estado, "azulejo")
    assert not l.usar_adorno(estado, "hierro")["comprado"]
    assert estado["monedas"] == 50
    falla("adorno", l.usar_adorno, estado, "nada")


# --- arranque ---

def test_primer_pedido_ensena_a_juntar(estado, rng):
    p = estado["pedidos"][0]
    assert p["cliente"] == "rosa" and p["items"] == ["carnes:2"]
    assert len({x["cliente"] for x in estado["pedidos"]}) == 3
    l.mover(estado, 14, 16, "carnes:1", "carnes:1")
    assert l.entregar(estado, p["id"], rng)["monedas"] == 10


def test_parrilla_nueva_llega_a_partidas_de_fase_2(estado, rng):
    estado["adornos"].remove("brasas")
    estado["puesto"]["parrilla"] = "azulejo"
    l.poner_al_dia(estado, MEDIODIA, rng)
    assert estado["puesto"]["parrilla"] == "brasas" and "azulejo" in estado["adornos"]
    l.usar_adorno(estado, "azulejo")
    l.poner_al_dia(estado, MEDIODIA, rng)
    assert estado["puesto"]["parrilla"] == "azulejo"
