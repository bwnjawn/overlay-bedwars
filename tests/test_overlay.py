"""Todos los nicks de estas pruebas son inventados."""
import threading
import time
from datetime import datetime

import pytest

from overlay import mensajes as m
from overlay.ajustes import Ajustes
from overlay.consultas import Consultas
from overlay.motor import Jugador, Motor, antiguedad, ordenar
from overlay.proveedor import Inventado, NoEncontrado, Reintentar, Stats
from overlay.registro import Registro
from overlay.sala import ESPERA, FIN, JUEGO, NADA, Sala

INICIO = "Protege tu cama y destruye camas enemigas."


def linea(texto):
    return f"[21:40:05] [Client thread/INFO]: [CHAT] {texto}"


def sala_con(*textos, yo="YoMismo"):
    s = Sala()
    if yo:
        s.recibir(m.Usuario(yo))
    for t in textos:
        if (a := m.leer(linea(t))) is not None:
            s.recibir(a)
    return s


@pytest.mark.parametrize("texto, esperado", [
    ("¡Ana_1 se ha unido (3/16)!", m.Entra("Ana_1", True, 3, 16)),
    ("§e¡§aAna_1 §ese ha ido (2/12)!", m.Entra("Ana_1", False, 2, 12)),
    ("Ana_1 ha votado para que los objetos especiales estén activados. (Votos: 2)", m.Voto("Ana_1")),
    ("Ana_1 se ha unido al equipo.", m.Equipo("Ana_1", True)),
    ("Ana_1 se ha ido del equipo.", m.Equipo("Ana_1", False)),
    ("Ana_1 ha comprado la mejora Espadas Afiladas.", m.Equipo("Ana_1", True, True)),
    ("[E] ? [120] [Sat] Ana_1: hola", m.Chat("Ana_1", "Sat", 120, "E")),
    ("[AO] [7] [Usu] Ana_1: hola", m.Chat("Ana_1", "Usu", 7, "AO")),
    ("[7] [Usu] Ana_1: ¡Beto se ha unido (3/16)!", m.Chat("Ana_1", "Usu", 7, None)),
    ("? [Sat] Ana_1 ha entrado al servidor!", m.EntraAlServidor("Ana_1", "Sat")),
    (INICIO, m.Empieza()),
    ("¡El Equipo Rojo ha ganado!", m.Termina()),
    ("¡Ana_1 se cayó al vacío!", m.Visto(("Ana_1",))),
    ("¡Ana_1 fue empujado al vacío por Beto! MUERTE FINAL!", m.Visto(("Ana_1", "Beto"))),
    ("¡Ana_1 ha sido el asesinato final #15,234 de Beto! MUERTE FINAL!", m.Visto(("Ana_1", "Beto"))),
    ("¡Ana_1 supo que no era rival para Beto y se lanzó al vacío!", m.Visto(("Ana_1", "Beto"))),
    ("¡Ana_1 encontró su fin gracias a 12345!", m.Visto(("Ana_1", "12345"))),
    ("¡Ana_1 fue enviado al infierno!", m.Visto(("Ana_1",))),
    ("¡La arena se encuentra llena!", None),
    ("¡Aún hay equipos que tienen camas!", None),
    ("Amigos [Ana_1 -> Tú] » ¡Beto fue enviado al infierno!", None),
])
def test_mensajes(texto, esperado):
    assert m.leer(linea(texto)) == esperado


def test_nick_de_lunar():
    assert m.leer("[10:00:00] [Client thread/INFO]: Setting user: YoMismo") == m.Usuario("YoMismo")
    assert m.leer(linea("Setting user: Otro")) is None


def test_entra_y_sale():
    s = sala_con("¡YoMismo se ha unido (5/16)!", "¡Ana se ha unido (6/16)!", "¡Beto se ha unido (7/16)!", "¡Ana se ha ido (6/16)!")
    assert (s.fase, s.jugadores, s.cupo, list(s.nicks)) == (ESPERA, 6, 16, ["Beto"])


@pytest.mark.parametrize("nueva", ["¡YoMismo se ha unido (3/16)!", "¡Caro se ha unido (9/16)!", "¡Caro se ha unido (3/12)!"])
def test_otra_sala_borra_la_lista(nueva):
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", nueva)
    assert "Ana" not in s.nicks


def test_otro_modo_de_juego_no_cuenta():
    assert sala_con("¡YoMismo se ha unido (1/2)!").fase == NADA


def test_deduce_tu_nick_si_lunar_no_lo_anoto():
    s = sala_con("¡Te has unido al Equipo Rojo!", "¡YoMismo se ha unido (3/16)!", "¡Ana se ha unido (4/16)!", yo=None)
    assert (s.yo, list(s.nicks)) == ("YoMismo", ["Ana"])


def test_cambiar_de_cuenta():
    s = sala_con("¡YoMismo se ha unido (1/16)!")
    s.recibir(m.Usuario("OtraCuenta"))
    assert (s.yo, s.fase) == ("OtraCuenta", NADA)


