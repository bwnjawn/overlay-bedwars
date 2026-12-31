"""Vigila la carpeta de capturas de Minecraft y lee la lista de Tab de cada una nueva.

Si se leyó bien, puede mandarla a la papelera de Windows. Las demás no las toca.
"""
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QFile
from PySide6.QtGui import QImage

from . import letras, tab

REVISAR = 0.25
PACIENCIA = 3  # segundos que se espera a que el juego termine de escribir la imagen


def a_la_papelera(ruta: Path):
    archivo = QFile(str(ruta))
    if not archivo.moveToTrash():
        logging.warning("No se pudo mandar una captura a la papelera: %s", archivo.errorString())


class Capturas:
    def __init__(self, donde_estoy: Callable[[], tuple[int, str] | None], al_leer: Callable[[int, list[tab.EnTab]], bool], carpeta: Path | None = None, limpiar: bool = False):
        """donde_estoy: número de sala y tu nick, o nada si no estás en una. al_leer: devuelve si la lista sirvió."""
        self._donde_estoy, self._al_leer = donde_estoy, al_leer
        self._limpiar = limpiar
        self._minecraft = carpeta or letras.carpeta_de_minecraft()
        self._carpeta = self._minecraft / "screenshots"
        self._parar = threading.Event()
        self._fecha, self._vistas = 0, self._listar()  # las de antes no cuentan
        self._hilo = threading.Thread(target=self._vigilar, name="capturas", daemon=True)

    def empezar(self):
        self._hilo.start()

    def cerrar(self):
        self._parar.set()

    def _listar(self) -> set[str]:
        try:
            return {r.name for r in self._carpeta.glob("*.png")}
        except OSError:
            return set()

    def _vigilar(self):
        while not self._parar.wait(REVISAR):
            try:
                self.revisar()
            except Exception:
                logging.exception("No se pudo leer una captura")

    def revisar(self):
        try:
            fecha = self._carpeta.stat().st_mtime_ns  # cambia cuando aparece un archivo
        except OSError:
            return
        if fecha == self._fecha:
            return
        self._fecha = fecha
        ahora = self._listar()
        nuevas, self._vistas = sorted(ahora - self._vistas), ahora
        aqui = self._donde_estoy()
        if nuevas and aqui:
            ruta = self._carpeta / nuevas[-1]
            if self._al_leer(aqui[0], self._leer(ruta, aqui[1])) and self._limpiar:
                a_la_papelera(ruta)

    def _leer(self, ruta: Path, yo: str) -> list[tab.EnTab]:
        tope = time.monotonic() + PACIENCIA
        while (imagen := QImage(str(ruta))).isNull():
            if time.monotonic() > tope or self._parar.wait(0.1):
                return []
        letra = letras.cargar(self._minecraft, imagen.width(), imagen.height())
        return tab.leer(letras.a_matriz(imagen), letra, yo) if letra else []
