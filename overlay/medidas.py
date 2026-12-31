"""Las cuentas del tamaño y el lugar de la ventana. La esquina pegada nunca se mueve: crece hacia el lado libre."""
from dataclasses import dataclass

MARGEN = 16  # entre la tarjeta y el borde del monitor
AIRE = 12  # alrededor de la tarjeta, para tomar los bordes con el mouse
ANCHO_MINIMO, ANCHO_MAXIMO = 430, 820
TAMANO_MINIMO, TAMANO_MAXIMO = 0.55, 1.8
FILAS_MINIMAS = 3 * 44


@dataclass(frozen=True)
class Area:
    """Un rectángulo, en puntos de Windows."""
    x: float
    y: float
    ancho: float
    alto: float


def limitar(n: float, menor: float, mayor: float) -> float:
    return min(max(n, menor), max(menor, mayor))


def lugar(esquina: str, area: Area, ancho: float, alto: float) -> tuple[float, float]:
    x = area.x + MARGEN if esquina.endswith("izquierda") else area.x + area.ancho - ancho - MARGEN
    y = area.y + MARGEN if esquina.startswith("arriba") else area.y + area.alto - alto - MARGEN
    return x, y


def esquina_cercana(x: float, y: float, ancho: float, alto: float, area: Area) -> str:
    vertical = "arriba" if y + alto / 2 < area.y + area.alto / 2 else "abajo"
    return vertical + ("-izquierda" if x + ancho / 2 < area.x + area.ancho / 2 else "-derecha")


def dentro(x: float, y: float, ancho: float, alto: float, area: Area) -> tuple[float, float]:
    """Nunca sale de su monitor."""
    return limitar(x, area.x, area.x + area.ancho - ancho), limitar(y, area.y, area.y + area.alto - alto)


def tamano_valido(tamano: float, ancho: float, fijo: float, area: Area) -> float:
    """Que quepan a lo ancho, y a lo alto con unas pocas filas: el resto se ve con la rueda."""
    cabe = min((area.ancho - 2 * MARGEN) / ancho, (area.alto - 2 * MARGEN) / (fijo + FILAS_MINIMAS), TAMANO_MAXIMO)
    return min(max(tamano, TAMANO_MINIMO), cabe)


def ancho_valido(ancho: float, tamano: float, area: Area) -> float:
    return limitar(ancho, ANCHO_MINIMO, min(ANCHO_MAXIMO, (area.ancho - 2 * MARGEN) / tamano))


def alto_valido(pedido: float, fijo: float, lista: float, tamano: float, area: Area) -> float:
    """pedido 0: todo lo que ocupe la lista."""
    completo = fijo + lista
    alto = min(completo, max(pedido, fijo + min(lista, FILAS_MINIMAS))) if pedido else completo
    return min(alto, (area.alto - 2 * MARGEN) / tamano)
