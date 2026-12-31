"""Cómo se ve la tarjeta. No sabe del mouse ni de monitores.

Las medidas son para tamaño 1: el pincel las agranda o achica todas a la vez.
"""
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetricsF, QPainter, QPainterPath, QPen

from .motor import Foto, Jugador, antiguedad

ENCABEZADO, FILA, TITULO_EQUIPO, PIE, REDONDEO, BOTON = 48, 44, 26, 30, 10, 34
EN_MINIMIZADA = 3

FONDO, BLANCO, GRIS, CELESTE, AMARILLO, DORADO = "#121212", "#ffffff", "#aaaaaa", "#55ffff", "#ffff55", "#ffaa00"
ALTO, MEDIO, BAJO, SIN_DATOS = "#ff5555", "#ffff55", "#55ff55", "#888888"
RANGOS = {"Jup": "#55ffff", "Sat": "#e070e0", "Nep": "#8a93ff", "Mer": "#22cc22", "Usu": "#bbbbbb"}
CLAROS = {ALTO: "#ff7070"}  # el rojo de la franja no se lee bien en números sobre su propio fondo


@dataclass(frozen=True)
class Vista:
    foto: Foto
    ancho: float
    alto: float
    minimizada: bool
    corrido: float = 0
    encima: str = ""
    sobre: str = ""  # el nick bajo el mouse
    copiados: tuple[str, ...] = ()  # los nicks que se acaban de copiar
    opacidad: float = 1
    fkdr_alto: float = 3.0
    fkdr_medio: float = 1.2
    con_mouse: bool = True  # sin él no hay botones ni de dónde tomarla


def filas_visibles(foto: Foto, minimizada: bool) -> tuple[Jugador, ...]:
    return foto.rivales[:EN_MINIMIZADA] if minimizada else foto.rivales


def alto_fijo(foto: Foto, minimizada: bool) -> float:
    """Todo menos la lista de rivales."""
    if not foto.en_sala or minimizada:
        return ENCABEZADO
    return ENCABEZADO + PIE + (TITULO_EQUIPO + FILA * len(foto.equipo) if foto.equipo else 0)


def alto_lista(foto: Foto, minimizada: bool) -> float:
    return FILA * max(1, len(filas_visibles(foto, minimizada)))


def jugador_en(v: Vista, y: float) -> Jugador | None:
    """El jugador dibujado a esa altura de la tarjeta."""
    fin = v.alto - (alto_fijo(v.foto, v.minimizada) - ENCABEZADO)
    if ENCABEZADO <= y < fin:
        lista, i = filas_visibles(v.foto, v.minimizada), (y - ENCABEZADO + v.corrido) // FILA
    elif v.foto.en_sala and not v.minimizada and y >= fin + TITULO_EQUIPO:
        lista, i = v.foto.equipo, (y - fin - TITULO_EQUIPO) // FILA
    else:
        return None
    return lista[int(i)] if i < len(lista) else None


def para_chat(jugadores: list[Jugador]) -> str:
    """En una sola línea: sin rango, el servidor deja escribir una vez cada 3 segundos. Caben 100 letras."""
    return ", ".join(f"{j.nick} kdr {numero(j.stats.kdr)}" for j in jugadores if j.stats)


def botones(ancho: float) -> dict[str, QRectF]:
    y = (ENCABEZADO - BOTON) / 2
    return {que: QRectF(ancho - 14 - BOTON - i * (BOTON + 8), y, BOTON, BOTON) for i, que in enumerate(("cerrar", "minimizar", "menu"))}


def letra(tamano: int) -> QFont:
    if not hasattr(letra, "familia"):
        numero = QFontDatabase.addApplicationFont(str(Path(__file__).parent / "letra" / "Minecraft.otf"))
        familias = QFontDatabase.applicationFontFamilies(numero)
        letra.familia = familias[0] if familias else "Consolas"
    f = QFont(letra.familia)
    f.setPixelSize(tamano)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def peligro(fkdr: float | None, v: Vista) -> str:
    return SIN_DATOS if fkdr is None else ALTO if fkdr >= v.fkdr_alto else MEDIO if fkdr >= v.fkdr_medio else BAJO


