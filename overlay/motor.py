"""Une el registro, la sala y las stats, y avisa con una foto lista para dibujar. Todo fuera del hilo de la ventana."""
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from . import mensajes
from .capturas import Capturas
from .consultas import Consultas
from .guardadas import Guardadas
from .proveedor import Proveedor, Stats
from .registro import Registro, buscar_registros, el_mas_reciente
from .sala import Sala
from .tab import EnTab

REVISAR = 0.25
AVISO = 6  # segundos que se muestra si Tab se leyó o no
BUSCAR_CADA = 40  # revisiones entre una búsqueda y otra de un registro más nuevo


@dataclass(frozen=True)
class Jugador:
    nick: str
    rango: str
    nivel: int | None
    stats: Stats | None
    buscando: bool = False


@dataclass(frozen=True)
class Foto:
    """Lo que se muestra en un momento."""
    en_sala: bool = False
    jugadores: int = 0
    cupo: int = 0
    rivales: tuple[Jugador, ...] = ()
    equipo: tuple[Jugador, ...] = ()
    inventados: bool = False
    aviso: str = ""
    en_pausa: bool = False  # no se están consiguiendo stats


def antiguedad(fecha: datetime, ahora: datetime | None = None) -> str:
    dias = ((ahora or datetime.now()).date() - fecha.date()).days
    return "visto hoy" if dias <= 0 else "visto ayer" if dias == 1 else f"hace {dias} días"


def ordenar(jugadores: list[Jugador]) -> tuple[Jugador, ...]:
    """Por FKDR, de mayor a menor. Sin datos al final."""
    return tuple(sorted(jugadores, key=lambda j: (j.stats is None, -(j.stats.fkdr if j.stats else 0), j.nick.lower())))


class Motor:
    def __init__(self, proveedor: Proveedor, al_cambiar: Callable[[Foto], None], guardadas: Guardadas | None = None, limpiar_capturas: bool = False):
        self.sala = Sala()
        self._al_cambiar = al_cambiar
        self._inventados = proveedor.inventado
        self._candado = threading.Lock()
        self._parar = threading.Event()
        self.consultas = Consultas(proveedor, self.publicar, guardadas)
        self._capturas = Capturas(self._donde_estoy, self.recibir_tab, limpiar=limpiar_capturas)
        self._registro: Registro | None = None
        self._aviso, self._aviso_hasta = "", 0.0
        self._vueltas = 0
        self._hilo = threading.Thread(target=self._seguir, name="registro", daemon=True)

    def empezar(self, leer_registro: bool = True):
        self.consultas.empezar()
        if leer_registro:
            self._hilo.start()
            self._capturas.empezar()

    def cerrar(self):
        self._parar.set()
        self._capturas.cerrar()
        self.consultas.cerrar()

    def recibir(self, lineas: list[str]):
        with self._candado:
            cambio = False
            for linea in lineas:
                aviso = mensajes.leer(linea)
                if aviso is not None:
                    cambio |= self.sala.recibir(aviso)
            if cambio:
                self._pedir()
        if cambio:
            self.publicar()

    def _donde_estoy(self) -> tuple[int, str] | None:
        with self._candado:
            return (self.sala.numero, self.sala.yo) if self.sala.visible and self.sala.yo else None

    def recibir_tab(self, sala: int, lista: list[EnTab]) -> bool:
        """Devuelve si la lista era de esta sala."""
        with self._candado:
            if sala != self.sala.numero:  # cambiaste de sala mientras se leía
                return False
            sirvio = self.sala.tab(lista)
            if sirvio:
                self._aviso = f"Tab leído: {len(lista)} jugadores"
                self._pedir()
            else:
                self._aviso = "No se pudo leer Tab"
            self._aviso_hasta = time.monotonic() + AVISO
        self.publicar()
        return sirvio

    def _pedir(self):
        s = self.sala
        rivales = [n for n in s.nicks if n not in s.equipo]
        self.consultas.pedir(rivales + [n for n in s.nicks if n in s.equipo] if s.visible else [])

    def foto(self) -> Foto:
        with self._candado:
            s = self.sala
            if not s.visible:
                return Foto(inventados=self._inventados)
            todos = [self._jugador(n) for n in s.nicks]
            return Foto(
                True, s.jugadores, s.cupo, ordenar([j for j in todos if j.nick not in s.equipo]),
                ordenar([j for j in todos if j.nick in s.equipo]), self._inventados, self._aviso, self.consultas.en_pausa,
            )

    def _jugador(self, nick: str) -> Jugador:
        buscando, stats = self.consultas.buscando(nick), self.consultas.respuesta(nick)
        # El rango y el nivel del chat o de Tab son de ahora: valen más que los guardados.
        rango, nivel = self.sala.conocidos.get(nick, ("", None))
        return Jugador(nick, rango or (stats and stats.rango) or "", nivel if nivel is not None else stats and stats.nivel, stats, buscando and stats is None)

    def publicar(self):
        self._al_cambiar(self.foto())

    def _seguir(self):
        while not self._parar.is_set():
            self.revisar()
            self._parar.wait(REVISAR)

    def revisar(self):
        if self._aviso and time.monotonic() > self._aviso_hasta:
            self._aviso = ""
            self.publicar()
        if self._vueltas % BUSCAR_CADA == 0:
            ruta = el_mas_reciente(buscar_registros())
            if ruta and (self._registro is None or ruta != self._registro.ruta):
                self._abrir(Registro(ruta))
        self._vueltas += 1
        if self._registro:
            # Un registro nuevo no significa que el juego se reinició: a medianoche también empieza otro.
            # Si se reinició, lo dice la línea con tu usuario.
            otro, lineas = self._registro.leer()
            if otro:
                self.sala.registro_nuevo = True
            if lineas:
                self.recibir(lineas)

    def _abrir(self, registro: Registro):
        self._cerrar_sala()
        self._registro = registro
        viejo = registro.abandonado()
        _, lineas = registro.leer()
        self.recibir(lineas)
        if viejo:  # es de una partida que ya pasó
            self._cerrar_sala()

    def _cerrar_sala(self):
        with self._candado:
            self.sala.cerrar()
            self._pedir()
        self.publicar()
