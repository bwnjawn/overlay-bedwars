"""El menú de los tres puntos, que es el mismo del ícono junto al reloj, y sus ventanas: cambiar teclas y ayuda."""
from collections.abc import Callable

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeyEvent
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMenu, QMessageBox

from . import dibujo, monitores
from .ajustes import ESQUINAS, Ajustes
from .tecla import Tecla, nombrar
from .ventana import Ventana

GUIA = "https://github.com/bwnjawn/overlay-bedwars#funciones"
DEL_JUEGO = {"F1", "F2", "F3", "F5", "F11", "Esc", "Espacio", "Tab", "T", "E", "Q", "W", "A", "S", "D", *"123456789"}


def nombre_de_tecla(codigo: int, ctrl: bool, alt: bool, shift: bool) -> tuple[str, str]:
    """El nombre para ajustes.json y un aviso, si conviene saber algo. Se puede elegir igual."""
    final = nombrar(codigo)
    if not final:
        return "", "Falta otra tecla: Ctrl, Alt y Shift van acompañadas."
    nombre = "+".join([*(n for n, puesto in (("Ctrl", ctrl), ("Alt", alt), ("Shift", shift)) if puesto), final])
    if nombre in DEL_JUEGO:
        return nombre, f"Ojo: Minecraft suele usar {nombre}. Dejará de funcionar ahí mientras el overlay esté abierto."
    if not ctrl and not alt and (len(final) == 1 or final in ("Espacio", "Enter", "Borrar")):
        return nombre, f"Ojo: no podrás escribir con {nombre} en ningún programa, ni en el chat, mientras el overlay esté abierto."
    if ctrl and not alt and not shift and final in "ACVXZ":
        return nombre, f"Ojo: {nombre} dejará de funcionar en los demás programas mientras el overlay esté abierto."
    return nombre, ""


class CampoTecla(QLineEdit):
    """Muestra la tecla que se aprieta en vez de escribir."""

    def __init__(self, tecla: str, al_avisar: Callable[[str], None]):
        super().__init__(tecla)
        self.setReadOnly(True)
        self._al_avisar = al_avisar

    def event(self, e):
        if e.type() == QEvent.Type.KeyPress:  # antes de que Tab cambie de cuadro o Enter guarde
            self.keyPressEvent(e)
            e.accept()
            return True
        return super().event(e)

    def keyPressEvent(self, e: QKeyEvent):
        m = e.modifiers()
        nombre, aviso = nombre_de_tecla(e.nativeVirtualKey(), bool(m & Qt.KeyboardModifier.ControlModifier), bool(m & Qt.KeyboardModifier.AltModifier), bool(m & Qt.KeyboardModifier.ShiftModifier))
        if nombre:
            self.setText(nombre)
        self._al_avisar(aviso)


