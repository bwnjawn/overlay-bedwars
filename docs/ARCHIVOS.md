# Guía de archivos

Qué hace cada archivo, con cuáles se conecta y qué relación tiene con **`overlay/web.py`**, el que trae las stats reales.

## La idea en un minuto

```
CHAT      registro.py → mensajes.py ─────────┐
                                             ├→ sala.py ─→ motor.py ─→ ventana.py ─→ pantalla
TAB + F2  capturas.py → letras.py → tab.py ──┘                ↑          dibujo.py
                                                              │
STATS     web.py → proveedor.py → consultas.py ───────────────┘
```

1. El chat y Tab dicen **quién** está en la sala.
2. Con esos nicks se piden **las stats**.
3. `motor.py` junta las dos cosas y la ventana las muestra.

## Cómo están guardados

```
overlay-bedwars/
├── instalar.bat           prepara todo la primera vez
├── abrir.bat              abre el programa
├── crear-acceso.ps1       pone un acceso directo en el escritorio
├── README.md              cómo instalarlo y usarlo
├── requirements.txt       librerías que necesita
├── pytest.ini             dónde están las pruebas
├── .gitignore             lo que Git nunca debe guardar
├── ajustes.json           tus preferencias (se crea solo, no se sube)
├── overlay.log            avisos y errores (se crea solo, no se sube)
├── docs/
│   ├── ARCHIVOS.md        esta guía
│   ├── lista-completa.png
│   └── minimizada.png
├── overlay/               EL PROGRAMA
│   ├── __init__.py        vacío: le dice a Python que esta carpeta es un paquete
│   ├── __main__.py        el arranque
│   │
│   ├── registro.py        chat: lee el archivo
│   ├── mensajes.py        chat: entiende cada línea
│   ├── sala.py            quién está en la sala
│   │
│   ├── capturas.py        Tab: encuentra la captura nueva
│   ├── letras.py          Tab: carga la letra del juego
│   ├── tab.py             Tab: lee los nicks
│   │
│   ├── proveedor.py       stats: define qué forma tienen
│   ├── web.py             stats: las trae de la web
│   ├── consultas.py       stats: las pide de a una
│   ├── guardadas.py       stats: recuerda las ya vistas
│   │
│   ├── motor.py           junta todo
│   │
│   ├── ventana.py         la ventana y el mouse
│   ├── dibujo.py          cómo se ve
│   ├── medidas.py         cuentas de tamaño y posición
│   ├── monitores.py       cuál es el monitor del juego y cuál el segundo
│   ├── encima.py          con un monitor: quedar sobre el juego y dejar pasar el mouse
│   ├── opciones.py        el menú de los tres puntos, cambiar teclas y ayuda
│   ├── tecla.py           F8 y F9
│   ├── ajustes.py         lee y guarda ajustes.json
│   ├── ejemplo.py         una sala inventada para probar
│   ├── isla.ico           el ícono del acceso directo, de la ventana y de junto al reloj (dibujos: docs/icono.svg y docs/icono-chico.svg)
│   └── letra/             la letra Minecraft y su licencia
└── tests/                 pruebas automáticas
    ├── test_arranque.py   que al abrir se encienda todo
    ├── test_web.py        lectura del perfil, sin internet
    ├── test_overlay.py    chat, sala, stats y ajustes
    ├── test_tab.py        lectura de Tab
    └── test_ventana.py    medidas y tecla
```

También verás `.venv/`, con Python y las librerías, y carpetas `__pycache__/`, que Python crea para arrancar más rápido. No se editan ni se suben.

## Qué hace cada archivo

**Importa** es lo que usa de otros archivos del proyecto. **Entrega** es lo que otros usan de él.

### Quién está en la sala

