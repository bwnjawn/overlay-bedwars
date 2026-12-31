import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QDir, QLibraryInfo, QLockFile, QObject, QTranslator, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from . import ejemplo, monitores
from .ajustes import Ajustes
from .guardadas import Guardadas
from .motor import Foto, Motor
from .opciones import Opciones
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


def preguntar_un_monitor(ajustes: Ajustes):
    """Una sola vez. Después se cambia en el menú del ícono."""
    if ajustes.un_monitor != "preguntar" or monitores.segundo():
        return
    respuesta = QMessageBox.question(None, "Overlay de BedWars", (
        "Solo encontré un monitor. ¿Mostrar el overlay sobre el juego?\n\n"
        "Para jugar con F11, activa antes la ventana sin bordes (borderless) en las opciones del juego: "
        "en pantalla completa normal no se ve.\n\n"
        "Si conectas un segundo monitor, se mostrará ahí. Puedes cambiar esto en el botón de los tres puntos o con clic derecho en el ícono junto al reloj."
    ))
    ajustes.un_monitor = "si" if respuesta == QMessageBox.StandardButton.Yes else "no"
    ajustes.guardar()


def main() -> int:
    anotar_avisos()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    espanol = QTranslator(app)  # los botones de Qt: Sí, No, Cerrar
    if espanol.load("qtbase_es", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(espanol)
    app.setWindowIcon(QIcon(str(ICONO)))
    candado = QLockFile(str(Path(QDir.tempPath()) / "overlay-bedwars.lock"))
    if not candado.tryLock(100):
        QMessageBox.information(None, "Overlay de BedWars", "El overlay ya está abierto.\n\nSi no lo ves, muéstralo con F8 o con un clic en su ícono, junto al reloj. Para cerrarlo, usa la X o el menú de ese ícono.")
        return 1

    ajustes = Ajustes.leer()
    preguntar_un_monitor(ajustes)
    ventana = Ventana(ajustes)
    ventana.salir.connect(app.quit)
    puente = Puente()
    puente.foto.connect(ventana.mostrar)
    mostrar = Tecla(ajustes.tecla, ventana.alternar)
    copiar = Tecla(ajustes.tecla_copiar, ventana.copiar_peores, 2)
    for tecla in (mostrar, copiar):
        app.installNativeEventFilter(tecla)
    opciones = Opciones(ventana, mostrar, copiar, app.quit)

    bandeja = QSystemTrayIcon(app.windowIcon())
    bandeja.setContextMenu(opciones.menu)
    bandeja.setToolTip("Overlay de BedWars" if mostrar.funciona else f"Overlay de BedWars: la tecla {ajustes.tecla} no está disponible")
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
    opciones.soltar_teclas()
    return codigo


if __name__ == "__main__":
    sys.exit(main())
