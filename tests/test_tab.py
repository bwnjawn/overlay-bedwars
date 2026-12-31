"""Listas de Tab dibujadas con una letra propia de la prueba. Todos los nicks son inventados."""
import json
import random
import zipfile

import numpy as np
import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from overlay import letras, tab
from overlay.capturas import Capturas
from overlay.mensajes import Empieza, Entra, Usuario
from overlay.sala import Sala
from overlay.tab import EnTab

JUP, SAT, BLANCO, OSCURO = (85, 255, 255), (170, 0, 170), (255, 255, 255), (85, 85, 85)


def hoja_de_letras() -> np.ndarray:
    """Letras de 5 × 7 con puntos al azar, siempre los mismos: todas distintas, y con la primera columna usada."""
    azar, hoja = random.Random(4), np.zeros((128, 128, 4), np.uint8)
    for c in letras.CARACTERES:
        fila, columna = divmod(ord(c), 16)
        puntos = np.array([[azar.random() < 0.5 for _ in range(5)] for _ in range(7)])
        puntos[0, 0] = puntos[6, 4] = True
        hoja[fila * 8:fila * 8 + 7, columna * 8:columna * 8 + 5][puntos] = 255
    return hoja


HOJA = hoja_de_letras()


def a_imagen(m: np.ndarray) -> QImage:
    m = np.ascontiguousarray(m)
    return QImage(m.tobytes(), m.shape[1], m.shape[0], m.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()


def a_png(m: np.ndarray) -> bytes:
    b = QBuffer()
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    a_imagen(m).save(b, "PNG")
    return bytes(b.data())


def captura(filas, escala=2, fondo=(130, 175, 255), x0=430, y0=22, hoja=HOJA) -> np.ndarray:
    im = np.full((600, 1000, 4), 255, np.uint8)
    im[..., :3] = fondo
    n = hoja.shape[0] // 16

    def escribir(x, y, texto, color):
        for c in texto:
            if c != " ":
                fila, columna = divmod(ord(c), 16)
                g = hoja[fila * n:fila * n + n, columna * n:columna * n + n, 3] > 0
                ancho = (int(np.flatnonzero(g.any(0))[-1]) + 1) * 8 / n
                g = np.kron(g, np.ones((escala * 8 // n,) * 2, bool))
                for d, k in ((escala, 0.25), (0, 1)):
                    im[y + d:y + d + g.shape[0], x + d:x + d + g.shape[1], :3][g] = np.array(color) * k
            x += int((4 if c == " " else ancho + 1) * escala)
        return x

    for i, (nick, rango, color) in enumerate(filas):
        x, y = x0, y0 + i * 9 * escala
        if rango:
            x = escribir(x, y, "[", OSCURO)
            x = escribir(x, y, rango, color)
            x = escribir(x, y, "] ", OSCURO)
        escribir(x, y, nick, color)
    return im


SALA = [("YoMismo", "Jup", JUP), ("Ana_1", None, BLANCO), ("Beto", "Sat", SAT), ("12345", None, BLANCO)]
ESPERADO = [EnTab(n, r) for n, r, _ in SALA]
LETRA = {e: letras.armar(a_png(HOJA), e) for e in (1, 2, 3)}


@pytest.mark.parametrize("escala", [1, 2, 3])
@pytest.mark.parametrize("fondo", [(0, 0, 0), (130, 175, 255), (255, 255, 255)])
def test_lee_la_lista(escala, fondo):
    assert tab.leer(captura(SALA, escala, fondo), LETRA[escala], "YoMismo") == ESPERADO


def test_no_es_mi_lista():
    assert tab.leer(captura(SALA), LETRA[2], "Otro") == []
    assert tab.leer(captura([]), LETRA[2], "YoMismo") == []


def test_lo_que_no_calza_se_descarta():
    im = captura(SALA)
    im[22 + 18:22 + 18 + 14, 440:450, :3] = 90  # algo tapa parte de Ana_1
    assert tab.leer(im, LETRA[2], "YoMismo") == [j for j in ESPERADO if j.nick != "Ana_1"]


def test_letra_de_ancho_impar():
    """Una k de 9 puntos en un paquete de 16: la letra siguiente empieza a 11, no a 12."""
    hoja = np.kron(HOJA, np.ones((2, 2, 1), np.uint8))
    fila, columna = divmod(ord("k"), 16)
    hoja[fila * 16:fila * 16 + 16, columna * 16 + 9] = 0
    filas = [("YoMismo", None, BLANCO), ("Kika_kk", None, BLANCO)]
    assert [j.nick for j in tab.leer(captura(filas, hoja=hoja), letras.armar(a_png(hoja), 2), "YoMismo")] == ["YoMismo", "Kika_kk"]


def en_partida(*equipo):
    s = en_espera(4)
    s.recibir(Empieza())
    s.equipo.update(equipo)
    return s


def test_equipo_por_el_color():
    s = en_partida()
    assert s.tab([EnTab("YoMismo", None, JUP), EnTab("Ana_1", None, JUP), EnTab("Beto", None, SAT)])
    assert s.equipo == {"Ana_1"} and set(s.nicks) == {"Fantasma", "Ana_1", "Beto"}


def test_equipo_no_contradice_al_chat():
    s = en_partida("Beto")
    assert s.tab([EnTab("YoMismo", None, JUP), EnTab("Ana_1", None, JUP), EnTab("Beto", None, SAT)])
    assert s.equipo == {"Beto"}


def test_lee_el_color_del_equipo():
    im = captura([("YoMismo", None, JUP), ("Ana_1", None, SAT)])
    for i, color in enumerate((JUP, SAT)):
        # la inicial del equipo, con su sombra
        im[24 + i * 18:34 + i * 18, 414:420, :3] = np.array(color) // 4
        im[22 + i * 18:32 + i * 18, 412:418, :3] = color
    assert tab.leer(im, LETRA[2], "YoMismo") == [EnTab("YoMismo", None, JUP), EnTab("Ana_1", None, SAT)]


def en_espera(jugadores):
    s = Sala()
    s.recibir(Usuario("YoMismo"))
    s.recibir(Entra("YoMismo", True, jugadores - 1, 16))
    s.recibir(Entra("Fantasma", True, jugadores, 16))
    return s


def test_sala_completa_y_quita_a_quien_se_fue():
    s = en_espera(4)
    assert s.tab(ESPERADO)
    assert list(s.nicks) == ["Ana_1", "Beto", "12345"]
    assert s.conocidos["Beto"] == ("Sat", None) and "Ana_1" not in s.conocidos


def test_sala_si_faltan_no_quita_a_nadie():
    s = en_espera(9)
    assert s.tab(ESPERADO)
    assert list(s.nicks) == ["Fantasma", "Ana_1", "Beto", "12345"]


def test_sala_no_acepta_otra_lista():
    s = en_espera(4)
    assert not s.tab([EnTab("Ana_1", None)])  # no estoy
    assert not s.tab([EnTab("YoMismo", None), *(EnTab(f"Lobby{i}", None) for i in range(20))])  # el lobby
    assert not Sala(yo="YoMismo").tab([EnTab("YoMismo", None)])  # no estoy en una sala
    assert list(s.nicks) == ["Fantasma"]


@pytest.mark.parametrize("limpiar, sirve, borradas", [(True, True, 1), (True, False, 0), (False, True, 0)])
def test_a_la_papelera_solo_la_que_sirvio(tmp_path, monkeypatch, limpiar, sirve, borradas):
    hechas = []
    monkeypatch.setattr("overlay.capturas.a_la_papelera", hechas.append)
    monkeypatch.setattr(Capturas, "_leer", lambda self, ruta, yo: [])
    (tmp_path / "screenshots").mkdir()
    c = Capturas(lambda: (7, "YoMismo"), lambda sala, lista: sirve, tmp_path, limpiar)
    (tmp_path / "screenshots" / "nueva.png").write_bytes(b"")
    c.revisar()
    assert len(hechas) == borradas


def test_capturas_nuevas(tmp_path):
    (tmp_path / "screenshots").mkdir()
    (tmp_path / "resourcepacks").mkdir()
    with zipfile.ZipFile(tmp_path / "resourcepacks" / "§aMío.zip", "w") as z:
        z.writestr(letras.EN_EL_PAQUETE, a_png(HOJA))
    (tmp_path / "options.txt").write_bytes(f'guiScale:2\nresourcePacks:{json.dumps(["§aMío.zip"], ensure_ascii=False)}\n'.encode("cp1252"))
    a_imagen(captura(SALA)).save(str(tmp_path / "screenshots" / "vieja.png"))
    leidas = []
    c = Capturas(lambda: (7, "YoMismo"), lambda sala, lista: leidas.append((sala, lista)), tmp_path)
    c.revisar()
    assert leidas == []
    nueva = tmp_path / "screenshots" / "nueva.png"
    a_imagen(captura(SALA)).save(str(nueva))
    c.revisar()
    c.revisar()
    assert leidas == [(7, ESPERADO)] and nueva.exists()


def test_escala_automatica():
    assert [letras.escala_de_interfaz({"guiScale": g}, 1920, 1080) for g in ("0", "2", "9")] == [4, 2, 4]
    assert letras.escala_de_interfaz({}, 854, 480) == 2
