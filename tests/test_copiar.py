import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # con su propio portapapeles: no toca el tuyo

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from overlay import dibujo
from overlay.ajustes import Ajustes
from overlay.medidas import AIRE, Area
from overlay.motor import Foto, Jugador
from overlay.proveedor import Stats
from overlay.ventana import Ventana


def jugador(nick, fkdr=None):
    return Jugador(nick, "", None, None if fkdr is None else Stats(fkdr, 2.43, 0.537))


FOTO = Foto(True, 5, 16, (jugador("Uno", 5.99), jugador("Dos", 1.0), jugador("Tres")), (jugador("Yo", 2.0),))


@pytest.fixture
def ventana(monkeypatch):
    app = QApplication.instance() or QApplication([])
    if app.platformName() != "offscreen":
        pytest.skip("usaría el portapapeles real")
    monkeypatch.setattr(Ventana, "area", lambda self: Area(0, 0, 800, 800))
    monkeypatch.setattr(Ajustes, "guardar", lambda self: None)
    v = Ventana(Ajustes())
    v.mostrar(FOTO)
    app.clipboard().setText("antes")
    yield v
    v.close()


def fila(n):
    return QPoint(AIRE + 100, AIRE + dibujo.ENCABEZADO + n * dibujo.FILA + 20)


def copiado():
    return QApplication.clipboard().text()


def clic(v, punto):
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=punto)


def test_clic_copia_al_jugador(ventana):
    clic(ventana, fila(0))
    assert copiado() == "Uno kdr 2.4"
    clic(ventana, fila(1))
    assert copiado().startswith("Dos kdr")
    assert ventana._copiados == ("Dos",)


def test_clic_en_tu_equipo(ventana):
    clic(ventana, fila(3) + QPoint(0, dibujo.TITULO_EQUIPO))
    assert copiado().startswith("Yo kdr")


def test_clic_derecho_copia_a_los_peores_con_datos(ventana):
    QTest.mouseClick(ventana, Qt.MouseButton.RightButton, pos=fila(1))
    assert copiado() == "Uno kdr 2.4, Dos kdr 2.4"
    ventana.mostrar(Foto(True, 1, 16, (jugador("Nadie"),)))
    QApplication.clipboard().setText("antes")
    QTest.mouseClick(ventana, Qt.MouseButton.RightButton, pos=fila(0))
    assert copiado() == "antes"


def test_sin_datos_o_fuera_de_la_lista_no_copia(ventana):
    for punto in (fila(2), QPoint(AIRE + 100, AIRE + 20), fila(3) - QPoint(0, 10), QPoint(AIRE + 100, ventana.height() - AIRE - 12)):
        clic(ventana, punto)
        assert copiado() == "antes"


def test_arrastrar_no_copia(ventana):
    QTest.mousePress(ventana, Qt.MouseButton.LeftButton, pos=fila(0))
    QTest.mouseMove(ventana, fila(0) + QPoint(60, 60))
    QTest.mouseRelease(ventana, Qt.MouseButton.LeftButton, pos=fila(0) + QPoint(60, 60))
    assert copiado() == "antes"


def test_si_la_lista_se_reordena_copia_al_que_tocaste(ventana):
    QTest.mousePress(ventana, Qt.MouseButton.LeftButton, pos=fila(0))
    ventana.mostrar(Foto(True, 5, 16, (jugador("Nuevo", 9.0), *FOTO.rivales), FOTO.equipo))
    QTest.mouseRelease(ventana, Qt.MouseButton.LeftButton, pos=fila(0))
    assert copiado().startswith("Uno kdr")


def test_corrido_con_la_rueda():
    v = dibujo.Vista(FOTO, 560, 300, False, corrido=dibujo.FILA)
    assert dibujo.jugador_en(v, dibujo.ENCABEZADO + 5).nick == "Dos"


def test_cabe_en_el_chat():
    assert len(dibujo.para_chat([Jugador("N" * 16, "", None, Stats(9999.9, 9999.9, 1))] * 3)) <= 100
