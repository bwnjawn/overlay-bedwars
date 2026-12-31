from overlay import medidas as q
from overlay.tecla import entender, nombrar

TELE = q.Area(1920, 0, 1280, 672)


def test_esquinas():
    assert q.lugar("arriba-derecha", TELE, 560, 600) == (2624, 16)
    assert q.lugar("abajo-izquierda", TELE, 560, 200) == (1936, 456)
    assert q.esquina_cercana(1930, 400, 560, 200, TELE) == "abajo-izquierda"


def test_nunca_entra_al_monitor_del_juego():
    assert q.dentro(300, -50, 560, 200, TELE) == (1920, 0)
    assert q.dentro(9000, 9000, 560, 200, TELE) == (2640, 472)


def test_todo_cabe():
    for tamano in (0.1, 1, 9):
        for fijo in (48, 78, 148):
            t = q.tamano_valido(tamano, 560, fijo, TELE)
            alto = q.alto_valido(0, fijo, 15 * 44, t, TELE)
            assert 560 * t <= TELE.ancho - 32 + 0.01 and alto * t <= TELE.alto - 32 + 0.01


def test_menos_jugadores_a_la_vista():
    assert q.alto_valido(300, 148, 11 * 44, 1, TELE) == 300
    assert q.alto_valido(10, 148, 11 * 44, 1, TELE) == 148 + 132
    assert q.alto_valido(500, 148, 2 * 44, 1, TELE) == 148 + 88


def test_teclas():
    assert entender("F8") == (0, 0x77)
    assert entender("Ctrl+Alt+b") == (3, 0x42)
    assert entender("B") == (0, 0x42)
    assert entender("Shift+NumMas") == (4, 0x6B)
    assert entender("Raro+B") is entender("F99") is entender("") is entender("Ctrl") is None


def test_toda_tecla_tiene_un_nombre_que_se_entiende():
    for codigo in range(8, 255):
        nombre = nombrar(codigo)
        assert not nombre or entender(nombre) == (0, codigo), (codigo, nombre)