def test_companeros():
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", "Ana se ha unido al equipo.", INICIO, "[E] [7] [Usu] Beto: vamos", "[R] [7] [Usu] Caro: hola")
    assert (s.equipo, list(s.nicks)) == ({"Ana", "Beto"}, ["Ana", "Beto", "Caro"])


def test_ir_al_lobby_esconde_y_volver_recupera():
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", INICIO, "[Jup] Dani ha entrado al servidor!")
    assert not s.visible and "Dani" not in s.nicks
    s.recibir(m.leer(linea("¡Ana se cayó al vacío!")))
    assert s.visible and list(s.nicks) == ["Ana"]


def test_dos_chats_sin_equipo_es_el_lobby():
    s = sala_con("¡YoMismo se ha unido (1/16)!", INICIO, "[7] [Usu] Dani: hola")
    assert s.visible
    s.recibir(m.leer(linea("[7] [Usu] Eva: hola")))
    assert not s.visible and not s.nicks


def test_fin_mantiene_la_lista():
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", INICIO, "¡El Equipo Rojo ha ganado!")
    assert s.fase == FIN and s.visible and "Ana" in s.nicks


def test_partida_sin_ver_la_espera():
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", INICIO, INICIO)
    assert s.fase == JUEGO and not s.nicks


def test_registro(tmp_path):
    f = tmp_path / "latest.log"
    f.write_bytes("uno\r\ncaí".encode("cp1252"))
    r = Registro(f)
    assert r.leer() == (False, ["uno"])
    with f.open("ab") as a:
        a.write("da\r\n".encode("cp1252"))
    assert r.leer() == (False, ["caída"])
    assert r.leer() == (False, [])
    f.write_bytes(b"otro\n")
    assert r.leer() == (True, ["otro"])
    f.write_bytes(b"distinto y mas largo\n")
    assert r.leer() == (True, ["distinto y mas largo"])
    f.unlink()
    assert r.leer() == (False, [])


def esperar(condicion, tope=3):
    fin = time.time() + tope
    while not condicion() and time.time() < fin:
        time.sleep(0.01)
    assert condicion()


class DePrueba:
    inventado = False

    def __init__(self, falla=0):
        self.pedidos, self.falla, self.seguir = [], falla, threading.Event()

    def buscar(self, nick):
        self.pedidos.append(nick)
        self.seguir.wait(3)
        if self.falla:
            self.falla -= 1
            raise Reintentar(0.05)
        return None if nick == "Nadie" else Stats(2, 1, 0.5)


def test_no_repite_y_olvida_la_sala_anterior():
    p = DePrueba()
    c = Consultas(p, lambda: None)
    c.empezar()
    c.pedir(["Ana", "Beto"])
    esperar(lambda: p.pedidos)
    c.pedir(["Ana", "Nadie"])
    p.seguir.set()
    esperar(lambda: len(p.pedidos) == 2)
    c.pedir(["Ana", "Nadie"])
    time.sleep(0.1)
    c.cerrar()
    assert p.pedidos == ["Ana", "Nadie"]


class ConLimite:
    """Como la web: contesta bien a unos pocos seguidos y a los demás les dice que no existen, hasta que se espera."""
    inventado = False

    def __init__(self, limite, espera):
        self.limite, self.espera, self.pedidos, self.van, self.ultimo = limite, espera, [], 0, 0.0

    def buscar(self, nick):
        ahora = time.monotonic()
        self.van = 1 if ahora - self.ultimo > self.espera else self.van + 1
        self.ultimo = ahora
        self.pedidos.append(nick)
        if self.van > self.limite or nick == "NoExiste":
            raise NoEncontrado
        return Stats(2, 1, 0.5)


def test_los_no_existe_falsos_se_vuelven_a_pedir_solos(monkeypatch):
    monkeypatch.setattr("overlay.consultas.ESPERA_POR_DUDA", 0.1)
    p = ConLimite(5, 0.05)
    c = Consultas(p, lambda: None)
    c.empezar()
    nicks = [f"Jugador{i}" for i in range(15)] + ["NoExiste"]
    c.pedir(nicks)
    esperar(lambda: not any(map(c.buscando, nicks)))
    c.cerrar()
    assert [n for n in nicks if c.respuesta(n) is None] == ["NoExiste"]
    assert p.pedidos.count("NoExiste") == 3 and len(p.pedidos) < 30


def test_a_quien_se_rindio_le_vuelve_a_preguntar_mas_tarde(monkeypatch):
    monkeypatch.setattr("overlay.consultas.ESPERA_POR_DUDA", 0)
    p = ConLimite(5, 9)
    c = Consultas(p, lambda: None)
    c.empezar()
    for _ in range(2):
        c.pedir(["NoExiste"])
        esperar(lambda: not c.buscando("NoExiste"))
        assert len(p.pedidos) == 3
    c._rendidos["NoExiste"] = 0
    c.pedir(["NoExiste"])
    esperar(lambda: len(p.pedidos) == 6)
    c.cerrar()


