"""De dónde salen las stats. Aquí se conecta la parte de la web.

Para usar datos reales, crea una clase con un método buscar(nick) y devuélvela en crear_proveedor().
buscar corre en su propio hilo, un nick a la vez, así que puede demorar. Tiene cuatro respuestas posibles:
    return Stats(...)      lo encontró
    return None            es seguro que no tiene datos
    raise NoEncontrado()   dice que no existe, pero puede ser un error: se pregunta de nuevo más tarde
    raise Reintentar(60)   falló: volver a intentar en 60 segundos
"""
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Stats:
    fkdr: float
    kdr: float
    victorias: float  # de 0 a 1
    nivel: int | None = None
    rango: str | None = None
    fecha: datetime = field(default_factory=datetime.now)  # cuándo se obtuvo


class Reintentar(Exception):
    def __init__(self, segundos: float):
        super().__init__(f"reintentar en {segundos} s")
        self.segundos = segundos


class NoEncontrado(Exception):
    """La web da "no existe" también a jugadores que sí existen, cuando recibe muchas preguntas seguidas."""


class Proveedor(Protocol):
    inventado: bool

    def buscar(self, nick: str) -> Stats | None: ...


class Inventado:
    """Números al azar, siempre los mismos para cada nick. No dicen nada del jugador real.

    No inventa rango ni nivel: los que se muestran son siempre reales.
    """
    inventado = True

    def __init__(self, demora: float = 0.15):
        self.demora = demora

    def buscar(self, nick: str) -> Stats | None:
        time.sleep(self.demora)
        azar = random.Random(nick)
        if azar.random() < 0.15:
            return None
        fkdr = min(azar.lognormvariate(0.4, 0.8), 15)
        return Stats(fkdr=round(fkdr, 2), kdr=round(0.5 + fkdr * azar.uniform(0.3, 0.6), 2), victorias=min(0.12 + fkdr * 0.08, 0.9))


def crear_proveedor() -> Proveedor:
    from . import monitores
    from .web import Web
    tele = monitores.segundo(completo=True)
    return Web(posicion=(tele.x(), tele.y()) if tele else None)
