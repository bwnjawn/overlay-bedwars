"""Con un solo monitor, sobre el juego. Los monitores son simulados."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from overlay import __main__ as principal
from overlay import encima, monitores
from overlay.ajustes import Ajustes
from overlay.motor import Foto, Jugador
from overlay.proveedor import Stats
from overlay.ventana import Ventana

JUEGO, TELE = QRect(0, 0, 1920, 1080), QRect(1920, 0, 1280, 672)
FOTO = Foto(True, 5, 16, tuple(Jugador(f"Rival{i}", "", None, Stats(9 - i, 2, 0.5)) for i in range(5)))


@pytest.fixture
def pantallas(monkeypatch):
    app = QApplication.instance() or QApplication([])
    if app.platformName() != "offscreen":
        pytest.skip("usaría la pantalla real")
    hay = {"tele": None, "jugando": False, "atravesar": [], "subidas": []}
    monkeypatch.setattr(encima, "juego_al_frente", lambda: hay["jugando"])
    monkeypatch.setattr(encima, "atravesar", lambda _, si: hay["atravesar"].append(si))
    monkeypatch.setattr(encima, "subir", hay["subidas"].append)
    monkeypatch.setattr(monitores, "segundo", lambda completo=False: hay["tele"])
    monkeypatch.setattr(monitores, "principal", lambda: JUEGO)
    monkeypatch.setattr(Ajustes, "guardar", lambda self: None)
    return hay


def abrir(**ajustes):
    v = Ventana(Ajustes(**ajustes))
    v.mostrar(FOTO)
    return v


@pytest.mark.parametrize("respuesta", ["preguntar", "no"])
def test_sin_permiso_no_se_muestra_sobre_el_juego(pantallas, respuesta):
    v = abrir(un_monitor=respuesta)
    assert not v.isVisible() and not v.sobre_el_juego


def test_mientras_juegas_el_mouse_la_atraviesa(pantallas):
    pantallas["jugando"] = True
    v = abrir(un_monitor="si")
    assert v.isVisible() and v.atraviesa and pantallas["atravesar"] == [True] and pantallas["subidas"]
    assert not v._vista(v.area()).con_mouse
    assert JUEGO.contains(v.geometry()) and v.x() < 100 and v.y() < 100
    assert v.width() < 450 and v.height() < 200  # chica y solo con tres


def test_fuera_del_juego_se_puede_tocar(pantallas):
    v = abrir(un_monitor="si")
    assert v.sobre_el_juego and not v.atraviesa and v._vista(v.area()).con_mouse and not pantallas["subidas"]
    pantallas["jugando"] = True
    v._mirar_el_juego()
    assert v.atraviesa
    pantallas["jugando"] = False
    v._mirar_el_juego()
    assert not v.atraviesa and pantallas["atravesar"] == [True, False]


def test_lo_que_mueves_ahi_no_cambia_el_segundo_monitor(pantallas):
    v = abrir(un_monitor="si")
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=QPoint(60, 25))
    QTest.mouseMove(v, QPoint(1500, 900))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=QPoint(60, 25))
    assert v.esquina() == "abajo-derecha"
    v._pulsar("minimizar")
    assert v.ajustes == Ajustes(un_monitor="si", encima_esquina="abajo-derecha", encima_minimizada=False)
    v.ajustes.encima_ancho, v.ajustes.encima_tamano = 700, 1.2
    v.original()
    assert (v.ajustes.encima_ancho, v.ajustes.encima_tamano) == (560, 0.7)


def test_con_dos_monitores_nunca_va_sobre_el_juego(pantallas):
    pantallas["tele"], pantallas["jugando"] = TELE, True
    v = abrir(un_monitor="si")
    assert v.isVisible() and not v.sobre_el_juego and not v.atraviesa and not v._mirar.isActive()
    assert TELE.contains(v.geometry())


def test_conectar_y_desconectar_la_tele(pantallas):
    pantallas["jugando"] = True
    v = abrir(un_monitor="si")
    pantallas["tele"] = TELE
    v.acomodar()
    assert v.isVisible() and TELE.contains(v.geometry()) and not v.atraviesa
    pantallas["tele"] = None
    v.acomodar()
    assert v.isVisible() and JUEGO.contains(v.geometry()) and v.atraviesa


@pytest.mark.parametrize("tele, antes, boton, queda, veces", [
    (None, "preguntar", "Yes", "si", 1), (None, "preguntar", "No", "no", 1), (None, "no", "Yes", "no", 0), (TELE, "preguntar", "Yes", "preguntar", 0),
])
def test_pregunta_una_sola_vez(pantallas, monkeypatch, tele, antes, boton, queda, veces):
    pantallas["tele"], preguntas = tele, []
    monkeypatch.setattr(principal.QMessageBox, "question", lambda *a: preguntas.append(1) or principal.QMessageBox.StandardButton[boton])
    ajustes = Ajustes(un_monitor=antes)
    principal.preguntar_un_monitor(ajustes)
    assert (ajustes.un_monitor, len(preguntas)) == (queda, veces)
