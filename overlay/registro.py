"""Lee lo que Minecraft agrega a su registro de texto. Solo lee: no toca el juego ni su memoria."""
import os
import time
from pathlib import Path

FIRMA = 64  # con el comienzo del archivo se nota si el juego empezó otro
VIEJO = 10 * 60  # sin escribir en este tiempo, el juego está cerrado


def buscar_registros(casa: Path | None = None) -> list[Path]:
    """El registro de Minecraft y los de cada versión de Lunar Client."""
    casa = casa or Path.home()
    datos = Path(os.environ.get("APPDATA", casa / "AppData" / "Roaming"))
    rutas = [datos / ".minecraft" / "logs" / "latest.log", *(casa / ".lunarclient" / "profiles").glob("*/logs/latest.log")]
    return [r for r in rutas if r.is_file()]


def el_mas_reciente(rutas: list[Path]) -> Path | None:
    def fecha(ruta: Path) -> float:
        try:
            return ruta.stat().st_mtime
        except OSError:
            return 0
    return max(rutas, key=fecha, default=None)


def decodificar(linea: bytes) -> str:
    """Según su versión, Java escribe en UTF-8 o en la codificación de Windows."""
    try:
        return linea.decode("utf-8")
    except UnicodeDecodeError:
        return linea.decode("cp1252", "replace")


class Registro:
    """Entrega las líneas nuevas de un archivo. La primera vez las entrega todas, para saber en qué sala estás."""

    def __init__(self, ruta: Path):
        self.ruta = ruta
        self._desde = 0
        self._firma = b""

    def leer(self) -> tuple[bool, list[str]]:
        """Devuelve si el juego empezó otro registro, y las líneas nuevas."""
        try:
            # Se abre cada vez, y se mide abierto: la carpeta puede mostrar un tamaño atrasado,
            # y dejarlo abierto impediría que el juego lo renombre.
            with open(self.ruta, "rb") as archivo:
                largo = os.fstat(archivo.fileno()).st_size
                otro = largo < self._desde
                if self._firma and not otro and largo != self._desde:
                    otro = archivo.read(len(self._firma)) != self._firma
                if otro:
                    self._desde, self._firma = 0, b""
                if largo == self._desde:
                    return otro, []
                if len(self._firma) < FIRMA:
                    archivo.seek(0)
                    self._firma = archivo.read(FIRMA)
                archivo.seek(self._desde)
                bloque = archivo.read(largo - self._desde)
        except OSError:
            return False, []  # el juego lo está cambiando por uno nuevo
        # La última línea puede estar a medio escribir: queda para la próxima vez.
        fin = bloque.rfind(b"\n") + 1
        self._desde += fin
        return otro, [decodificar(l.rstrip(b"\r")) for l in bloque[:fin].split(b"\n")[:-1]]

    def abandonado(self) -> bool:
        try:
            return time.time() - self.ruta.stat().st_mtime > VIEJO
        except OSError:
            return True
