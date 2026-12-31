"""El menú de los tres puntos y el cambio de teclas. Sin tomar teclas de este PC."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from overlay import dibujo, encima, monitores, opciones
from overlay.ajustes import Ajustes
from overlay.medidas import AIRE
from overlay.opciones import CambiarTeclas, Opciones, nombre_de_tecla, texto_de_ayuda
from overlay.tecla import entender
from overlay.ventana import Ventana


class Tecla:
    """Como la de verdad, pero con las teclas ocupadas de mentira."""
    ocupadas = {"F10"}

    def __init__(self, nombre):
        self.nombre, self.funciona = nombre, False

    def tomar(self):
        self.funciona = self.nombre not in self.ocupadas

    def soltar(self):
        self.funciona = False

    def cambiar(self, nombre):
        self.nombre, self.funciona = nombre, False


@pytest.fixture
def abrir(monkeypatch):
    app = QApplication.instance() or QApplication([])
    if app.platformName() != "offscreen":
        pytest.skip("usaría la pantalla real")
    monkeypatch.setattr(monitores, "principal", lambda: QRect(0, 0, 1920, 1080))
    monkeypatch.setattr(encima, "juego_al_frente", lambda: False)
    monkeypatch.setattr(encima, "atravesar", lambda *a: None)
    monkeypatch.setattr(Ajustes, "guardar", lambda self: None)

    def armar(tele=None, **ajustes):
        monkeypatch.setattr(monitores, "segundo", lambda completo=False: tele)
        v = Ventana(Ajustes(**ajustes))
        return Opciones(v, Tecla("F8"), Tecla("F9"), lambda: None)

    return armar


@pytest.mark.parametrize("ancho", [470, 560, 820])
def test_los_tres_puntos_abren_el_menu(abrir, monkeypatch, ancho):
    pedidos = []
    monkeypatch.setattr(Opciones, "abrir_menu", lambda self, donde: pedidos.append(donde))
    o = abrir(un_monitor="si", encima_ancho=ancho)
    v = o.ventana
    c = dibujo.botones(ancho)["menu"].center() * v._medidas(v.area())[0]
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=QPoint(round(c.x()) + AIRE, round(c.y()) + AIRE))
    assert len(pedidos) == 1


def test_f8_y_f9_con_uno_o_dos_monitores(abrir):
    o = abrir(un_monitor="si")
    assert o.mostrar.funciona and o.copiar.funciona
    o = abrir(tele=QRect(1920, 0, 1280, 672), un_monitor="si")
    assert o.mostrar.funciona and o.copiar.funciona


def test_menu_al_dia(abrir):
    o = abrir(un_monitor="si")
    o._esquinas["abajo-derecha"].trigger()
    o._al_dia()
    assert o.ventana.ajustes.encima_esquina == "abajo-derecha" and o._sobre.isVisible() and "F9" in o._peores.text()
    o._sobre.trigger()
    assert not o.ventana.sobre_el_juego


@pytest.mark.parametrize("acepta, quedan", [(True, ("F6", "Ctrl+F9")), (False, ("F8", "F9"))])
def test_cambiar_teclas(abrir, monkeypatch, acepta, quedan):
    o = abrir(un_monitor="si")

    def exec_(d):
        assert not o.mostrar.funciona and not o.copiar.funciona  # sueltas, para poder apretarlas
        if acepta:
            d.mostrar.setText("F6")
            d.copiar.setText("Ctrl+F9")
            d.accept()
        return d.result()

    monkeypatch.setattr(CambiarTeclas, "exec", exec_)
    o.cambiar_teclas()
    assert (o.mostrar.nombre, o.copiar.nombre) == (o.ventana.ajustes.tecla, o.ventana.ajustes.tecla_copiar) == quedan
    assert o.mostrar.funciona and o.copiar.funciona


def test_tecla_ocupada_o_repetida(abrir):
    o = abrir(un_monitor="si")
    d = CambiarTeclas("F8", "F9", o._probar)
    d.copiar.setText("F8")
    d.accept()
    assert "distintas" in d.problema.text() and not d.result()
    d.copiar.setText("F10")
    d.accept()
    assert "F10" in d.problema.text() and not d.result()
    assert (o.mostrar.nombre, o.copiar.nombre) == ("F8", "F9")


@pytest.mark.parametrize("codigo, mods, nombre, avisa", [
    (0x77, "", "F8", False), (0x42, "ca", "Ctrl+Alt+B", False), (0x2D, "", "Insert", False), (0x61, "", "Num1", False), (0x42, "c", "Ctrl+B", False),
    (0x71, "", "F2", True), (0x42, "", "B", True), (0x56, "c", "Ctrl+V", True), (0x0D, "", "Enter", True), (0x11, "c", "", True),
])
def test_sirve_cualquier_tecla_y_avisa(codigo, mods, nombre, avisa):
    elegida, aviso = nombre_de_tecla(codigo, "c" in mods, "a" in mods, "s" in mods)
    assert (elegida, bool(aviso)) == (nombre, avisa)
    assert not nombre or entender(nombre)


def test_el_cuadro_toma_tambien_tab_y_enter(abrir):
    abrir()
    d = CambiarTeclas("F8", "F9", lambda *a: "")
    for tecla, codigo, nombre in ((Qt.Key.Key_Tab, 0x09, "Tab"), (Qt.Key.Key_Return, 0x0D, "Enter"), (Qt.Key.Key_Escape, 0x1B, "Esc"), (Qt.Key.Key_B, 0x42, "B")):
        QApplication.sendEvent(d.copiar, QKeyEvent(QEvent.Type.KeyPress, tecla, Qt.KeyboardModifier.NoModifier, 0, codigo, 0))
        assert d.copiar.text() == nombre
    d.accept()
    assert d.result()


def test_la_ayuda_usa_tus_ajustes():
    texto = texto_de_ayuda(Ajustes(tecla="F6", fkdr_alto=4.0))
    assert "F6" in texto and "4 o más" in texto and "Por qué se abre Chrome" in texto