def test_distingue_buscando_de_sin_datos():
    p = DePrueba()
    motor = Motor(p, lambda foto: None)
    motor.empezar(leer_registro=False)
    motor.recibir([linea("¡YoMismo se ha unido (1/16)!"), linea("¡Nadie se ha unido (2/16)!"), linea("¡Ana se ha unido (3/16)!")])

    def ver(nick):
        j = next(j for j in motor.foto().rivales if j.nick == nick)
        return j.buscando, j.stats is not None

    assert ver("Nadie") == ver("Ana") == (True, False)
    p.seguir.set()
    esperar(lambda: ver("Nadie") == (False, False) and ver("Ana") == (False, True))
    motor.cerrar()


def test_avisa_si_la_web_esta_en_pausa():
    p, fotos = DePrueba(falla=1), []
    p.seguir.set()
    motor = Motor(p, fotos.append)
    motor.empezar(leer_registro=False)
    motor.recibir([linea("¡YoMismo se ha unido (1/16)!"), linea("¡Ana se ha unido (2/16)!")])
    esperar(lambda: fotos[-1].rivales and fotos[-1].rivales[-1].stats)
    motor.cerrar()
    assert any(f.en_pausa for f in fotos) and not fotos[-1].en_pausa


def test_reintenta():
    p = DePrueba(falla=1)
    p.seguir.set()
    c = Consultas(p, lambda: None)
    c.empezar()
    c.pedir(["Ana"])
    esperar(lambda: c.respuesta("Ana"))
    c.cerrar()
    assert p.pedidos == ["Ana", "Ana"]


def test_orden():
    j = [Jugador(n, "", None, f and Stats(f, 1, 0.5)) for n, f in [("a", None), ("b", 1.0), ("c", 5.0)]]
    assert [x.nick for x in ordenar(j)] == ["c", "b", "a"]


def test_motor_de_punta_a_punta():
    fotos = []
    motor = Motor(Inventado(0), fotos.append)
    motor.empezar(leer_registro=False)
    motor.recibir([linea(t) for t in ("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", "¡Te has unido al Equipo Rojo!", "[250] [Jup] Ana: hola")])
    esperar(lambda: "Ana" in motor.consultas._respuestas)
    motor.cerrar()
    f = fotos[-1]
    ana = next(j for j in f.rivales if j.nick == "Ana")
    assert (f.jugadores, f.cupo, f.inventados, ana.rango, ana.nivel) == (2, 16, True, "Jup", 250)


def test_medianoche_no_borra_la_sala_y_reiniciar_si(tmp_path):
    archivo = tmp_path / "latest.log"
    usuario = "[23:59:00] [Client thread/INFO]: Setting user: YoMismo"

    def escribir(*lineas):
        archivo.write_text("".join(l + "\n" for l in lineas), "cp1252")

    escribir(usuario, linea("¡YoMismo se ha unido (1/16)!"), linea("¡Ana se ha unido (2/16)!"), linea("¡Beto se ha unido (3/16)!"))
    motor = Motor(Inventado(0), lambda foto: None)
    motor._vueltas = 1  # que no busque el registro de este PC
    motor._registro = Registro(archivo)
    motor.revisar()
    escribir(linea("¡Carla se ha unido (4/16)!"))
    motor.revisar()
    assert list(motor.sala.nicks) == ["Ana", "Beto", "Carla"]
    escribir("[00:10:00] [main/INFO]: Loading", usuario)
    motor.revisar()
    assert not motor.sala.visible and not motor.sala.nicks


def test_usuario_a_mitad_de_partida():
    s = sala_con("¡YoMismo se ha unido (1/16)!", "¡Ana se ha unido (2/16)!", INICIO)
    s.recibir(m.Usuario("YoMismo"))
    assert list(s.nicks) == ["Ana"]
    s.recibir(m.Usuario("MiOtraCuenta"))
    assert not s.nicks


def test_antiguedad():
    hoy = datetime(2026, 12, 30, 1)
    assert [antiguedad(datetime(2026, 12, d, 23), hoy) for d in (30, 29, 27)] == ["visto hoy", "visto ayer", "hace 3 días"]


def test_ajustes(tmp_path):
    f = tmp_path / "a.json"
    assert Ajustes.leer(f) == Ajustes()
    f.write_text('{"tecla": "F9", "tamano": "grande", "esquina": "centro", "minimizada": true, "ancho": 600}', "utf-8")
    a = Ajustes.leer(f)
    assert (a.tecla, a.tamano, a.esquina, a.minimizada, a.ancho) == ("F9", 1.0, "arriba-derecha", True, 600)
    f.write_text("roto", "utf-8")
    assert Ajustes.leer(f) == Ajustes()
