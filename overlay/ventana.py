"""La ventana: en el segundo monitor, pegada a una esquina, sin quitarle el teclado al juego.

Con un solo monitor, y si se eligió, va sobre el juego. Mientras juegas, el mouse la atraviesa.
"""
from dataclasses import replace

from PySide6.QtCore import QPoint, QPropertyAnimation, QEasingCurve, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import dibujo, encima, medidas, monitores
from .ajustes import Ajustes
from .medidas import AIRE, Area
from .motor import Foto, Jugador

UMBRAL = 4  # menos movimiento que esto es un clic
MOSTRAR_COPIADO = 2500  # milisegundos
MIRAR_EL_JUEGO = 250  # milisegundos
BOTONES = ("cerrar", "minimizar", "menu")
PEORES = 3  # a cuántos copia el clic derecho
FLOTAR = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus


class Sombra(QWidget):
    """Muestra a qué esquina se pegará al soltarla."""

    def __init__(self):
        super().__init__(None, FLOTAR | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#f0a3a1"), 3, Qt.PenStyle.DashLine))
        p.setBrush(QColor(240, 163, 161, 36))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 10, 10)


class Ventana(QWidget):
    salir = Signal()  # tocaron la X
    pidio_menu = Signal(QPoint)  # tocaron los tres puntos; dónde abrirlo

    def __init__(self, ajustes: Ajustes):
        super().__init__(None, FLOTAR)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setWindowTitle("Overlay de BedWars")
        self.ajustes = ajustes
        self.foto = Foto()
        self.quiere_verse = True
        self.sobre_el_juego = False  # está en el monitor del juego
        self.atraviesa = False  # además, estás jugando
        self._corrido = 0.0
        self._encima = ""
        self._sobre = ""  # el nick bajo el mouse
        self._copiados: tuple[str, ...] = ()
        self._borrar_copiado = QTimer(self, singleShot=True, interval=MOSTRAR_COPIADO)
        self._borrar_copiado.timeout.connect(lambda: self._marcar_copiados(()))
        self._mirar = QTimer(self, interval=MIRAR_EL_JUEGO)
        self._mirar.timeout.connect(self._mirar_el_juego)
        self._toma = None  # lo que se está arrastrando
        self._sombra = Sombra()
        self._animacion = QPropertyAnimation(self, b"pos", self)
        self._animacion.setDuration(180)
        self._animacion.setEasingCurve(QEasingCurve.Type.OutCubic)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self._pantallas)
        app.screenRemoved.connect(self._pantallas)
        app.primaryScreenChanged.connect(self._pantallas)
        self._pantallas()

    # Monitor

    def _pantallas(self, *_):
        for pantalla in QGuiApplication.screens():
            pantalla.availableGeometryChanged.connect(self.acomodar, Qt.ConnectionType.UniqueConnection)
        self.acomodar()

    @property
    def _a(self) -> Ajustes:
        """Los que valen donde está ahora."""
        a = self.ajustes
        if not self.sobre_el_juego:
            return a
        return replace(a, esquina=a.encima_esquina, tamano=a.encima_tamano, ancho=a.encima_ancho, alto=a.encima_alto, minimizada=a.encima_minimizada, opacidad=a.encima_opacidad)

    def _poner(self, **ajustes):
        """Cambia los de donde está ahora. Los del otro lugar quedan como estaban."""
        for nombre, valor in ajustes.items():
            setattr(self.ajustes, "encima_" + nombre if self.sobre_el_juego else nombre, valor)

    def _elegir_monitor(self):
        sobre = self.ajustes.un_monitor == "si" and monitores.segundo() is None
        if sobre != self.sobre_el_juego:
            self._soltar_todo()
            self._encima = self._sobre = ""
            self.sobre_el_juego = sobre
            self._mirar.start() if sobre else self._mirar.stop()
            self._mirar_el_juego()

    def _mirar_el_juego(self):
        jugando = self.sobre_el_juego and encima.juego_al_frente()
        if jugando != self.atraviesa:
            self.atraviesa = jugando
            self._encima = self._sobre = ""
            encima.atravesar(int(self.winId()), jugando)
            self._soltar_todo()
            self.acomodar()
        if jugando and self.isVisible():
            encima.subir(int(self.winId()))

    def area(self) -> Area | None:
        """El segundo monitor. El del juego, solo si se eligió y no hay otro."""
        g = monitores.principal() if self.sobre_el_juego else monitores.segundo()
        return Area(g.x(), g.y(), g.width(), g.height()) if g else None

    # Tamaño y lugar

    def _fijo(self) -> float:
        return dibujo.alto_fijo(self.foto, self._a.minimizada)

    def _medidas(self, area: Area) -> tuple[float, float, float]:
        """Tamaño, ancho y alto de la tarjeta, con lo que cabe ahora en el monitor."""
        a, mini = self._a, self._a.minimizada
        ancho = medidas.limitar(a.ancho, medidas.ANCHO_MINIMO, medidas.ANCHO_MAXIMO)
        tamano = medidas.tamano_valido(a.tamano, ancho, self._fijo(), area)
        pedido = 0 if mini or not self.foto.en_sala else a.alto
        return tamano, ancho, medidas.alto_valido(pedido, self._fijo(), dibujo.alto_lista(self.foto, mini), tamano, area)

    def _marco(self, area: Area, esquina: str) -> QRect:
        tamano, ancho, alto = self._medidas(area)
        x, y = medidas.lugar(esquina, area, ancho * tamano, alto * tamano)
        return QRect(round(x) - AIRE, round(y) - AIRE, round(ancho * tamano) + 2 * AIRE, round(alto * tamano) + 2 * AIRE)

    def acomodar(self, *_, deslizar: bool = False):
        self._elegir_monitor()
        area = self.area()
        if area is None or not self.quiere_verse:
            self._soltar_todo()
            self.hide()
            return
        self._limitar_corrido(area)
        marco = self._marco(area, self._a.esquina)
        if self._toma and self._toma["que"] == "mover":
            self.resize(marco.size())
        else:
            self._animacion.stop()
            if deslizar:
                self.resize(marco.size())
                self._animacion.setEndValue(marco.topLeft())
                self._animacion.start()
            else:
                self.setGeometry(marco)
        if not self.isVisible():
            self.show()
        self.update()

    def _limitar_corrido(self, area: Area):
        _, _, alto = self._medidas(area)
        vista = alto - self._fijo()
        self._corrido = medidas.limitar(self._corrido, 0, dibujo.alto_lista(self.foto, self._a.minimizada) - vista)

    # Lo que cambia

    def mostrar(self, foto: Foto):
        if foto != self.foto:
            if foto.en_sala != self.foto.en_sala:
                self._corrido = 0
            self.foto = foto
            self.acomodar()

    def alternar(self):
        self.quiere_verse = not self.quiere_verse
        self.acomodar()

    def cambiar(self, **ajustes):
        for nombre, valor in ajustes.items():
            setattr(self.ajustes, nombre, valor)
        self.ajustes.guardar()
        self.acomodar()

    def original(self):
        self._poner(tamano=Ajustes.encima_tamano if self.sobre_el_juego else Ajustes.tamano, ancho=Ajustes.ancho, alto=Ajustes.alto)
        self.ajustes.guardar()
        self.acomodar()

    def esquina(self) -> str:
        return self._a.esquina

    def mover_a(self, esquina: str):
        self._poner(esquina=esquina)
        self.ajustes.guardar()
        self.acomodar(deslizar=True)

    def _pulsar(self, boton: str):
        if boton == "cerrar":
            self.hide()  # enseguida: terminar las búsquedas puede tomar unos segundos
            return self.salir.emit()
        if boton == "menu":
            lugar, tamano = dibujo.botones(self._a.ancho)["menu"], self._medidas(self.area())[0]
            return self.pidio_menu.emit(self.mapToGlobal(QPoint(round(AIRE + lugar.left() * tamano), round(AIRE + (lugar.bottom() + 4) * tamano))))
        self._poner(minimizada=not self._a.minimizada)
        self._corrido = 0
        self.ajustes.guardar()
        self.acomodar()

    def _marcar_copiados(self, nicks: tuple[str, ...]):
        self._copiados = nicks
        self.update()

    def copiar_peores(self):
        self._copiar([j for j in self.foto.rivales if j.stats][:PEORES])

    def _copiar(self, jugadores: list[Jugador]):
        """Deja sus stats listas para pegarlas en el chat."""
        if jugadores:
            QGuiApplication.clipboard().setText(dibujo.para_chat(jugadores))
            self._marcar_copiados(tuple(j.nick for j in jugadores))
            self._borrar_copiado.start()

    # Dibujo

    def _vista(self, area: Area) -> dibujo.Vista:
        _, ancho, alto = self._medidas(area)
        a = self._a
        return dibujo.Vista(self.foto, ancho, alto, a.minimizada, self._corrido, self._encima, self._sobre, self._copiados, a.opacidad, a.fkdr_alto, a.fkdr_medio, not self.atraviesa)

    def paintEvent(self, _):
        area = self.area()
        if area is None:
            return
        tamano = self._medidas(area)[0]
        p = QPainter(self)
        # Casi invisible, pero no del todo: Windows deja pasar los clics por lo transparente.
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        if self._encima or self._toma:
            self._pintar_esquina(p)
        p.translate(AIRE, AIRE)
        p.scale(tamano, tamano)
        dibujo.pintar(p, self._vista(area))

    def _pintar_esquina(self, p: QPainter):
        """La marca rosada de la esquina libre, desde donde se agranda."""
        arriba, izquierda = self._pegada()
        x = self.width() - 6 if izquierda else 6
        y = self.height() - 6 if arriba else 6
        dx, dy = -16 if izquierda else 16, -16 if arriba else 16
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#f0a3a1"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline([QPoint(x + dx, y), QPoint(x, y), QPoint(x, y + dy)])

    def _pegada(self) -> tuple[bool, bool]:
        return self._a.esquina.startswith("arriba"), self._a.esquina.endswith("izquierda")

    # Mouse

    def _zona(self, punto) -> str:
        """Qué hay bajo el mouse: un botón, un borde libre, la esquina libre o la tarjeta."""
        arriba, izquierda = self._pegada()
        x, y = punto.x(), punto.y()
        al_lado = x > self.width() - AIRE - 5 if izquierda else x < AIRE + 5
        al_alto = y > self.height() - AIRE - 5 if arriba else y < AIRE + 5
        cerca_lado = x > self.width() - 2 * AIRE if izquierda else x < 2 * AIRE
        cerca_alto = y > self.height() - 2 * AIRE if arriba else y < 2 * AIRE
        area = self.area()
        if area is None:
            return ""
        if (al_lado and cerca_alto) or (al_alto and cerca_lado):
            return "tamano"
        tamano, ancho, _ = self._medidas(area)
        for nombre, lugar in dibujo.botones(ancho).items():
            if lugar.contains((x - AIRE) / tamano, (y - AIRE) / tamano):
                return nombre
        if al_lado:
            return "ancho"
        if al_alto and self.foto.en_sala and not self._a.minimizada:
            return "alto"
        return "mover"

    def _jugador(self, punto) -> Jugador | None:
        area = self.area()
        if area is None or self._zona(punto) != "mover":
            return None
        return dibujo.jugador_en(self._vista(area), (punto.y() - AIRE) / self._medidas(area)[0])

    def _cursor(self, zona: str):
        arriba, izquierda = self._pegada()
        diagonal = Qt.CursorShape.SizeFDiagCursor if arriba == izquierda else Qt.CursorShape.SizeBDiagCursor
        self.setCursor({"tamano": diagonal, "ancho": Qt.CursorShape.SizeHorCursor, "alto": Qt.CursorShape.SizeVerCursor, "mover": Qt.CursorShape.OpenHandCursor}.get(zona, Qt.CursorShape.PointingHandCursor))

    def mousePressEvent(self, e):
        area = self.area()
        if e.button() == Qt.MouseButton.RightButton and not self._toma:
            return self.copiar_peores()
        if e.button() != Qt.MouseButton.LeftButton or area is None:
            return
        self._animacion.stop()
        tamano, ancho, alto = self._medidas(area)
        self._toma = {"que": self._zona(e.position()), "desde": e.globalPosition(), "lugar": self.pos(), "tamano": tamano, "ancho": ancho, "alto": alto, "movio": False, "jugador": self._jugador(e.position())}

    def mouseMoveEvent(self, e):
        if not self._toma:
            zona = self._zona(e.position())
            jugador = self._jugador(e.position())
            sobre = jugador.nick if jugador and jugador.stats else ""
            if (zona, sobre) != (self._encima, self._sobre):
                self._encima, self._sobre = zona, sobre
                self._cursor("copiar" if sobre else zona)
                self.update()
            return
        t, d = self._toma, e.globalPosition() - self._toma["desde"]
        if not t["movio"] and d.manhattanLength() < UMBRAL:
            return
        area = self.area()
        if area is None or t["que"] in BOTONES:
            return
        t["movio"] = True
        if t["que"] == "mover":
            return self._mover(area, t, d)
        arriba, izquierda = self._pegada()
        dx, dy = d.x() if izquierda else -d.x(), d.y() if arriba else -d.y()
        if t["que"] == "ancho":
            self._poner(ancho=medidas.ancho_valido(t["ancho"] + dx / t["tamano"], t["tamano"], area))
        elif t["que"] == "alto":
            completo = self._fijo() + dibujo.alto_lista(self.foto, False)
            pedido = t["alto"] + dy / t["tamano"]
            self._poner(alto=0 if pedido >= completo else max(pedido, self._fijo() + medidas.FILAS_MINIMAS))
        else:
            w, h = t["ancho"] * t["tamano"], t["alto"] * t["tamano"]
            self._poner(tamano=medidas.tamano_valido(t["tamano"] * (1 + (dx * w + dy * h) / (w * w + h * h)), self._a.ancho, self._fijo(), area))
        self.acomodar()

    def _mover(self, area: Area, t: dict, d):
        ancho, alto = self.width() - 2 * AIRE, self.height() - 2 * AIRE
        # Con su borde invisible incluido: ni eso entra al monitor del juego.
        marco_x, marco_y = medidas.dentro(t["lugar"].x() + d.x(), t["lugar"].y() + d.y(), self.width(), self.height(), area)
        self.move(round(marco_x), round(marco_y))
        x, y = marco_x + AIRE, marco_y + AIRE
        t["esquina"] = medidas.esquina_cercana(x, y, ancho, alto, area)
        self._sombra.setGeometry(self._marco(area, t["esquina"]).adjusted(AIRE, AIRE, -AIRE, -AIRE))
        if not self._sombra.isVisible():
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._sombra.show()
            self.raise_()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or not self._toma:
            return
        t = self._toma
        self._soltar_todo()
        if not t["movio"]:
            if t["que"] in BOTONES and self._zona(e.position()) == t["que"]:
                self._pulsar(t["que"])
            elif t["que"] == "mover":
                self._copiar([j for j in (t["jugador"],) if j and j.stats])
            return
        if t["que"] == "mover":
            self._poner(esquina=t["esquina"])
        self.ajustes.guardar()
        self.acomodar(deslizar=t["que"] == "mover")

    def _soltar_todo(self):
        self._toma = None
        self._sombra.hide()

    def leaveEvent(self, _):
        self._encima = self._sobre = ""
        self.update()

    def wheelEvent(self, e):
        area = self.area()
        if area and not self._a.minimizada:
            self._corrido -= e.angleDelta().y() / 120 * dibujo.FILA
            self._limitar_corrido(area)
            self.update()