class CambiarTeclas(QDialog):
    def __init__(self, mostrar: str, copiar: str, probar: Callable[[str, str], str]):
        """probar: deja puestas las teclas y devuelve qué falló, o nada."""
        super().__init__(None, Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("Cambiar teclas")
        self._probar = probar
        self.problema = QLabel()
        self.problema.setStyleSheet("color: #d03030")
        self.problema.setWordWrap(True)
        self.problema.setMinimumHeight(self.problema.fontMetrics().lineSpacing() * 3)
        self.mostrar, self.copiar = CampoTecla(mostrar, self.problema.setText), CampoTecla(copiar, self.problema.setText)
        botones = QDialogButtonBox()
        botones.addButton("Guardar", QDialogButtonBox.ButtonRole.AcceptRole)
        botones.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        filas = QFormLayout(self)
        filas.addRow(QLabel("Haz clic en un cuadro y aprieta la tecla que quieras.\nTambién puede ser una combinación, como Ctrl+B."))
        filas.addRow("Mostrar u ocultar:", self.mostrar)
        filas.addRow("Copiar a los 3 de arriba:", self.copiar)
        filas.addRow(self.problema)
        filas.addRow(botones)

    def accept(self):
        if self.mostrar.text() == self.copiar.text():
            return self.problema.setText("Elige dos teclas distintas.")
        problema = self._probar(self.mostrar.text(), self.copiar.text())
        if problema:
            return self.problema.setText(problema)
        super().accept()


class Opciones:
    def __init__(self, ventana: Ventana, mostrar: Tecla, copiar: Tecla, salir: Callable[[], None]):
        self.ventana, self.mostrar, self.copiar = ventana, mostrar, copiar
        self._ocupado = False  # hay una ventana abierta: las teclas están sueltas
        self.menu = QMenu()
        self._ver = self.menu.addAction("", ventana.alternar)
        self._peores = self.menu.addAction("", ventana.copiar_peores)
        self.menu.addAction("Cambiar teclas...", self.cambiar_teclas)
        self.menu.addSeparator()
        esquina = self.menu.addMenu("Mover a una esquina")
        grupo, self._esquinas = QActionGroup(esquina), {}
        for nombre in ESQUINAS:
            self._esquinas[nombre] = accion = QAction(nombre.replace("-", " a la ").capitalize(), grupo, checkable=True)
            accion.triggered.connect(lambda _, n=nombre: ventana.mover_a(n))
            esquina.addAction(accion)
        self.menu.addAction("Tamaño original", ventana.original)
        self._sobre = QAction("Mostrar sobre el juego", self.menu, checkable=True)
        self._sobre.triggered.connect(lambda si: ventana.cambiar(un_monitor="si" if si else "no"))
        self.menu.addAction(self._sobre)
        self.menu.addSeparator()
        self.menu.addAction("Ayuda", self.ayuda)
        self.menu.addAction("Salir", salir)
        self.menu.aboutToShow.connect(self._al_dia)
        ventana.pidio_menu.connect(self.abrir_menu)
        self.tomar_teclas()
        self._al_dia()

    def _al_dia(self):
        v = self.ventana
        self._ver.setText(("Ocultar" if v.isVisible() else "Mostrar") + (f"  ({self.mostrar.nombre})" if self.mostrar.funciona else ""))
        self._peores.setText("Copiar a los 3 de arriba" + (f"  ({self.copiar.nombre})" if self.copiar.funciona else ""))
        self._peores.setEnabled(any(j.stats for j in v.foto.rivales))
        self._esquinas[v.esquina()].setChecked(True)
        self._sobre.setVisible(monitores.segundo() is None)
        self._sobre.setChecked(v.ajustes.un_monitor == "si")

    def abrir_menu(self, donde: QPoint):
        self.menu.popup(donde)
        self.menu.activateWindow()  # si no, no se cierra al hacer clic en otra parte

    # Teclas

    def tomar_teclas(self):
        self.mostrar.tomar()
        self.copiar.tomar()

    def soltar_teclas(self):
        self.mostrar.soltar()
        self.copiar.soltar()

    def _probar(self, mostrar: str, copiar: str) -> str:
        """Las toma un momento para saber si Windows las da."""
        antes = self.mostrar.nombre, self.copiar.nombre
        malas = []
        for tecla, nueva in ((self.mostrar, mostrar), (self.copiar, copiar)):
            tecla.cambiar(nueva)
            tecla.tomar()
            if not tecla.funciona:
                malas.append(nueva)
        self.soltar_teclas()
        if malas:
            self.mostrar.cambiar(antes[0])
            self.copiar.cambiar(antes[1])
            return f"{' y '.join(malas)}: Windows u otro programa ya la usa. Elige otra."
        return ""

    def cambiar_teclas(self):
        if self._ocupado:
            return
        self._ocupado = True
        self.soltar_teclas()  # para poder apretarlas en la ventana
        try:
            if CambiarTeclas(self.mostrar.nombre, self.copiar.nombre, self._probar).exec():
                self.ventana.cambiar(tecla=self.mostrar.nombre, tecla_copiar=self.copiar.nombre)
        finally:
            self._ocupado = False
            self.tomar_teclas()

    # Ayuda

    def ayuda(self):
        caja = QMessageBox(QMessageBox.Icon.NoIcon, "Overlay de BedWars", texto_de_ayuda(self.ventana.ajustes), QMessageBox.StandardButton.Close)
        caja.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        caja.setTextFormat(Qt.TextFormat.RichText)
        caja.exec()


def texto_de_ayuda(a: Ajustes) -> str:
    def color(nombre: str, tono: str) -> str:
        return f'<span style="background:{dibujo.FONDO}; color:{tono}">&nbsp;<b>{nombre}</b>&nbsp;</span>'

    return f"""
<h3>Qué muestra</h3>
<p>{color("Rojo", dibujo.CLAROS[dibujo.ALTO])} FKDR de {a.fkdr_alto:g} o más &nbsp; {color("Amarillo", dibujo.MEDIO)} desde {a.fkdr_medio:g}
&nbsp; {color("Verde", dibujo.BAJO)} menos de {a.fkdr_medio:g} &nbsp; {color("Celeste", dibujo.CELESTE)} tu equipo</p>
<p><b>Buscando...</b> todavía se piden sus stats. <b>Sin datos:</b> no se encontró su perfil o no muestra BedWars.<br>
<b>Pausa:</b> la última búsqueda falló y se reintenta sola.</p>
<h3>Por qué se abre Chrome</h3>
<p>Las stats se buscan en la web de UniversoCraft con una ventana de Chrome aparte de la tuya: no usa tus cuentas ni tus contraseñas.</p>
<ul>
<li><b>Se abre</b> al buscar a alguien, si esa ventana no está abierta.</li>
<li><b>Puede pasar al frente</b> cuando la web pide comprobar que eres una persona. Resuélvelo y la búsqueda sigue sola.</li>
<li><b>Déjala abierta</b> mientras juegas; puedes minimizarla. Al terminar, ciérrala tú.</li>
</ul>
<h3>Qué puedes hacer</h3>
<ul>
<li><b>Tab + F2</b> en el juego: carga a todos los de la sala.</li>
<li><b>Clic</b> en un jugador: copia su KDR. <b>Clic derecho:</b> copia a los 3 de arriba. Se pega con Ctrl+V.</li>
<li><b>{a.tecla}:</b> muestra u oculta la ventana. <b>{a.tecla_copiar}:</b> copia a los 3 de arriba sin usar el mouse.</li>
<li><b>Arrastrar:</b> la mueve. Desde la esquina rosada se agranda.</li>
</ul>
<h3>Con un solo monitor</h3>
<ul>
<li>Mientras juegas, el mouse atraviesa la ventana. Para moverla o usar sus botones, sal del juego con Alt+Tab.</li>
<li>Para jugar con F11, activa la ventana sin bordes (borderless). En pantalla completa normal no se ve.</li>
</ul>
<p><a href="{GUIA}">Guía completa</a></p>"""
