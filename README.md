# Overlay de BedWars para UniversoCraft

Una ventana en tu segundo monitor, o sobre el juego si tienes uno solo, que muestra las stats de los jugadores de tu sala de BedWars, ordenados del más al menos peligroso.

No modifica el juego ni le envía teclas: solo lee el registro de texto y las capturas que guarda Minecraft.

## Cómo se ve

**Lista completa**, con tu equipo abajo:

<img src="docs/lista-completa.png" width="560" alt="Lista de rivales ordenada por FKDR, con KDR, win rate y color según el peligro">

**Minimizada**, solo con los 3 más peligrosos:

<img src="docs/minimizada.png" width="560" alt="Ventana minimizada con tres rivales">

**Al copiar** para el chat con clic derecho:

<img src="docs/copiar.png" width="560" alt="Tres filas que dicen: Copiado, pega con Ctrl+V">

**Sobre el juego**, con un solo monitor:

<img src="docs/un-monitor.png" width="560" alt="Ventana pequeña y semitransparente con tres rivales, sobre un fondo de cielo y pasto">

Los jugadores y los números de estas imágenes son inventados.

## Instalación

### Qué necesitas

- Windows
- Dos monitores en modo "Extender", o [uno solo](#jugar-con-un-solo-monitor)
- Google Chrome
- Minecraft 1.8, normal o con Lunar Client
- [Python](https://www.python.org/downloads/) 3.12 o más nuevo. Al instalarlo, marca **Add python.exe to PATH**

### Pasos

1. En esta página, toca **Code → Download ZIP**.
2. Descomprímelo en una carpeta fija, como Documentos.
3. Haz doble clic en **`instalar.bat`** y espera a que diga "Instalado".
4. Abre **Overlay BedWars** desde el escritorio.
5. Entra a una sala de BedWars. Se abrirá Chrome y puede pedirte una verificación: resuélvela y deja esa ventana abierta. [¿Por qué se abre Chrome?](#por-qué-se-abre-chrome)

Los pasos 1 a 3 se hacen una sola vez.

### Si algo falla

| Problema | Solución |
|---|---|
| Windows advierte que el archivo viene de internet | Más información → Ejecutar de todas formas |
| "Falta Python" | Instálalo marcando **Add python.exe to PATH** y abre `instalar.bat` otra vez |
| Moviste la carpeta y el acceso directo no abre | Abre `instalar.bat` otra vez |
| No aparece la ventana | Toca F8. Con un solo monitor, revisa que esté activado "Mostrar sobre el juego" y que F11 use la ventana sin bordes |
| Arriba dice "Pausa" mucho rato | Mira si [Chrome](#por-qué-se-abre-chrome) está pidiendo una verificación |

Para desinstalarlo, borra la carpeta y el acceso directo.

## Funciones

### Ver quién es peligroso

Cada jugador muestra su **KDR**, su **win rate** y su **FKDR**. El color depende del FKDR:

| Color | FKDR |
|---|---|
| Rojo | 3.0 o más |
| Amarillo | De 1.2 a 3.0 |
| Verde | Menos de 1.2 |
| Celeste | Es de tu equipo |
| Gris | Sin stats |

La lista se actualiza sola cuando entra o sale alguien.

- **Buscando...**: todavía se están pidiendo sus stats. Una sala llena puede tardar unos minutos.
- **Sin datos**: no se encontró su perfil, o su perfil no muestra BedWars.

### Cargar la sala completa con Tab + F2

El chat no nombra a quienes ya estaban cuando entraste. Para agregarlos, mantén **Tab** y toca **F2**. En cerca de un segundo aparece "Tab leído" con la cantidad de jugadores. Durante la partida también reconoce a tu equipo.

Cuando una captura se lee bien, se manda a la papelera de Windows. Las demás no se tocan.

### Por qué se abre Chrome

Las stats están en la web de UniversoCraft, y el overlay las busca ahí usando una ventana de Chrome. A veces la web pide comprobar que eres una persona, y eso solo lo puedes resolver tú.

| Cuándo | Qué pasa |
|---|---|
| Se busca a alguien y esa ventana no está abierta | Se abre Chrome, en el segundo monitor si tienes |
| La web vuelve a pedir la verificación | La ventana puede pasar al frente. Resuélvela y la búsqueda sigue sola |
| Todos los de la sala ya están guardados con datos de menos de un día | No se abre |

- **Déjala abierta mientras juegas.** Puedes minimizarla. Si la cierras, se abrirá otra vez en la próxima búsqueda.
- La verificación puede repetirse varias veces en una tarde. Mientras esté pendiente, arriba dice "Pausa".
- Es un Chrome **aparte del tuyo**: no usa tus cuentas, tu historial ni tus contraseñas. No hace falta iniciar sesión en nada.
- Al cerrar el overlay, esa ventana queda abierta. Ciérrala tú cuando termines.

### Avisar a tu equipo por el chat

1. En el juego, abre el chat para liberar el mouse.
2. En el overlay, haz **clic** en un jugador, o **clic derecho** para copiar a los 3 rivales de más arriba. Sin usar el mouse, **F9** también copia a los 3.
3. Pega con **Ctrl+V** y envía.

Se copia así: `FlechaLenta kdr 2.3, IslaVerde kdr 1.4, Perla_Gris kdr 1.2`

### Recordar a los que ya viste

Las stats quedan guardadas en tu PC. Si te vuelve a tocar alguien conocido, aparece al instante. Los datos con más de un día se muestran con su antigüedad y se actualizan.

### Acomodar la ventana

| Acción | Cómo |
|---|---|
| Mostrar u ocultar | F8, o el ícono junto al reloj |
| Mover | Arrástrala; se pega a la esquina más cercana |
| Agrandar o achicar | Arrastra la esquina marcada en rosado |
| Cambiar el ancho o cuántos jugadores se ven | Arrastra el borde libre |
| Ver al resto de la lista | Rueda del mouse |
| Dejar solo a los 3 más peligrosos | Botón **–** |
| Volver al tamaño original | Botón **⋮** → Tamaño original |
| Menú: teclas, esquinas, ayuda y salir | Botón **⋮**, o clic derecho en el ícono junto al reloj |
| Cerrar | Botón **X** |

### Jugar con un solo monitor

Al abrirlo te pregunta si quieres mostrarlo **sobre el juego**. Si aceptas, aparece pequeño, algo transparente y solo con los 3 más peligrosos.

- Para jugar con **F11**, activa antes la **ventana sin bordes** (*borderless*) en las opciones del juego. En pantalla completa normal **no se ve**. En modo ventana, sí.
- **Mientras juegas**, el mouse lo atraviesa, así que no molesta.
- **Fuera del juego** (con Alt+Tab, por ejemplo) puedes moverlo, agrandarlo y usar sus botones, igual que en un segundo monitor.
- Usa **F8** para ocultarlo y **F9** para copiar a los 3 de arriba.
- Para desactivarlo: botón **⋮** → **Mostrar sobre el juego**.
- Chrome se abre en el mismo monitor. Resuelve la verificación antes de entrar a una sala.

Si conectas un segundo monitor, se pasa solo a ese.

### Cambiar las teclas

Botón **⋮** → **Cambiar teclas**. Haz clic en un cuadro, aprieta **la tecla que quieras** y guarda. Sirve cualquiera del teclado, sola o combinada con Ctrl, Alt o Shift.

Mientras el overlay está abierto, esa tecla deja de funcionar en los demás programas, incluido el juego. Si eliges una que se usa mucho, te avisa. Las que Windows u otro programa ya tienen tomadas, como F12, no se pueden usar.

### Otros ajustes

Están en `ajustes.json`, que se crea la primera vez que mueves la ventana. Edítalo con el overlay cerrado.

| Ajuste | Normal | Qué cambia |
|---|---|---|
| `fkdr_alto` | `3.0` | Desde qué FKDR es rojo |
| `fkdr_medio` | `1.2` | Desde qué FKDR es amarillo |
| `opacidad` | `0.95` | Qué tan transparente es, de 0 a 1 |
| `limpiar_capturas` | `true` | Mandar a la papelera las capturas de Tab ya leídas |
| `encima_opacidad` | `0.75` | Qué tan transparente es sobre el juego, de 0 a 1 |

## Privacidad

Todo queda en tu PC: tus ajustes, los jugadores guardados y la sesión de Chrome que usa el overlay. El overlay solo se conecta, a través de Chrome, con la web de stats de UniversoCraft para buscar cada nick.

**No compartas tu carpeta comprimida**, porque incluye todo eso. Comparte el enlace de esta página.

---

Es un proyecto independiente, sin relación oficial con UniversoCraft ni Mojang. Para saber cómo funciona por dentro, lee [docs/ARCHIVOS.md](docs/ARCHIVOS.md). La letra es [Minecraft-Font](https://github.com/IdreesInc/Minecraft-Font), con licencia SIL OFL 1.1.