def numero(n: float) -> str:
    return f"{n:.1f}"


def pintar(p: QPainter, v: Vista):
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    tarjeta = QPainterPath()
    tarjeta.addRoundedRect(QRectF(0, 0, v.ancho, v.alto), REDONDEO, REDONDEO)
    fondo = QColor(FONDO)
    fondo.setAlphaF(v.opacidad)
    p.fillPath(tarjeta, fondo)
    p.setClipPath(tarjeta)
    _encabezado(p, v)
    fin = v.alto - (alto_fijo(v.foto, v.minimizada) - ENCABEZADO)
    if not v.foto.rivales:
        _texto(p, 18, ENCABEZADO, v.ancho - 32, FILA, "Esperando jugadores" if v.foto.en_sala else "Entra a una sala de BedWars", 16, GRIS)
    p.save()
    p.setClipRect(QRectF(0, ENCABEZADO, v.ancho, fin - ENCABEZADO), Qt.ClipOperation.IntersectClip)
    for i, j in enumerate(filas_visibles(v.foto, v.minimizada)):
        y = ENCABEZADO + i * FILA - v.corrido
        if y + FILA > ENCABEZADO and y < fin:
            _fila(p, v, y, j, False)
    _barra(p, v, fin)
    p.restore()
    if v.foto.en_sala and not v.minimizada:
        if v.foto.equipo:
            _texto(p, 18, fin, v.ancho, TITULO_EQUIPO, "Tu equipo", 14, CELESTE)
            for i, j in enumerate(v.foto.equipo):
                _fila(p, v, fin + TITULO_EQUIPO + i * FILA, j, True)
        _pie(p, v)


def _texto(p, x, y, ancho, alto, texto, tamano, color, derecha=False) -> float:
    """Escribe en una línea, centrado a lo alto. Corta con puntos si no cabe. Devuelve lo que ocupó."""
    f = letra(tamano)
    medidas = QFontMetricsF(f)
    texto = medidas.elidedText(texto, Qt.TextElideMode.ElideRight, ancho)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(x, y, ancho, alto), (Qt.AlignmentFlag.AlignRight if derecha else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine, texto)
    return medidas.horizontalAdvance(texto)


