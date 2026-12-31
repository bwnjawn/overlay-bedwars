"""La tecla que muestra u oculta la ventana aunque estés dentro del juego. No envía teclas: solo escucha esa."""
import ctypes
from collections.abc import Callable
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

WM_HOTKEY, SIN_REPETIR = 0x0312, 0x4000
MODIFICADORES = {"ALT": 1, "CTRL": 2, "SHIFT": 4}


def entender(tecla: str) -> tuple[int, int] | None:
    """"Ctrl+F8" → modificadores y código de Windows. Sirven F1 a F24, letras y números."""
    *mods, final = [parte.strip().upper() for parte in tecla.split("+")]
    if any(m not in MODIFICADORES for m in mods):
        return None
    if final[:1] == "F" and final[1:].isdigit() and 1 <= int(final[1:]) <= 24:
        codigo = 0x6F + int(final[1:])
    elif len(final) == 1 and final.isascii() and final.isalnum() and mods:
        codigo = ord(final)
    else:
        return None  # una letra sola no se podría volver a escribir
    return sum(MODIFICADORES[m] for m in set(mods)), codigo


class Tecla(QAbstractNativeEventFilter):
    def __init__(self, tecla: str, al_pulsar: Callable[[], None]):
        super().__init__()
        self._al_pulsar = al_pulsar
        codigo = entender(tecla)
        self.funciona = bool(codigo and ctypes.windll.user32.RegisterHotKey(None, 1, codigo[0] | SIN_REPETIR, codigo[1]))

    def soltar(self):
        if self.funciona:
            ctypes.windll.user32.UnregisterHotKey(None, 1)

    def nativeEventFilter(self, _tipo, mensaje):
        msg = wintypes.MSG.from_address(int(mensaje))
        if msg.message == WM_HOTKEY and msg.wParam == 1:
            self._al_pulsar()
            return True, 0
        return False, 0
