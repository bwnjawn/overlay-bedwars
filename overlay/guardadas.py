"""Las stats ya vistas, en data/bedwars_stats.db. Es personal y no se sube.

"Sin datos" no se guarda: puede ser un error pasajero de la web.
"""
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

from .proveedor import Stats

RUTA = Path(__file__).resolve().parent.parent / "data" / "bedwars_stats.db"


class Guardadas:
    """Si el disco falla, el overlay sigue igual, pero sin recordar. No es para usar desde dos hilos a la vez."""

    def __init__(self, ruta: Path = RUTA):
        self._base = None
        try:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            self._base = sqlite3.connect(ruta, timeout=1, check_same_thread=False, isolation_level=None)
            self._base.execute("CREATE TABLE IF NOT EXISTS stats (nick TEXT PRIMARY KEY, fkdr REAL, kdr REAL, victorias REAL, nivel INTEGER, rango TEXT, fecha TEXT)")
        except (OSError, sqlite3.Error):
            self._fallo("No se pudieron abrir las stats guardadas")

    def _fallo(self, que: str):
        logging.exception(que)
        self.cerrar()

    def leer(self, nick: str) -> Stats | None:
        if self._base is None:
            return None
        try:
            fila = self._base.execute("SELECT fkdr, kdr, victorias, nivel, rango, fecha FROM stats WHERE nick = ?", (nick,)).fetchone()
            return Stats(*fila[:5], datetime.fromisoformat(fila[5])) if fila else None
        except (sqlite3.Error, ValueError, TypeError):
            self._fallo("No se pudieron leer las stats guardadas")

    def guardar(self, nick: str, s: Stats):
        if self._base is None:
            return
        try:
            self._base.execute("REPLACE INTO stats VALUES (?, ?, ?, ?, ?, ?, ?)", (nick, s.fkdr, s.kdr, s.victorias, s.nivel, s.rango, s.fecha.isoformat()))
        except sqlite3.Error:
            self._fallo("No se pudieron guardar las stats")

    def cerrar(self):
        if self._base is not None:
            self._base.close()
            self._base = None
