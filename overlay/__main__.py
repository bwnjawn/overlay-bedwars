import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QDir, QLockFile, QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import ejemplo
from .ajustes import Ajustes
from .guardadas import Guardadas
from .motor import Foto, Motor
from .proveedor import Inventado, crear_proveedor
from .tecla import Tecla
from .ventana import Ventana


ICONO = Path(__file__).resolve().parent / "isla.ico"
AVISOS = Path(__file__).resolve().parent.parent / "overlay.log"


class Puente(QObject):
    """Lleva las fotos desde los otros hilos hasta el de la ventana."""
    foto = Signal(Foto)


def anotar_avisos():
    """En overlay.log, porque abrir.bat no tiene una consola donde mostrarlos. Con consola, también ahí."""
    salidas: list[logging.Handler] = [logging.StreamHandler()] if sys.stderr else []
    try:
        salidas.append(RotatingFileHandler(AVISOS, maxBytes=200_000, backupCount=1, encoding="utf-8"))
    except OSError:
        pass  # sin permiso para escribir, el overlay funciona igual
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s: %(message)s", handlers=salidas)


def main() -> int:
    anotar_avisos()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(str(ICONO)))
    candado = QLockFile(str(Path(QDir.tempPath()) / "overlay-bedwars.lock"))
    if not candado.tryLock(100):
        QMessageBox.information(None, "Overlay de BedWars", "El overlay ya está abierto.\n\nSi no lo ves, muéstralo con F8 o con un clic en su ícono, junto al reloj. Para cerrarlo, usa la X.")
        return 1

    ajustes = Ajustes.leer()
    ventana = Ventana(ajustes)
    ventana.salir.connect(app.quit)
    puente = Puente()
    puente.foto.connect(ventana.mostrar)
    tecla = Tecla(ajustes.tecla, ventana.alternar)
    app.installNativeEventFilter(tecla)

    bandeja = QSystemTrayIcon(app.windowIcon())
    menu = QMenu()
    menu.addAction(f"Mostrar u ocultar ({ajustes.tecla})" if tecla.funciona else "Mostrar u ocultar", ventana.alternar)
    menu.addAction("Tamaño original", ventana.original)
    menu.addSeparator()
    menu.addAction("Salir", app.quit)
    bandeja.setContextMenu(menu)
    bandeja.setToolTip("Overlay de BedWars" if tecla.funciona else f"Overlay de BedWars: la tecla {ajustes.tecla} no está disponible")
    bandeja.activated.connect(lambda como: ventana.alternar() if como == QSystemTrayIcon.ActivationReason.Trigger else None)
    bandeja.show()

    de_ejemplo = "--ejemplo" in sys.argv
    proveedor = Inventado() if de_ejemplo else crear_proveedor()
    motor = Motor(proveedor, puente.foto.emit, None if proveedor.inventado else Guardadas(), ajustes.limpiar_capturas)
    motor.empezar(leer_registro=not de_ejemplo)
    if de_ejemplo:
        ejemplo.llenar(motor)
    else:
        motor.publicar()
    codigo = app.exec()
    motor.cerrar()
    if hasattr(proveedor, "cerrar"):
        proveedor.cerrar()
    tecla.soltar()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
