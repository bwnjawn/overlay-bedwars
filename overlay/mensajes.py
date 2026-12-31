"""Traduce una línea del chat de UniversoCraft a un aviso. No guarda nada: eso lo hace sala.py."""
import re
from dataclasses import dataclass

NICK = r"[A-Za-z0-9_]{3,16}"
ADORNO = r"(?:[^\w\s\[]{1,2} +)*"  # el registro guarda como "?" los símbolos que no conoce


@dataclass(frozen=True)
class Entra:
    """Alguien entró o salió de la sala de espera."""
    nick: str
    entra: bool
    jugadores: int
    cupo: int


@dataclass(frozen=True)
class Visto:
    """Jugadores que con seguridad están en la partida."""
    nicks: tuple[str, ...]


@dataclass(frozen=True)
class Voto:
    nick: str


@dataclass(frozen=True)
class Equipo:
    """Alguien es de tu equipo, o dejó de serlo."""
    nick: str
    es: bool
    jugando: bool = False  # solo puede pasar con la partida empezada


@dataclass(frozen=True)
class Chat:
    """Mensaje de un jugador. Solo se guarda quién es, nunca lo que escribió."""
    nick: str
    rango: str
    nivel: int
    equipo: str | None  # "E" es el tuyo. None: chat sin equipo, de la espera o del lobby


@dataclass(frozen=True)
class EntraAlServidor:
    """Solo se ve en el lobby. No significa que esté en tu sala."""
    nick: str
    rango: str


@dataclass(frozen=True)
class Empieza:
    pass


@dataclass(frozen=True)
class Termina:
    pass


@dataclass(frozen=True)
class MiEquipo:
    """Te asignaron un equipo. La línea siguiente de la sala suele ser tu propia entrada."""


@dataclass(frozen=True)
class Usuario:
    """El nick con el que abriste el juego."""
    nick: str


_LINEA = re.compile(r"^\[[^\]]*\] \[[^\]]*\]: (?:\[[^\]]*\] )?\[CHAT\] ?(.*)$")
_USUARIO = re.compile(rf"^\[[^\]]*\] \[[^\]]*\]: (?:\[[^\]]*\] )?Setting user: ({NICK})$")
_COLOR = re.compile("§.")

# Siempre desde el comienzo: si un jugador escribe lo mismo en el chat, antes va su nombre.
_ENTRA = re.compile(rf"^¡({NICK}) se ha (unido|ido) \((\d+)/(\d+)\)!")
_VOTO = re.compile(rf"^({NICK}) ha votado para ")
_EQUIPO = re.compile(rf"^({NICK}) se ha (unido al|ido del) equipo\.$")
_MEJORA = re.compile(rf"^({NICK}) ha comprado la mejora ")
_CHAT = re.compile(rf"^(?:\[([A-Z]{{1,3}})\] )?{ADORNO}\[(\d+)\] \[(\w+)\] ({NICK}):")
_SERVIDOR = re.compile(rf"^{ADORNO}\[(\w+)\] ({NICK}) ha entrado al servidor!$")
_GANA = re.compile(r"^¡El Equipo .+ ha ganado!")
_MUERE = re.compile(
    rf"^¡({NICK}) (?:fue|ha sido|se cayó|se ha desconectado|se puso|se ahogó|se quemó|se lanzó|murió|no resistió|pensó|supo"
    r"|perdió|encontró|tomó|cayó|intentó|explotó)\b(.*)$"
)
_FINAL = re.compile(r"!?\s*MUERTE FINAL!\s*$")
_ASESINO = re.compile(rf"\b(?:por|de|para|con|contra|gracias a) ({NICK})(?: y se lanzó al vacío)?$")


def leer(linea: str):
    """Devuelve el aviso de una línea del registro, o None si no interesa."""
    if m := _LINEA.match(linea):
        return leer_chat(_COLOR.sub("", m[1]).replace("\u00a0", " ").strip())
    if m := _USUARIO.match(linea):
        return Usuario(m[1])
    return None


def leer_chat(texto: str):
    if m := _ENTRA.match(texto):
        return Entra(m[1], m[2] == "unido", int(m[3]), int(m[4]))
    if m := _CHAT.match(texto):
        return Chat(m[4], m[3], int(m[2]), m[1])
    if texto.startswith("Protege tu cama y destruye"):
        return Empieza()
    if texto.startswith("¡Te has unido al Equipo "):
        return MiEquipo()
    if _GANA.match(texto):
        return Termina()
    if m := _MUERE.match(texto):
        resto = _FINAL.sub("", m[2]).rstrip("!")
        asesino = _ASESINO.search(resto)
        return Visto((m[1], asesino[1]) if asesino else (m[1],))
    if m := _EQUIPO.match(texto):
        return Equipo(m[1], m[2] == "unido al")
    if m := _MEJORA.match(texto):
        return Equipo(m[1], True, jugando=True)
    if m := _VOTO.match(texto):
        return Voto(m[1])
    if m := _SERVIDOR.match(texto):
        return EntraAlServidor(m[2], m[1])
    return None
