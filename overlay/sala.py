"""Quién está en tu sala. Recibe los avisos de mensajes.py, en orden, y no sabe de archivos ni de ventanas."""
from dataclasses import dataclass, field

from . import mensajes as m
from .tab import EnTab

NADA, ESPERA, JUEGO, FIN = "nada", "espera", "juego", "fin"
CUPOS = (8, 12, 16)
MAYOR_EQUIPO = 4


@dataclass
class Sala:
    yo: str | None = None
    fase: str = NADA
    # Volviste al lobby. La lista se esconde, no se borra: puedes volver a entrar a la misma partida.
    fuera: bool = False
    jugadores: int = 0
    cupo: int = 0
    nicks: dict[str, None] = field(default_factory=dict)  # en orden de llegada
    equipo: set[str] = field(default_factory=set)
    conocidos: dict[str, tuple[str, int | None]] = field(default_factory=dict)  # nick → rango y nivel, vistos en el chat o en Tab
    numero: int = 0  # cambia con cada sala
    registro_nuevo: bool = False  # el juego empezó otro archivo: es medianoche o se reinició
    _sin_equipo: int = 0
    _yo_anotado: bool = False  # el nick lo escribió Lunar; si no, es una deducción
    _sigo_yo: bool = False

    @property
    def visible(self) -> bool:
        return self.fase != NADA and not self.fuera

    def recibir(self, aviso) -> bool:
        """Devuelve si cambió algo que se muestre."""
        antes = self._resumen()
        self._recibir(aviso)
        return self._resumen() != antes

    def _resumen(self):
        return (self.numero, self.fase, self.fuera, self.jugadores, len(self.nicks), len(self.equipo), self.yo, len(self.conocidos), self.conocidos.get(next(reversed(self.nicks), "")))

    def cerrar(self):
        self.fase, self.fuera, self.jugadores, self.cupo = NADA, False, 0, 0
        self.nicks, self.equipo, self._sin_equipo = {}, set(), 0
        self.numero += 1

    def _nueva(self, cupo: int):
        self.cerrar()
        self.fase, self.cupo = ESPERA, cupo

    def _agregar(self, nick: str):
        if nick != self.yo:
            self.nicks.setdefault(nick)

    def _recibir(self, a):
        match a:
            case m.Usuario(nick):
                # Lunar también lo anota a mitad de una partida: con el mismo nick, la partida sigue.
                if nick != self.yo or self.registro_nuevo:
                    self.cerrar()
                self.registro_nuevo = False
                self.yo, self._yo_anotado = nick, True
            case m.MiEquipo():
                self._sigo_yo = True
            case m.Entra():
                self.registro_nuevo = False
                if self._sigo_yo and a.entra and not self._yo_anotado:
                    self.yo = a.nick
                self._sigo_yo = False
                self._entra(a)
            case m.Voto(nick):
                if self.fase == ESPERA:
                    self._agregar(nick)
            case m.Empieza():
                if self.fase != ESPERA:  # no se vio la espera de esta partida
                    self._nueva(self.cupo)
                self.fase, self.fuera, self._sin_equipo = JUEGO, False, 0
            case m.Termina():
                if self.fase == JUEGO:
                    self.fase = FIN
            case m.Visto(nicks):
                if self.fase == JUEGO:
                    self._de_vuelta()
                    for nick in nicks:
                        self._agregar(nick)
            case m.Equipo():
                self._del_equipo(a)
            case m.Chat():
                self._chat(a)
            case m.EntraAlServidor(nick, rango):
                self._conocer(nick, rango, None)
                self.fuera = self.fase != NADA

    def _entra(self, a: m.Entra):
        if a.cupo not in CUPOS:  # otro modo de juego
            return self.cerrar()
        mia = a.nick == self.yo and a.entra
        salto = abs(a.jugadores - self.jugadores) != 1
        if mia or self.fase != ESPERA or a.cupo != self.cupo or salto:
            self._nueva(a.cupo)
        self.fuera, self.jugadores = False, a.jugadores
        if a.entra:
            self._agregar(a.nick)
        else:
            self.nicks.pop(a.nick, None)
            self.equipo.discard(a.nick)

    def _del_equipo(self, a: m.Equipo):
        if self.fase not in ((JUEGO,) if a.jugando else (ESPERA, JUEGO)):
            return
        if a.jugando:
            self._de_vuelta()
        if not a.es:
            self.equipo.discard(a.nick)
        elif a.nick != self.yo:
            self._agregar(a.nick)
            self.equipo.add(a.nick)

    def _chat(self, a: m.Chat):
        self._conocer(a.nick, a.rango, a.nivel)
        if self.fase == ESPERA and a.equipo is None and not self.fuera:
            self._agregar(a.nick)
        elif self.fase == JUEGO and a.equipo:
            self._de_vuelta()
            self._agregar(a.nick)
            if a.equipo == "E" and a.nick != self.yo:
                self.equipo.add(a.nick)
        elif self.fase == JUEGO:
            # Durante la partida el chat lleva el equipo. Dos seguidos sin él: estás en el lobby.
            self._sin_equipo += 1
            if self._sin_equipo >= 2:
                self.fuera = True

    def tab(self, lista: list[EnTab]) -> bool:
        """La lista de Tab, contigo incluido. Devuelve si es de esta sala."""
        colores = {j.nick: j.equipo for j in lista}
        if not self.visible or len(lista) > self.cupo or self.yo not in colores:
            return False
        # En la espera, si calza con el contador, están todos: quien no aparece ya se fue.
        # Durante la partida no se borra a nadie: Tab no muestra a los que se desconectaron.
        if self.fase == ESPERA and len(lista) == self.jugadores:
            self.nicks = {n: None for n in self.nicks if n in colores}
            self.equipo &= colores.keys()
        for j in lista:
            self._agregar(j.nick)
            if j.rango:
                self._conocer(j.nick, j.rango, None)
        mio = colores[self.yo]
        if self.fase == JUEGO and mio:
            companeros = {n for n, color in colores.items() if color == mio and n != self.yo}
            # Si contradice lo que ya dijo el chat, ese color no es el de tu equipo: podrías estar eliminado.
            if len(companeros) < MAYOR_EQUIPO and all(colores.get(n, mio) == mio for n in self.equipo):
                self.equipo |= companeros
        return True

    def _de_vuelta(self):
        self.fuera, self._sin_equipo = False, 0

    def _conocer(self, nick: str, rango: str, nivel: int | None):
        self.conocidos[nick] = (rango, nivel if nivel is not None else self.conocidos.get(nick, ("", None))[1])
