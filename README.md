# Overlay de BedWars para UniversoCraft

Muestra en el segundo monitor qué rivales de tu sala son más peligrosos. Lee el registro de texto que escribe Minecraft: no modifica el juego, no le envía teclas y nunca se dibuja encima de él.

> **Estado: primera versión.** Detecta a los jugadores reales de la sala y muestra sus stats. A veces la web responde por error que alguien no existe. Con `--ejemplo` las stats son inventadas y la ventana lo avisa.

| Lista completa | Minimizada |
|---|---|
| ![Lista completa de rivales, ordenada por FKDR](docs/lista-completa.png) | ![Ventana minimizada, con tres rivales](docs/minimizada.png) |

## Instalar y abrir

Necesita Windows, dos monitores, Google Chrome y Minecraft 1.8, normal o con Lunar Client.

1. Instala [Python](https://www.python.org/downloads/) 3.12 o más nuevo. Al instalarlo, marca "Add python.exe to PATH".
2. Descarga el proyecto (**Code → Download ZIP**) y descomprímelo en una carpeta fija, como Documentos.
3. Doble clic en `instalar.bat`. Deja "Overlay BedWars" en el escritorio.
4. Ábrelo desde ahí. La primera vez que busque stats se abrirá Chrome, y puede pedirte una verificación.

Si Windows advierte que el archivo viene de internet: "Más información → Ejecutar de todas formas". Si mueves la carpeta, abre `instalar.bat` otra vez. Para desinstalar, borra la carpeta y el acceso directo.

No compartas tu carpeta comprimida: ahí quedan tus registros y tu sesión de Chrome. Comparte el enlace del repositorio.

Para verla con una sala de ejemplo, sin entrar a jugar: `.\abrir.bat --ejemplo`.

## Usar la ventana

| Acción | Cómo |
|---|---|
| Mover | Se arrastra de cualquier parte y se pega a la esquina más cercana. No puede entrar al monitor principal |
| Agrandar o achicar todo | Se arrastra la esquina libre, marcada en rosado al pasar el mouse |
| Cambiar el ancho | Se arrastra el borde libre del costado |
| Ver más o menos jugadores | Se arrastra el borde libre de arriba o abajo. El resto se ve con la rueda |
| Copiar el KDR de alguien | Clic en su fila. En el juego: abre el chat, haz clic en el jugador y pega con Ctrl+V |
| Copiar a los 3 rivales de más arriba | Clic derecho en la ventana. Va en un solo mensaje: sin rango, el servidor deja escribir una vez cada 3 segundos |
| Minimizar | Deja a los 3 rivales con más FKDR |
| Mostrar u ocultar | F8, o el ícono junto al reloj |
| Conocer a toda la sala | En el juego, F2 con Tab abierto |
| Cerrar el programa | La X, o clic derecho en ese ícono → Salir |

### Leer Tab con F2

El chat no nombra a quienes ya estaban cuando entraste. Para tenerlos a todos, mantén Tab y toca F2: en cerca de un segundo se suman a la lista, y abajo aparece "Tab leído: 16 jugadores". También se conoce el rango de quienes lo muestran ahí.

- Compara cada letra con las de tu paquete de texturas. Lo que no calza lo descarta, no lo adivina.
- Durante la partida también reconoce a tu equipo, por el color.
- Si cambias de paquete o de escala de interfaz, toma los nuevos de `options.txt`.
- Solo mira las capturas que saques con el overlay abierto y dentro de una sala. Si leyó bien la lista, manda la captura a la papelera de Windows; las demás no las toca.

Si arriba dice "Pausa", falló la última búsqueda. Se reintenta sola; el motivo queda en `overlay.log`.

La web dice "no existe" de jugadores que sí existen cuando recibe muchas preguntas seguidas. Por eso, tras dos seguidos, se espera 30 segundos (arriba dice "Pausa") y se sigue. "Sin datos" aparece recién al tercer intento con el mismo jugador, o si su perfil no tiene BedWars.

El rango y el nivel nunca se inventan: si no se conocen, se muestra solo el nick, en gris.

Con un solo monitor no se muestra: el principal es el del juego.

## Ajustes

`ajustes.json` se crea la primera vez que mueves o cambias la ventana. Se edita con el programa cerrado.

| Ajuste | Normal | Qué es |
|---|---|---|
| `tecla` | `"F8"` | F1 a F24, o una combinación como `"Ctrl+Alt+B"` |
| `fkdr_alto` | `3.0` | Desde aquí, rojo |
| `fkdr_medio` | `1.2` | Desde aquí, amarillo. Menos es verde |
| `opacidad` | `0.95` | De 0 a 1 |
| `limpiar_capturas` | `true` | Mandar a la papelera las capturas de Tab ya leídas |

## Cómo funciona

La explicación archivo por archivo está en [docs/ARCHIVOS.md](docs/ARCHIVOS.md).

```
latest.log → registro.py → mensajes.py → sala.py ┐
                                                 ├→ motor.py → ventana.py
  captura → capturas.py → letras.py → tab.py ────┤
             proveedor.py → consultas.py ────────┘
```

| Archivo | Qué hace |
|---|---|
| `registro.py` | Lee las líneas nuevas del registro, 4 veces por segundo |
| `mensajes.py` | Entiende cada línea: quién entró, quién murió, cuándo empieza |
| `sala.py` | Lleva la lista de la sala y quiénes son de tu equipo |
| `capturas.py`, `letras.py`, `tab.py` | Encuentran la captura nueva, cargan la letra del juego y leen la lista |
| `web.py` | Trae las stats de un jugador desde la web |
| `proveedor.py` | Define la forma de las stats y elige de dónde salen |
| `consultas.py` | Pide a un jugador a la vez, sin repetir, y olvida la sala anterior |
| `guardadas.py` | Recuerda las stats ya vistas en `data/bedwars_stats.db`. Con más de un día se muestran igual, pero se vuelven a pedir |
| `motor.py` | Une todo, fuera del hilo de la ventana |
| `ventana.py`, `dibujo.py`, `medidas.py` | La ventana, cómo se pinta y las cuentas de tamaño |

### Conectar otra fuente de datos

Una clase con `buscar(nick)` y cuatro respuestas posibles:

```python
class MiProveedor:
    inventado = False

    def buscar(self, nick):
        ...
        return Stats(fkdr=2.4, kdr=1.5, victorias=0.41, nivel=87, rango="Jup")
        # return None             es seguro que no tiene datos
        # raise NoEncontrado()    dice que no existe, pero puede ser un error
        # raise Reintentar(60)    falló: intentar de nuevo en 60 segundos
```

Después, `crear_proveedor()` debe devolver `MiProveedor()`. El rango y el nivel que aparecen en el chat o en Tab tienen prioridad.

### Cuántos nombres revela el registro

El chat no nombra a quienes ya estaban en la sala, así que sin usar F2 la lista se completa de a poco. Medido en 1.032 partidas de 16 que duraron 2 minutos o más:

| Momento | Rivales y compañeros conocidos |
|---|---|
| Al empezar | 61 % |
| A los 30 segundos | 63 % |
| Al minuto | 81 % |
| A los 2 minutos | 95 % |

## Falta

- Probar la lectura de Tab con más capturas reales. Hasta ahora, solo con escala de interfaz 2 y un paquete.

Descartado: agrupar rivales por equipo, porque el registro casi no lo dice, y mostrarla encima del juego.

## Pruebas

```powershell
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest
```

## Privacidad

No subas registros, capturas, `ajustes.json`, `overlay.log` ni nicks reales. `.gitignore` ya deja fuera los registros, los ajustes y las bases de datos. Las pruebas y las imágenes usan nicks inventados.

La letra es [Minecraft-Font](https://github.com/IdreesInc/Minecraft-Font), con licencia SIL OFL 1.1.
