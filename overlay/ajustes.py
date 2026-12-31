"""Lo que se puede cambiar. Se guarda en ajustes.json, que es personal y no se sube."""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, fields
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "ajustes.json"
_escritor = ThreadPoolExecutor(1, "ajustes")  # la ventana nunca espera al disco


@dataclass
class Ajustes:
    tecla: str = "F8"
    tecla_copiar: str = "F9"
    fkdr_alto: float = 3.0
    fkdr_medio: float = 1.2
    opacidad: float = 0.95
    limpiar_capturas: bool = True  # a la papelera, solo las de Tab ya leídas
    # Los cambia la ventana sola cuando la mueves o le cambias el tamaño.
    esquina: str = "arriba-derecha"
    tamano: float = 1.0
    ancho: float = 560
    alto: float = 0  # 0: lo que ocupe la lista
    minimizada: bool = False
    # Con un solo monitor, sobre el juego.
    un_monitor: str = "preguntar"  # o "si" o "no"
    encima_esquina: str = "arriba-izquierda"
    encima_tamano: float = 0.7
    encima_ancho: float = 560
    encima_alto: float = 0
    encima_opacidad: float = 0.75
    encima_minimizada: bool = True

    @classmethod
    def leer(cls, ruta: Path = RUTA) -> "Ajustes":
        try:
            guardado = json.loads(ruta.read_text("utf-8"))
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError):
            logging.warning("No se pudo leer %s: se usan los ajustes normales", ruta.name)
            return cls()
        propio = cls()
        for campo in fields(cls):
            valor, normal = guardado.get(campo.name), getattr(propio, campo.name)
            if isinstance(valor, (int, float) if isinstance(normal, float | int) and not isinstance(normal, bool) else type(normal)) and isinstance(valor, bool) == isinstance(normal, bool):
                setattr(propio, campo.name, valor)
        for campo in ("esquina", "encima_esquina"):
            if getattr(propio, campo) not in ESQUINAS:
                setattr(propio, campo, getattr(cls, campo))
        return propio

    def guardar(self, ruta: Path = RUTA):
        _escritor.submit(_escribir, ruta, json.dumps(asdict(self), indent=2, ensure_ascii=False))


ESQUINAS = ("arriba-izquierda", "arriba-derecha", "abajo-izquierda", "abajo-derecha")


def _escribir(ruta: Path, texto: str):
    try:
        nuevo = ruta.with_suffix(".tmp")
        nuevo.write_text(texto, "utf-8")
        nuevo.replace(ruta)
    except OSError:
        logging.exception("No se pudieron guardar los ajustes")
