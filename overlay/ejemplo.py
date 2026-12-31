"""Una sala de mentira, para ver la ventana sin entrar a jugar: python -m overlay --ejemplo"""
from .motor import Motor

NICKS = ["NocheRoja_", "PuenteVeloz", "xLanaAzul", "CamaSegura", "TntDulce", "Obsidiano7", "PicoDeOro", "FlechaLenta", "IslaVerde", "NuboSa", "Perla_Gris", "LanaCeleste"]


RANGOS = [(212, "Sat"), (87, "Jup"), None, (34, "Usu"), (150, "Nep"), None, (61, "Mer"), None, (98, "Jup"), None, (12, "Usu"), (175, "Jup")]


def llenar(motor: Motor):
    hablaron = [f"[{r[0]}] [{r[1]}] {n}: hola" for n, r in zip(NICKS, RANGOS) if r]
    avisos = [*hablaron, "¡YoDeEjemplo se ha unido (1/16)!", *(f"¡{n} se ha unido ({i}/16)!" for i, n in enumerate(NICKS, 2)), "LanaCeleste se ha unido al equipo."]
    motor.recibir(["[00:00:00] [Client thread/INFO]: Setting user: YoDeEjemplo", *(f"[00:00:00] [Client thread/INFO]: [CHAT] {a}" for a in avisos)])
