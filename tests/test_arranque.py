"""Que abrir el programa encienda todo. Sin ventana a la vista, sin internet y sin leer el registro de este PC."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from overlay import __main__ as principal
from overlay.ajustes import Ajustes
from overlay.motor import Motor
from overlay.proveedor import Inventado


class Candado:
    libre = True

    def __init__(self, _ruta): ...

    def tryLock(self, _espera):
        return self.libre


@pytest.fixture
def abrir(monkeypatch, tmp_path):
    hechos = []
    monkeypatch.setattr(principal, "AVISOS", tmp_path / "overlay.log")
    monkeypatch.setattr(principal, "QLockFile", Candado)
    monkeypatch.setattr(principal, "Guardadas", lambda: hechos.append("guardadas"))
    monkeypatch.setattr(principal, "crear_proveedor", lambda: hechos.append("web") or Inventado(0))
    monkeypatch.setattr(principal.QMessageBox, "information", lambda *a: hechos.append("aviso"))
    monkeypatch.setattr(principal.QApplication, "exec", lambda *a: 0)
    monkeypatch.setattr(principal.QMessageBox, "question", lambda *a: principal.QMessageBox.StandardButton.No)
    monkeypatch.setattr(principal.Tecla, "tomar", lambda self: None)  # no le quita teclas a este PC
    monkeypatch.setattr(Ajustes, "leer", classmethod(lambda cls: cls(tecla="")))
    monkeypatch.setattr(Ajustes, "guardar", lambda self: None)
    monkeypatch.setattr(Motor, "empezar", lambda self, leer_registro=True: hechos.append(("empezar", leer_registro)))

    def correr(*argumentos):
        if app := principal.QApplication.instance():
            monkeypatch.setattr(principal, "QApplication", type("App", (), {"__new__": lambda cls, _: app}))
        monkeypatch.setattr(principal.sys, "argv", ["overlay", *argumentos])
        return principal.main(), hechos

    return correr


def test_abrir_enciende_el_motor(abrir):
    assert abrir() == (0, ["web", ("empezar", True)])


def test_el_ejemplo_no_usa_la_web(abrir):
    assert abrir("--ejemplo") == (0, [("empezar", False)])


def test_avisa_si_ya_esta_abierto(abrir, monkeypatch):
    monkeypatch.setattr(Candado, "libre", False)
    assert abrir() == (1, ["aviso"])


def test_la_x_cierra_el_programa(abrir):
    from overlay.ventana import Ventana
    abrir("--ejemplo")  # asegura que haya una aplicación
    ventana, hechos = Ventana(Ajustes()), []
    ventana.salir.connect(lambda: hechos.append("salir"))
    ventana._pulsar("cerrar")
    assert hechos == ["salir"] and not ventana.isVisible()
