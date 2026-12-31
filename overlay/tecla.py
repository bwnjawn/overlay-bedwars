"""Las teclas del overlay, que funcionan aunque estés dentro del juego. No envía teclas: solo escucha esas."""
import ctypes
from collections.abc import Callable
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

WM_HOTKEY, SIN_REPETIR = 0x0312, 0x4000
MODIFICADORES = {"ALT": 1, "CTRL": 2, "SHIFT": 4}


# Las que no escriben una letra. Las demás se nombran con lo que escriben en este teclado: B, 7, Ñ, -
CON_NOMBRE = {
    0x08: "Borrar", 0x09: "Tab", 0x0D: "Enter", 0x13: "Pausa", 0x14: "BloqMayus", 0x1B: "Esc", 0x20: "Espacio",
    0x21: "RePag", 0x22: "AvPag", 0x23: "Fin", 0x24: "Inicio", 0x25: "Izquierda", 0x26: "Arriba", 0x27: "Derecha", 0x28: "Abajo",
    0x2D: "Insert", 0x2E: "Supr", 0x90: "BloqNum", 0x91: "BloqDespl",
    **{0x60 + n: f"Num{n}" for n in range(10)}, 0x6A: "NumPor", 0x6B: "NumMas", 0x6D: "NumMenos", 0x6E: "NumPunto", 0x6F: "NumDividir",
    **{0x6F + n: f"F{n}" for n in range(1, 25)},
}
CODIGOS = {nombre.upper(): codigo for codigo, nombre in CON_NOMBRE.items()}
SOLO_MODIFICAN = {0x10, 0x11, 0x12, 0x5B, 0x5C, *range(0xA0, 0xA6)}


def nombrar(codigo: int) -> str:
    """El nombre de una tecla según su código de Windows. Nada si sola no sirve, como Ctrl."""
    if not codigo or codigo in SOLO_MODIFICAN:
        return ""
    if codigo in CON_NOMBRE:
        return CON_NOMBRE[codigo]
    letra = chr(ctypes.windll.user32.MapVirtualKeyW(codigo, 2) & 0xFFFF).upper()
    return letra if letra.isprintable() and letra not in "+ " and _codigo(letra) == codigo else f"Tecla{codigo}"


def _codigo(nombre: str) -> int:
    nombre = nombre.upper()
    if nombre in CODIGOS:
        return CODIGOS[nombre]
    if nombre.startswith("TECLA") and nombre[5:].isdecimal() and 0 < int(nombre[5:]) < 255:
        return int(nombre[5:])
    if len(nombre) != 1:
        return 0
    if nombre.isascii() and nombre.isalnum():
        return ord(nombre)
    encontrada = ctypes.windll.user32.VkKeyScanW(ctypes.c_wchar(nombre.lower())) & 0xFFFF
    return 0 if encontrada == 0xFFFF else encontrada & 0xFF


def entender(tecla: str) -> tuple[int, int] | None:
    """"Ctrl+F8" → modificadores y código de Windows. Sirve cualquier tecla del teclado."""
    *mods, final = [parte.strip().upper() for parte in tecla.split("+")]
    codigo = _codigo(final)
    if not codigo or any(m not in MODIFICADORES for m in mods):
        return None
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
