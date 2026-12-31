"""Lee la lista de Tab en una captura de pantalla.

Compara cada letra y su sombra con las del paquete de texturas. Lo que no calza no se adivina: se descarta.
"""
import re
from dataclasses import dataclass

import numpy as np

from .letras import Letra, columnas
from .mensajes import NICK

RANGOS = ("Usu", "Mer", "Nep", "Jup", "Sat", "YT", "Str", "Bui")
# Los colores del juego, sin el negro. Primero los más usados en Tab.
COLORES = [(255, 255, 255), (85, 255, 255), (170, 0, 170), (85, 85, 255), (0, 170, 0), (170, 170, 170), (255, 85, 85), (85, 255, 85), (255, 255, 85),
           (255, 170, 0), (255, 85, 255), (170, 0, 0), (0, 170, 170), (0, 0, 170), (85, 85, 85)]
TOLERANCIA = 6  # diferencia de color que se acepta en cada punto
RENGLON = 9  # puntos de la interfaz entre un jugador y el siguiente
ESPACIO = (2, 5)  # puntos de la interfaz entre "[Jup]" y el nick: cambia según el paquete
_NICK = re.compile(rf"{NICK}\Z")


@dataclass(frozen=True)
class EnTab:
    nick: str
    rango: str | None
    equipo: tuple[int, int, int] | None = None  # el color del equipo, durante la partida


@dataclass(frozen=True)
class _Fila:
    x: int
    jugador: EnTab


def leer(captura: np.ndarray, letra: Letra, yo: str) -> list[EnTab]:
    """La lista completa, de arriba abajo. Vacía si no hay una lista de Tab o si no apareces en ella."""
    alto, ancho = captura.shape[:2]
    zona = captura[:int(alto * 0.7), int(ancho * 0.25):int(ancho * 0.75), :3].astype(np.int16)
    capas = _capas(zona, letra)
    paso, vistas = RENGLON * letra.escala, {}

    def fila(y: int) -> _Fila | None:
        if y not in vistas:
            vistas[y] = _leer_fila(capas, y, letra)
        return vistas[y]

    ultima = zona.shape[0] - letra.alto - letra.escala
    for y in _comienzos(capas, ultima):
        if y in vistas or (primera := fila(y)) is None:
            continue
        # Se siguen los renglones hacia arriba y hacia abajo, mientras empiecen en la misma línea vertical.
        filas = [primera]
        for sentido in (-1, 1):
            otra, vacias = y + sentido * paso, 0
            while vacias < 2 and 0 <= otra <= ultima:
                f = fila(otra)
                if f and f.x == primera.x:
                    filas.insert(0, f) if sentido < 0 else filas.append(f)
                    vacias = 0
                else:
                    vacias += 1
                otra += sentido * paso
        nombres = list({f.jugador.nick: f.jugador for f in filas}.values())
        if yo in (j.nick for j in nombres):
            return nombres
    return []


def _capas(zona: np.ndarray, letra: Letra) -> list[tuple[np.ndarray, np.ndarray]]:
    """Los colores que sí se usaron en la captura, y dónde. Cada renglón se compara después con su brillo exacto."""
    capas = []
    for color in COLORES:
        c = np.array(color)
        suave = letra.brillo.min()
        luz = ((zona >= c * suave - TOLERANCIA) & (zona <= c + TOLERANCIA)).all(2)
        sombra = ((zona >= c * suave / 4 - TOLERANCIA) & (zona <= c / 4 + TOLERANCIA)).all(2)
        # Un punto de letra con su sombra en diagonal. Si casi no hay, ese color no se usó.
        pares = luz[:-letra.escala, :-letra.escala] & sombra[letra.escala:, letra.escala:]
        if pares.sum() > 20 * letra.escala ** 2:
            capas.append((c, zona, luz, sombra, pares.sum(1)))
    return capas


def _comienzos(capas: list, ultima: int) -> list[int]:
    """Las alturas donde podría empezar un renglón, primero las más probables."""
    if not capas:
        return []
    pares = sum(np.minimum(c[4], 200) for c in capas)
    pares = np.concatenate([[0, 0], pares])
    salto = pares[2:] - pares[1:-1]
    return [int(y) for y in np.argsort(-salto, kind="stable") if y <= ultima and pares[y + 2] > 0]


def _leer_fila(capas: list, y: int, letra: Letra) -> _Fila | None:
    alto, e = letra.alto, letra.escala
    for color, zona, luz, sombra, pares in capas:
        if pares[y:y + alto].sum() < 6 * e ** 2:
            continue
        esperado = np.outer(np.concatenate([letra.brillo, np.zeros(e)]), color)[:, None, :]
        de_sombra = np.outer(np.concatenate([np.zeros(e), letra.brillo]), color)[:, None, :] / 4
        trozo = zona[y:y + alto + e]
        l = (np.abs(trozo - esperado) <= TOLERANCIA).all(2)
        s = (np.abs(trozo - de_sombra) <= TOLERANCIA).all(2)
        palabras = _palabras(columnas(l), columnas(s), letra)
        if len(palabras) == 1 and _NICK.match(palabras[0][2]) and palabras[0][2] not in RANGOS:
            x = palabras[0][0]
            # Durante la partida, antes del nick va la inicial del equipo, en negrita y del mismo color.
            con_sombra = l[:alto, :-e] & s[e:, e:]
            inicial = con_sombra[:, max(0, x - 11 * e):max(0, x - 2 * e)].sum() >= 4 * e ** 2
            return _Fila(x, EnTab(palabras[0][2], None, tuple(color.tolist()) if inicial else None))
        if len(palabras) == 2 and palabras[0][2] in RANGOS and _NICK.match(palabras[1][2]):
            # "[Jup] nick": los corchetes son de otro color, pero ocupan un lugar conocido.
            espacio = palabras[1][0] - palabras[0][1] - letra.avance("]")
            if ESPACIO[0] * e <= espacio <= ESPACIO[1] * e:
                return _Fila(palabras[0][0] - letra.avance("["), EnTab(palabras[1][2], palabras[0][2]))
    return None


def _palabras(luz: list[int], sombra: list[int], letra: Letra) -> list[tuple[int, int, str]]:
    """Dónde empieza y termina cada palabra, y qué dice."""
    L, S = np.array(luz, np.int64), np.array(sombra, np.int64)
    largo = len(L)
    cual = np.full(largo, -1)
    for n in range(len(letra.formas) - 1, -1, -1):  # las de más puntos al final: reemplazan a las que contienen
        f = letra.formas[n]
        x = np.arange(largo - len(f.luz))
        for j, (l, s) in enumerate(zip(f.luz, f.sombra)):
            if l:
                x = x[(L[x + j] & l) == l]
            if s:
                x = x[(S[x + j] & s) == s]
            if not x.size:
                break
        cual[x] = n
    palabras, x = [], 0
    while x < largo:
        ini, texto = x, ""
        while x < largo and cual[x] >= 0:
            f = letra.formas[cual[x]]
            texto += f.caracter
            fin = x + f.avances[0]
            x = next((x + a for a in f.avances if x + a < largo and cual[x + a] >= 0), fin)
        if len(texto) >= 2:
            palabras.append((ini, x, texto))
        else:
            x = ini + 1
    return palabras