| Archivo | Para qué sirve | Importa | Entrega | ¿Relación con `web.py`? |
|---|---|---|---|---|
| `registro.py` | Lee las líneas nuevas de `latest.log`, 4 veces por segundo | — | `Registro`, `buscar_registros`, `el_mas_reciente` | No |
| `mensajes.py` | Convierte una línea del chat en un aviso: entró, murió, empezó la partida | — | `leer` y los avisos `Entra`, `Chat`, `Empieza`… | No |
| `capturas.py` | Vigila la carpeta de capturas y manda a leer la nueva. Si sirvió, la envía a la papelera | `letras`, `tab` | `Capturas` | No |
| `letras.py` | Saca el dibujo de cada letra del paquete de texturas | — | `Letra`, `cargar`, `a_matriz` | No |
| `tab.py` | Compara la captura con esas letras y obtiene nick, rango y color de equipo | `letras`, `mensajes` | `EnTab`, `leer` | No |
| `sala.py` | Lleva la lista de la sala y quiénes son de tu equipo | `mensajes`, `tab` | `Sala` | Indirecta: de aquí salen los nicks que recibirás |

### Las stats

| Archivo | Para qué sirve | Importa | Entrega | ¿Relación con `web.py`? |
|---|---|---|---|---|
| `proveedor.py` | Define qué son unas stats y elige de dónde salen. Hoy usa `Web`; `Inventado` queda para `--ejemplo` | `web` | `Stats`, `Reintentar`, `Proveedor`, `Inventado`, `crear_proveedor` | **Directa: es el único que se conecta con él** |
| `consultas.py` | Pide un nick a la vez, en un hilo aparte. Si la web dice "no existe", espera e insiste | `proveedor`, `guardadas` | `Consultas` | **Es quien llama a tu `buscar(nick)`** |
| `guardadas.py` | Guarda en `data/bedwars_stats.db` las stats encontradas, con su fecha | `proveedor` | `Guardadas` | Indirecta: guarda lo que devuelve |

### Unir y mostrar

| Archivo | Para qué sirve | Importa | Entrega | ¿Relación con `web.py`? |
|---|---|---|---|---|
| `motor.py` | Junta sala y stats, ordena por FKDR y arma una `Foto` de lo que se muestra | `registro`, `mensajes`, `sala`, `capturas`, `tab`, `consultas`, `proveedor` | `Motor`, `Foto`, `Jugador`, `antiguedad` | Indirecta: lee `inventado`, `fkdr`, `nivel` y `rango` |
| `dibujo.py` | Pinta filas, colores y números | `motor` | `Vista`, `pintar` y las medidas de las filas | Indirecta: muestra `fkdr`, `kdr`, `victorias` y `fecha` |
| `ventana.py` | Mover, agrandar, minimizar, ocultar y copiar stats con un clic | `dibujo`, `medidas`, `ajustes`, `motor` | `Ventana` | No |
| `medidas.py` | Las cuentas para que nunca salga del segundo monitor | — | `Area` y sus funciones | No |
| `tecla.py` | Escucha F8 aunque estés en el juego | — | `Tecla` | No |
| `ajustes.py` | Lee y guarda tus preferencias | — | `Ajustes` | No |
| `ejemplo.py` | Llena una sala inventada con `--ejemplo` | `motor` | `llenar` | No: en ese modo se usan stats inventadas |
| `__main__.py` | Enciende todo y pone el ícono junto al reloj | `ajustes`, `ejemplo`, `motor`, `proveedor`, `tecla`, `ventana` | — | Indirecta: llama a `crear_proveedor()` al abrir y a `cerrar()` al salir |

## El archivo de la web: `overlay/web.py`

Está separado de `proveedor.py` para que, si la web cambia, solo se toque ese archivo. Aquí está lo mínimo que el resto del programa espera de él; por dentro puede tener todo lo que necesite.

### Lo que importa

```python
from .proveedor import NoEncontrado, Reintentar, Stats
```

Nada más del proyecto. No necesita saber de la sala, la ventana ni las capturas.

### Lo que entrega

Una clase, `Web`, con dos cosas:

| Qué | Tipo | Quién lo usa |
|---|---|---|
| `inventado = False` | verdadero o falso | `motor.py`, para quitar el aviso "Datos inventados" |
| `buscar(nick)` | recibe un texto, devuelve `Stats` o `None` | `consultas.py` |

### Lo que recibe y lo que devuelve

`nick` llega como texto, con las mismas mayúsculas que en el juego. Hay cuatro respuestas posibles:

