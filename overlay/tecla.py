"""Las teclas del overlay, que funcionan aunque estés dentro del juego. No envía teclas: solo escucha esas."""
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
    def __init__(self, tecla: str, al_pulsar: Callable[[], None], numero: int = 1):
        """numero: distinto para cada tecla del programa."""
        super().__init__()
        self.nombre, self._codigo = tecla, entender(tecla)
        self._al_pulsar, self._numero = al_pulsar, numero
        self.funciona = False

    def tomar(self):
        """Desde aquí la recibe el overlay y no el juego."""
        if self._codigo and not self.funciona:
            self.funciona = bool(ctypes.windll.user32.RegisterHotKey(None, self._numero, self._codigo[0] | SIN_REPETIR, self._codigo[1]))

    def cambiar(self, tecla: str):
        self.soltar()
        self.nombre, self._codigo = tecla, entender(tecla)

    def soltar(self):
        if self.funciona:
            ctypes.windll.user32.UnregisterHotKey(None, self._numero)
            self.funciona = False

    def nativeEventFilter(self, _tipo, mensaje):
        msg = wintypes.MSG.from_address(int(mensaje))
        if msg.message == WM_HOTKEY and msg.wParam == self._numero:
            self._al_pulsar()
            return True, 0
        return False, 0
