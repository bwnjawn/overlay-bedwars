"""De dónde salen las stats. Aquí se conecta la parte de la web.

Para usar datos reales, crea una clase con un método buscar(nick) y devuélvela en crear_proveedor().
buscar corre en su propio hilo, un nick a la vez, así que puede demorar. Tiene tres respuestas posibles:
    return Stats(...)      lo encontró
    return None            el jugador no existe o no tiene datos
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
    from .web import Web
    return Web()