| Situación | Qué hacer | Qué se ve |
|---|---|---|
| Lo encontró | `return Stats(...)` | Sus números |
| Es seguro que no tiene datos | `return None` | "Sin datos" |
| La web dice que no existe (404) | `raise NoEncontrado` | "Buscando...", y "Sin datos" al tercer intento |
| Falló o hay que esperar | `raise Reintentar(60)` | "Buscando...", y vuelve a intentar en 60 segundos |

Los campos de `Stats`:

| Campo | Tipo | Obligatorio | Cómo se obtiene | Dónde termina |
|---|---|---|---|---|
| `fkdr` | número | Sí | asesinatos finales ÷ muertes finales | Orden de la lista, color de la franja y número grande |
| `kdr` | número | Sí | asesinatos ÷ muertes | Columna KDR |
| `victorias` | número de 0 a 1 | Sí | victorias ÷ partidas | Columna Win rate: `0.41` se ve como 41% |
| `nivel` | entero | No | como venga | "Nivel 87". Si el chat ya lo mostró, vale el del chat |
| `rango` | texto | No | `Usu`, `Mer`, `Nep`, `Jup` o `Sat` | Color del nick. Si el chat o Tab ya lo mostraron, vale ese |
| `fecha` | fecha y hora | No: se pone la actual | cuándo se obtuvo | "visto hoy", "hace 3 días" |

### Un ejemplo mínimo

No es el archivo real, solo muestra la forma:

```python
"""Trae las stats de un jugador desde la web."""
from .proveedor import NoEncontrado, Reintentar, Stats


def dividir(a, b):
    return a / max(b, 1)  # con 0 muertes, divide por 1


class Web:
    inventado = False

    def buscar(self, nick):
        datos = self._pedir(nick)
        if datos is None:
            return None
        return Stats(
            fkdr=dividir(datos["asesinatos_finales"], datos["muertes_finales"]),
            kdr=dividir(datos["asesinatos"], datos["muertes"]),
            victorias=dividir(datos["victorias"], datos["partidas"]),
        )

    def _pedir(self, nick):
        # Aquí se traen los datos de ese nick.
        # Los nombres de arriba ("asesinatos_finales"...) son de ejemplo: usa los de tu fuente.
        # Si no existe:        return None
        # Si falla o demora:   raise Reintentar(60)
        raise NotImplementedError
```

### Cómo se conecta

Al final de `proveedor.py`:

```python
def crear_proveedor() -> Proveedor:
    from .web import Web  # aquí adentro, porque web.py también importa a proveedor.py
    return Web()
```

El `import` va dentro de la función a propósito. Arriba del archivo, cada uno esperaría al otro y Python daría error.

### Lo que ya está resuelto

- **Hilos:** `buscar` corre aparte, así que puede demorar sin congelar la ventana.
- **Repetidos:** no pide dos veces al mismo jugador mientras el programa esté abierto.
- **Cambio de sala:** deja de pedir a los jugadores de la sala anterior.
- **Errores inesperados:** los anota y espera 60 segundos.

Conviene que ponga un tiempo máximo a cada pedido, por ejemplo 10 segundos. Va uno a la vez: si uno se queda pegado, los demás esperan.

### Cómo probarlo

Desde la carpeta del proyecto, sin abrir el juego:

```powershell
.venv\Scripts\python -c "from overlay.proveedor import crear_proveedor; print(crear_proveedor().buscar('NICK'))"
```

Los avisos y errores quedan en `overlay.log`. Para verlos en el momento, cierra el overlay y ábrelo así:

```powershell
.venv\Scripts\python -m overlay
```

### Cuidados

- Una clave nunca va escrita en `web.py`. Va en un archivo `.env`, que Git ya ignora. El programa todavía no lo lee: habría que agregarlo.
- Si usa una librería nueva, como `requests`, hay que sumarla a `requirements.txt`.

## Pruebas

```powershell
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest
```

No usan internet ni tus registros, y todos los nicks son inventados. Para ver la ventana sin entrar a jugar: `.\abrir.bat --ejemplo`.
