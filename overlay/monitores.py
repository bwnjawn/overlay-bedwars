"""Cuál es el segundo monitor."""
from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication


def segundo(completo: bool = False) -> QRect | None:
    """Su lugar, sin la barra de tareas salvo que se pida completo. Nada si hay uno solo o muestran lo mismo.

    El principal es el del juego. Se usa desde el hilo de la ventana.
    """
    principal = QGuiApplication.primaryScreen()
    for pantalla in QGuiApplication.screens():
        if pantalla is not principal and not pantalla.geometry().intersects(principal.geometry()):
            return pantalla.geometry() if completo else pantalla.availableGeometry()
    return None
