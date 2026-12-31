"""Pide las stats de a un jugador, sin repetir, en un hilo aparte."""
import logging
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from .guardadas import Guardadas
from .proveedor import Proveedor, Reintentar, Stats

ESPERA_POR_ERROR = 60
VIGENCIA = timedelta(days=1)  # más viejas que esto se muestran igual, pero se vuelven a pedir
REVISAR_SIN_DATOS = 300  # segundos: la web a veces dice que no existe alguien que sí
INTENTOS_SIN_DATOS = 3  # después de estos, se le cree


class Consultas:
    def __init__(self, proveedor: Proveedor, al_llegar: Callable[[], None], guardadas: Guardadas | None = None):
        self.proveedor = proveedor
        self._al_llegar = al_llegar
        self._guardadas = guardadas  # siempre con el candado tomado
        self._respuestas: dict[str, Stats | None] = {}
        self._sin_datos: dict[str, tuple[int, float]] = {}  # cuántas veces y cuándo volver a preguntar
        self._pendientes: list[str] = []
        self._no_antes = 0.0
        self.en_pausa = False  # falló la última búsqueda y todavía no resulta otra
        self._cambio = threading.Condition()
        self._cerrado = False
        self._hilo = threading.Thread(target=self._trabajar, name="consultas", daemon=True)

    def empezar(self):
        self._hilo.start()

    def cerrar(self):
        with self._cambio:
            self._cerrado = True
            if self._guardadas:
                self._guardadas.cerrar()
            self._cambio.notify()

    def pedir(self, nicks: Iterable[str]):
        """Los que importan ahora, en orden. Reemplaza lo pendiente: lo de la sala anterior ya no se pide."""
        with self._cambio:
            faltan = [n for n in nicks if self._falta(n)]
            # Primero los desconocidos; actualizar a los que ya se ven puede esperar.
            self._pendientes = sorted(faltan, key=lambda n: self._respuestas.get(n) is not None)
            self._cambio.notify()

    def _falta(self, nick: str) -> bool:
        if nick not in self._respuestas:
            guardada = self._guardadas and self._guardadas.leer(nick)
            if not guardada:
                return True
            self._respuestas[nick] = guardada
        stats = self._respuestas[nick]
        if stats and datetime.now() - stats.fecha < VIGENCIA:
            return False
        veces, revisar = self._sin_datos.get(nick, (0, 0))
        return veces < INTENTOS_SIN_DATOS and time.monotonic() >= revisar

    def respuesta(self, nick: str) -> Stats | None:
        with self._cambio:
            return self._respuestas.get(nick)

    def buscando(self, nick: str) -> bool:
        """Todavía no se sabe. Distinto de no tener datos."""
        with self._cambio:
            return nick in self._pendientes

    def _siguiente(self) -> str | None:
        with self._cambio:
            while not self._cerrado:
                falta = self._no_antes - time.monotonic()
                if self._pendientes and falta <= 0:
                    return self._pendientes[0]
                self._cambio.wait(falta if self._pendientes else None)
        return None

    def _trabajar(self):
        while (nick := self._siguiente()) is not None:
            try:
                stats = self.proveedor.buscar(nick)
            except Reintentar as e:
                self._pausar(e.segundos)
                continue
            except Exception:
                logging.exception("Falló la búsqueda de stats")
                self._pausar(ESPERA_POR_ERROR)
                continue
            with self._cambio:
                if stats is None:
                    self._respuestas.setdefault(nick, None)  # si había unas guardadas, valen más que nada
                    self._sin_datos[nick] = self._sin_datos.get(nick, (0, 0))[0] + 1, time.monotonic() + REVISAR_SIN_DATOS
                else:
                    self._respuestas[nick] = stats
                    self._sin_datos.pop(nick, None)
                    if self._guardadas:
                        self._guardadas.guardar(nick, stats)
                self.en_pausa = False
                if nick in self._pendientes:
                    self._pendientes.remove(nick)
            self._al_llegar()

    def _pausar(self, segundos: float):
        with self._cambio:
            self._no_antes = time.monotonic() + segundos
            self.en_pausa = True
        self._al_llegar()