def _encabezado(p, v: Vista):
    inicio, lugares, fin = 18, {}, v.ancho - 14
    if v.con_mouse:
        inicio, lugares = 42, botones(v.ancho)
        fin = lugares["menu"].left() - 14
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(GRIS))
        for x in (18, 24):
            for y in (18, 24, 30):
                p.drawEllipse(QPointF(x, y), 1.7, 1.7)
    x = inicio + _texto(p, inicio, 0, 100, ENCABEZADO, "Bed", 20, DORADO)
    x += _texto(p, x, 0, 100, ENCABEZADO, "Wars", 20, CELESTE)
    if v.foto.en_sala:
        contador = f"{v.foto.jugadores}/{v.foto.cupo}"
        ancho = QFontMetricsF(letra(16)).horizontalAdvance(contador)
        _texto(p, fin - ancho - 4, 0, ancho + 4, ENCABEZADO, contador, 16, CELESTE, True)
        fin -= ancho + 8
        ancho = QFontMetricsF(letra(16)).horizontalAdvance("Sala")
        _texto(p, fin - ancho - 4, 0, ancho + 4, ENCABEZADO, "Sala", 16, AMARILLO, True)
        fin -= ancho + 12
    if v.foto.en_pausa:
        _texto(p, x + 14, 0, fin - x - 14, ENCABEZADO, "Pausa", 12, CLAROS[ALTO])
    elif v.foto.inventados:
        _texto(p, x + 14, 0, fin - x - 14, ENCABEZADO, "Datos inventados", 12, DORADO)
    for que, lugar in lugares.items():
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#4a4a4a" if v.encima == que else "#2a2a2a"))
        p.drawRoundedRect(lugar, 4, 4)
        p.setPen(QPen(QColor(BLANCO), 2.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        c = lugar.center()
        if que == "cerrar":
            p.drawLine(c + QPointF(-4.5, -4.5), c + QPointF(4.5, 4.5))
            p.drawLine(c + QPointF(4.5, -4.5), c + QPointF(-4.5, 4.5))
        elif que == "menu":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(BLANCO))
            for dy in (-7, 0, 7):
                p.drawEllipse(c + QPointF(0, dy), 2, 2)
        elif v.minimizada:
            p.drawRect(QRectF(c.x() - 5, c.y() - 5, 10, 10))
        else:
            p.drawLine(c + QPointF(-5, 4), c + QPointF(5, 4))


def _fila(p, v: Vista, y: float, j: Jugador, mio: bool):
    s = j.stats
    color = CELESTE if mio else peligro(s and s.fkdr, v)
    tinte = QColor(color)
    tinte.setAlpha(60 if v.sobre == j.nick and s else 28)
    p.fillRect(QRectF(0, y, v.ancho, FILA), tinte)
    p.fillRect(QRectF(0, y, 8, FILA), QColor(color))
    fin = v.ancho - 14
    izquierda = fin - 66 - 72 - 50
    x = 18
    if j.rango:
        x += _texto(p, x, y + 4, 60, 20, "[", 16, GRIS)
        x += _texto(p, x, y + 4, 60, 20, j.rango, 16, RANGOS.get(j.rango, BLANCO if j.rango else RANGOS["Usu"]))
        x += _texto(p, x, y + 4, 60, 20, "] ", 16, GRIS)
    _texto(p, x, y + 4, izquierda - x, 20, j.nick, 16, RANGOS.get(j.rango, BLANCO if j.rango else RANGOS["Usu"]))
    detalle = [f"Nivel {j.nivel}"] if j.nivel is not None else []
    detalle.append(antiguedad(s.fecha) if s else "Buscando..." if j.buscando else "Sin datos")
    copiado = j.nick in v.copiados
    _texto(p, 18, y + 24, izquierda - 18, 15, "Copiado: pega con Ctrl+V" if copiado else " · ".join(detalle), 12, CELESTE if copiado else GRIS)
    if s is None:
        _texto(p, fin - 60, y, 60, FILA, "-", 24, GRIS, True)
        return
    _columna(p, fin - 66 - 72 - 60, 60, y, "KDR", numero(s.kdr), 16, BLANCO)
    _columna(p, fin - 66 - 72, 72, y, "Win rate", f"{s.victorias * 100:.0f}%", 16, BLANCO)
    _columna(p, fin - 66, 66, y, "FKDR", numero(s.fkdr), 24, CLAROS.get(color, color))


def _columna(p, x, ancho, y, nombre, valor, tamano, color):
    _texto(p, x, y + 3, ancho, 13, nombre, 11, GRIS, True)
    _texto(p, x, y + 16, ancho, 25, valor, tamano, color, True)


def _pie(p, v: Vista):
    y, x = v.alto - PIE, 18
    for nombre, color in (("Alto", CLAROS[ALTO]), ("Medio", MEDIO), ("Bajo", BAJO)):
        x += _texto(p, x, y, 80, PIE, nombre, 13, color) + 16
    todos = v.foto.rivales + v.foto.equipo
    buscando = sum(j.buscando for j in todos)
    sin = sum(j.stats is None for j in todos) - buscando
    if v.foto.aviso:
        _texto(p, x, y, v.ancho - x - 14, PIE, v.foto.aviso, 13, CELESTE, True)
    elif buscando:
        _texto(p, x, y, v.ancho - x - 14, PIE, f"Buscando a {buscando}", 13, GRIS, True)
    elif sin:
        _texto(p, v.ancho - 134, y, 120, PIE, f"{sin} sin datos", 13, GRIS, True)


def _barra(p, v: Vista, fin: float):
    """Muestra que hay más jugadores abajo o arriba."""
    vista, total = fin - ENCABEZADO, alto_lista(v.foto, v.minimizada)
    if total <= vista + 1:
        return
    largo = max(24, vista * vista / total)
    y = ENCABEZADO + v.corrido / (total - vista) * (vista - largo)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#77777f"))
    p.drawRoundedRect(QRectF(v.ancho - 6, y, 4, largo), 2, 2)
