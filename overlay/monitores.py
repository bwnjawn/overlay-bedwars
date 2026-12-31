"""Cuál es el monitor del juego y cuál el segundo."""
from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication


def principal() -> QRect:
    """El del juego."""
    return QGuiApplication.primaryScreen().geometry()


def segundo(completo: bool = False) -> QRect | None:
    """Su lugar, sin la barra de tareas salvo que se pida completo. Nada si hay uno solo o muestran lo mismo.

    Se usa desde el hilo de la ventana.
    """
    del_juego = QGuiApplication.primaryScreen()
    for pantalla in QGuiApplication.screens():
        if pantalla is not del_juego and not pantalla.geometry().intersects(del_juego.geometry()):
            return pantalla.geometry() if completo else pantalla.availableGeometry()
    return None
