"""La letra con que Minecraft escribe en pantalla: la de tu paquete de texturas, o la del juego si no trae una."""
import json
import logging
import math
import os
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

CARACTERES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_[]"
EN_EL_PAQUETE = "assets/minecraft/textures/font/ascii.png"


@dataclass(frozen=True)
class Forma:
    """Una letra. Cada columna es un número, con un bit por punto."""
    caracter: str
    luz: list[int]
    sombra: list[int]  # solo la parte que la propia letra no tapa
    avances: list[int]  # hasta donde empieza la siguiente letra: el más probable primero


@dataclass(frozen=True)
class Letra:
    alto: int  # de una letra en la captura
    escala: int  # puntos de la captura por punto de la interfaz
    formas: list[Forma]  # primero las de más puntos: la "l" también calza dentro de la "h"
    brillo: np.ndarray  # de cada fila: algunos paquetes hacen las letras más oscuras hacia abajo

    def avance(self, caracter: str) -> int:
        return next(f.avances[0] for f in self.formas if f.caracter == caracter)


def carpeta_de_minecraft() -> Path:
    return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / ".minecraft"


def a_matriz(imagen: QImage) -> np.ndarray:
    """Alto × ancho × rojo, verde, azul y opacidad."""
    imagen = imagen.convertToFormat(QImage.Format.Format_RGBA8888)
    return np.frombuffer(imagen.constBits(), np.uint8).reshape(imagen.height(), imagen.width(), 4).copy()


def columnas(mascara: np.ndarray) -> list[int]:
    pesos = 1 << np.arange(mascara.shape[0], dtype=np.int64)
    return (mascara * pesos[:, None]).sum(0).tolist()


def leer_opciones(carpeta: Path) -> dict[str, str]:
    try:
        texto = (carpeta / "options.txt").read_bytes()
    except OSError:
        return {}
    try:
        lineas = texto.decode("utf-8")
    except UnicodeDecodeError:
        lineas = texto.decode("cp1252", "replace")
    return dict(l.split(":", 1) for l in lineas.splitlines() if ":" in l)


def escala_de_interfaz(opciones: dict[str, str], ancho: int, alto: int) -> int:
    """0 es Automática. El juego nunca usa una con la que no quepan 320 × 240 puntos."""
    try:
        pedida = int(opciones.get("guiScale", 0))
    except ValueError:
        pedida = 0
    mayor = max(1, min(ancho // 320, alto // 240))
    return min(pedida, mayor) if pedida > 0 else mayor


def _imagen_de_letras(carpeta: Path, opciones: dict[str, str]) -> bytes | None:
    try:
        paquetes = json.loads(opciones.get("resourcePacks", "[]"))
    except ValueError:
        paquetes = []
    # El último de la lista es el que manda. Al final, la letra del propio juego.
    lugares = [carpeta / "resourcepacks" / p for p in reversed(paquetes)] + sorted((carpeta / "versions").glob("1.8*/*.jar"), reverse=True)
    for lugar in lugares:
        try:
            if lugar.is_dir():
                return (lugar / EN_EL_PAQUETE).read_bytes()
            with zipfile.ZipFile(lugar) as z:
                return z.read(EN_EL_PAQUETE)
        except (OSError, KeyError, zipfile.BadZipFile):
            continue
    return None


def cargar(carpeta: Path, ancho: int, alto: int) -> Letra | None:
    opciones = leer_opciones(carpeta)
    datos = _imagen_de_letras(carpeta, opciones)
    if datos is None:
        logging.warning("No se encontró la letra de Minecraft: no se puede leer Tab")
        return None
    return armar(datos, escala_de_interfaz(opciones, ancho, alto))


@lru_cache(2)
def armar(datos: bytes, escala: int) -> Letra | None:
    hoja = a_matriz(QImage.fromData(datos))
    celda, alto = hoja.shape[0] // 16, 8 * escala
    if celda < 8:
        return None
    # A qué punto de la hoja corresponde cada punto de la captura.
    puntos = ((np.arange(alto) + 0.5) * celda / alto).astype(int)
    formas, brillos = [], [[] for _ in range(alto)]
    for c in CARACTERES:
        fila, columna = divmod(ord(c), 16)
        dibujo = hoja[fila * celda + puntos][:, columna * celda + puntos]
        lleno = dibujo[..., 3] > 25
        usadas = np.flatnonzero((hoja[fila * celda:(fila + 1) * celda, columna * celda:(columna + 1) * celda, 3] > 25).any(0))
        if not usadas.size:
            return None
        ancho = np.flatnonzero(lleno.any(0))[-1] + 1
        luz = np.zeros((alto + escala, ancho + escala), bool)
        luz[:alto, :ancho] = lleno[:, :ancho]
        sombra = np.zeros_like(luz)
        sombra[escala:, escala:] = lleno[:, :ancho]
        # Lunar usa el ancho exacto de la letra; el juego original lo redondea.
        exacto = (usadas[-1] + 1) * 8 / celda
        avances = [int((exacto + 1) * escala), math.ceil((exacto + 1) * escala), (int(exacto + 0.5) + 1) * escala]
        formas.append(Forma(c, columnas(luz), columnas(sombra & ~luz), list(dict.fromkeys(avances))))
        for y in range(alto):
            brillos[y].extend(dibujo[y, lleno[y], 0].tolist())
    if len({tuple(f.luz) for f in formas}) != len(CARACTERES):
        return None  # dos caracteres iguales: no se sabría cuál es
    formas.sort(key=lambda f: -sum(c.bit_count() for c in f.luz + f.sombra))
    return Letra(alto, escala, formas, np.array([(min(b) + max(b)) / 2 if b else 255 for b in brillos]) / 255)
