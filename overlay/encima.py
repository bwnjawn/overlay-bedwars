"""Lo que hace falta para convivir con el juego en un mismo monitor: quedar encima y no estorbar al mouse.

En pantalla completa normal no sirve: ahí el juego usa la pantalla él solo.
Sin bordes, Minecraft también se pone "siempre encima", y entre dos así gana la última que lo pidió.
Solo cambia el orden de la ventana del overlay: al juego no lo toca.
"""
import ctypes
from ctypes import wintypes

SIEMPRE_ENCIMA = wintypes.HWND(-1)
SIN_MOVER_NI_ACTIVAR = 0x0001 | 0x0002 | 0x0010 | 0x0200  # tampoco cambia el tamaño ni el orden de otras
ESTILO_EXTENDIDO, TRANSPARENTE = -20, 0x20
CLASES_DEL_JUEGO = ("LWJGL", "GLFW30")  # hasta la 1.12, y desde la 1.13

_u = ctypes.WinDLL("user32")
_u.GetForegroundWindow.restype = wintypes.HWND
_u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
_u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]


def juego_al_frente() -> bool:
    """Si la ventana en uso es Minecraft."""
    clase = ctypes.create_unicode_buffer(64)
    ventana = _u.GetForegroundWindow()
    return bool(ventana and _u.GetClassNameW(ventana, clase, 64) and clase.value in CLASES_DEL_JUEGO)


def atravesar(ventana: int, si: bool):
    """Que el mouse pase de largo hacia lo que está detrás."""
    estilo = _u.GetWindowLongW(ventana, ESTILO_EXTENDIDO)
    _u.SetWindowLongW(ventana, ESTILO_EXTENDIDO, estilo | TRANSPARENTE if si else estilo & ~TRANSPARENTE)


def subir(ventana: int):
    _u.SetWindowPos(ventana, SIEMPRE_ENCIMA, 0, 0, 0, 0, SIN_MOVER_NI_ACTIVAR)
