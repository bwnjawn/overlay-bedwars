"""La lectura del perfil, con páginas inventadas. No se conecta a internet."""
import pytest

from overlay.proveedor import Reintentar
from overlay.web import parsear_perfil

DATOS = {"Victorias": "1.234", "Nivel": "87", "Partidas jugadas": "2.468", "Asesinatos": "3.000", "Muertes": "1.500", "Asesinatos finales": "90", "Muertes finales": "30"}


def juego(nombre, datos):
    filas = "".join(f'<div class="Stat"><p class="Stat__Name">{k}</p><p class="Stat__Value">{v}</p></div>' for k, v in datos.items())
    return f'<div class="GameCard" data-game="x"><h3 class="GameCard__Title">{nombre}</h3><div data-panel="total">{filas}</div><div data-panel="mes">{filas.replace("90", "1")}</div></div>'


def perfil(*juegos):
    return f'<div class="Profile"><span class="NameTag__Prefix">[<span>Jup</span>]</span>{"".join(juegos)}</div>'


def test_perfil():
    s = parsear_perfil(perfil(juego("SkyWars", {"Asesinatos finales": "999"}), juego("BedWars", DATOS)))
    assert (s.fkdr, s.kdr, s.victorias, s.nivel, s.rango) == (3, 2, 0.5, 87, "Jup")


def test_sin_muertes_no_da_error():
    assert parsear_perfil(perfil(juego("BedWars", DATOS | {"Muertes finales": "0"}))).fkdr == 90


def test_sin_datos():
    assert parsear_perfil(perfil(juego("SkyWars", DATOS))) is None
    assert parsear_perfil("<p>Jugador no encontrado</p>") is None


@pytest.mark.parametrize("html, motivo", [
    (perfil(juego("SkyWars", DATOS)), "muestra ['skywars']"),
    (perfil(juego("BedWars", {"Otra cosa": "5"})), "{'otra cosa': '5'}"),
    ("<p>Jugador no encontrado</p>", "no existe"),
])
def test_anota_por_que_no_hay_datos(html, motivo, caplog):
    assert parsear_perfil(html, "https://ejemplo.test/jugador/Ana") is None
    assert "/jugador/Ana" in caplog.text and motivo in caplog.text


def test_pagina_inesperada():
    with pytest.raises(Reintentar):
        parsear_perfil("<p>En mantenimiento</p>")
