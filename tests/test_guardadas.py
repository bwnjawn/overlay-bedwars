"""Nicks inventados y base de datos temporal."""
import time
from datetime import datetime, timedelta

from overlay.consultas import Consultas
from overlay.guardadas import Guardadas
from overlay.proveedor import Stats

VIEJA = Stats(2.5, 1.5, 0.4, 87, "Jup", datetime.now() - timedelta(days=5))


class DePrueba:
    inventado = False

    def __init__(self, respuesta):
        self.pedidos, self.respuesta = [], respuesta

    def buscar(self, nick):
        self.pedidos.append(nick)
        return self.respuesta


def consultar(ruta, respuesta, nicks=("Ana",)):
    p = DePrueba(respuesta)
    c = Consultas(p, lambda: None, Guardadas(ruta))
    c.pedir(nicks)
    al_tiro = c.respuesta("Ana")
    c.empezar()
    tope = time.monotonic() + 3
    while any(map(c.buscando, nicks)) and time.monotonic() < tope:
        time.sleep(0.01)
    final = c.respuesta("Ana")
    c.cerrar()
    return al_tiro, final, p.pedidos


def test_recuerda_al_volver_a_abrir(tmp_path):
    nueva = Stats(3, 2, 0.5, None, None)
    assert consultar(tmp_path / "a" / "s.db", nueva) == (None, nueva, ["Ana"])
    assert consultar(tmp_path / "a" / "s.db", None) == (nueva, nueva, [])


def test_las_viejas_se_muestran_y_se_actualizan(tmp_path):
    ruta, nueva = tmp_path / "s.db", Stats(3, 2, 0.5)
    g = Guardadas(ruta)
    g.guardar("Ana", VIEJA)
    g.cerrar()
    assert consultar(ruta, None) == (VIEJA, VIEJA, ["Ana"])  # un "sin datos" no las pisa
    assert consultar(ruta, nueva, ("Ana", "Beto")) == (VIEJA, nueva, ["Beto", "Ana"])  # primero el desconocido


def test_sin_datos_no_se_guarda(tmp_path):
    consultar(tmp_path / "s.db", None)
    assert consultar(tmp_path / "s.db", None)[2] == ["Ana"]


def test_un_archivo_danado_no_detiene_el_overlay(tmp_path):
    (tmp_path / "s.db").write_bytes(b"esto no es una base de datos" * 50)
    nueva = Stats(3, 2, 0.5)
    assert consultar(tmp_path / "s.db", nueva) == (None, nueva, ["Ana"])
