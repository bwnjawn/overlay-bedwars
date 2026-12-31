"""Pide las stats de a un jugador, sin repetir, en un hilo aparte."""
import logging
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from .guardadas import Guardadas
from .proveedor import NoEncontrado, Proveedor, Reintentar, Stats

ESPERA_POR_ERROR = 60
VIGENCIA = timedelta(days=1)  # más viejas que esto se muestran igual, pero se vuelven a pedir
DUDAS_SEGUIDAS = 2  # "no existe" seguidos que hacen pensar que la web pide ir más lento
ESPERA_POR_DUDA = 30
INTENTOS = 3  # "no existe" para el mismo nick antes de mostrar "Sin datos"
OLVIDAR = 600  # segundos hasta volver a preguntar por él, si sigue o vuelve a aparecer


class Consultas:
    def __init__(self, proveedor: Proveedor, al_llegar: Callable[[], None], guardadas: Guardadas | None = None):
        self.proveedor = proveedor
        self._al_llegar = al_llegar
        self._guardadas = guardadas  # siempre con el candado tomado
        self._respuestas: dict[str, Stats | None] = {}
        self._listos: set[str] = set()  # con respuesta segura: no se preguntan más
        self._dudas: dict[str, int] = {}  # cuántas veces dijo que no existe
        self._rendidos: dict[str, float] = {}  # hasta cuándo se le cree
        self._seguidas = 0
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
            self._pendientes = [n for n in nicks if self._falta(n)]
            self._ordenar()
            self._cambio.notify()

    def _falta(self, nick: str) -> bool:
        if nick in self._listos:
            return False
        if nick in self._rendidos:
            if time.monotonic() < self._rendidos[nick]:
                return False
            del self._rendidos[nick], self._dudas[nick]
        if self._respuestas.get(nick) is None:
            guardada = self._guardadas and self._guardadas.leer(nick)
            if not guardada:
                return True
            self._respuestas[nick] = guardada
        return datetime.now() - self._respuestas[nick].fecha >= VIGENCIA

    def _ordenar(self):
        """Primero los desconocidos, después los dudosos. Actualizar a los que ya se ven puede esperar."""
        self._pendientes.sort(key=lambda n: (self._respuestas.get(n) is not None, self._dudas.get(n, 0)))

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
            except NoEncontrado:
                self._dudar(nick)
                continue
            except Exception:
                logging.exception("Falló la búsqueda de stats")
                self._pausar(ESPERA_POR_ERROR)
                continue
            with self._cambio:
                if stats is None:
                    self._respuestas.setdefault(nick, None)  # si había unas guardadas, valen más que nada
                else:
                    self._respuestas[nick] = stats
                    if self._guardadas:
                        self._guardadas.guardar(nick, stats)
                self._listos.add(nick)
                self._seguidas, self.en_pausa = 0, False
                if nick in self._pendientes:
                    self._pendientes.remove(nick)
            self._al_llegar()

    def _dudar(self, nick: str):
        """Queda para el final. Si ya van varios seguidos, o solo quedan dudosos, se espera."""
        with self._cambio:
            self._seguidas += 1
            self._dudas[nick] = self._dudas.get(nick, 0) + 1
            if self._dudas[nick] >= INTENTOS:
                self._respuestas.setdefault(nick, None)
                self._rendidos[nick] = time.monotonic() + OLVIDAR
                if nick in self._pendientes:
                    self._pendientes.remove(nick)
            self._ordenar()
            esperar = self._seguidas >= DUDAS_SEGUIDAS or bool(self._pendientes and self._dudas.get(self._pendientes[0]))
        if esperar:
            self._pausar(ESPERA_POR_DUDA)
        else:
            self._al_llegar()

    def _pausar(self, segundos: float):
        with self._cambio:
            self._no_antes = time.monotonic() + segundos
            self.en_pausa = True
        self._al_llegar()
