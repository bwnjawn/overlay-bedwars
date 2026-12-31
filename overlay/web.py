"""Consulta estadísticas de BedWars en stats.universocraft.com vía Chrome CDP."""
import logging
import os
import queue
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

from .proveedor import NoEncontrado, Reintentar, Stats

URL_BASE = "https://stats.universocraft.com"
DOMINIO = "stats.universocraft.com"
CDP_URL_DEFECTO = "http://127.0.0.1:9222"
PERFIL_DEFECTO = Path(__file__).resolve().parent.parent / ".perfil_chrome"

RANGOS = {"usu": "Usu", "mer": "Mer", "nep": "Nep", "jup": "Jup", "sat": "Sat"}
TAGS_VACIOS = {
    "area", "base", "br", "col", "embed", "hr", "img",
    "input", "link", "meta", "param", "source", "track", "wbr",
}
MARCAS_CLOUDFLARE = (
    "__cf_chl_",
    "cf-chl-",
    "cf-browser-verification",
    "challenges.cloudflare.com",
    "<title>just a moment",
    "<title>un momento",
    "verificación de seguridad",
    "attention required! | cloudflare",
)

JS_FETCH = """async ({ ruta, timeoutMs }) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
        const r = await fetch(ruta, {
            signal: controller.signal,
            credentials: "include",
            headers: { "Accept": "text/html,application/xhtml+xml" },
        });
        const html = await r.text();
        return {
            status: r.status,
            url: r.url,
            cf: r.headers.get("cf-mitigated"),
            retryAfter: r.headers.get("retry-after"),
            html,
        };
    } finally {
        clearTimeout(timer);
    }
}"""


def _entero(texto: str) -> int:
    digitos = re.sub(r"\D", "", texto)
    return int(digitos) if digitos else 0


def _decimal(texto: str) -> float:
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        return 0.0


def _dividir(a: int, b: int) -> float:
    return a / max(b, 1)


def _segundos_espera(retry_after: str | None, defecto: float = 60.0) -> float:
    if not retry_after:
        return defecto
    try:
        return max(float(retry_after.strip()), 10.0)
    except ValueError:
        return defecto


def _es_desafio_cloudflare(html: str) -> bool:
    bajo = html.lower()
    return any(marca in bajo for marca in MARCAS_CLOUDFLARE)


class _LectorPerfil(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tiene_perfil = False
        self.prefijo: list[str] = []
        self.badges: list[str] = []
        self.bedwars: dict[str, str] | None = None
        self.juegos: list[str] = []

        self._prefijo_prof = 0
        self._badge_prof = 0
        self._badge_actual: list[str] = []

        self._juego_tag: str | None = None
        self._juego_prof = 0
        self._titulo_prof = 0
        self._titulo: list[str] = []
        self._es_bedwars_href = False
        self._paneles_vistos = 0
        self._panel_prof = 0
        self._stats: dict[str, str] = {}

        self._stat_prof = 0
        self._nombre_prof = 0
        self._valor_prof = 0
        self._nombre: list[str] = []
        self._valor: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        if tag in TAGS_VACIOS:
            return
        atributos = dict(attrs)
        clases = set((atributos.get("class") or "").split())

        if "Profile" in clases:
            self.tiene_perfil = True

        if self._prefijo_prof > 0:
            if tag == "span":
                self._prefijo_prof += 1
        elif "NameTag__Prefix" in clases:
            self._prefijo_prof = 1

        if self._badge_prof > 0:
            if tag == "span":
                self._badge_prof += 1
        elif "Badge" in clases and "Badge--premium" not in clases:
            self._badge_prof = 1
            self._badge_actual = []

        if self._juego_tag is None:
            if "data-game" in atributos or "GameCard" in clases or "MainGame" in clases:
                self._juego_tag = tag
                self._juego_prof = 1
                self._titulo_prof = 0
                self._titulo = []
                self._es_bedwars_href = False
                self._paneles_vistos = 0
                self._panel_prof = 0
                self._stats = {}
            return

        if tag == self._juego_tag:
            self._juego_prof += 1

        if self._titulo_prof > 0:
            if tag == "h3":
                self._titulo_prof += 1
        elif "MainGame__Title" in clases or "GameCard__Title" in clases:
            self._titulo_prof = 1

        if tag == "a":
            href = (atributos.get("href") or "").rstrip("/").lower()
            if href.endswith("/tops/bedwars"):
                self._es_bedwars_href = True

        if self._panel_prof > 0:
            if tag == "div":
                self._panel_prof += 1
        elif "data-panel" in atributos:
            self._paneles_vistos += 1
            if self._paneles_vistos == 1:
                self._panel_prof = 1
            return

        if self._panel_prof == 0:
            return

        if self._stat_prof > 0:
            if tag == "div":
                self._stat_prof += 1
            if self._nombre_prof > 0:
                if tag == "p":
                    self._nombre_prof += 1
            elif "Stat__Name" in clases:
                self._nombre_prof = 1
                self._nombre = []
            if self._valor_prof > 0:
                if tag == "p":
                    self._valor_prof += 1
            elif "Stat__Value" in clases:
                self._valor_prof = 1
                self._valor = []
        elif "Stat" in clases:
            self._stat_prof = 1
            self._nombre_prof = 0
            self._valor_prof = 0
            self._nombre = []
            self._valor = []

    def handle_endtag(self, tag: str):
        if tag in TAGS_VACIOS:
            return

        if self._prefijo_prof > 0 and tag == "span":
            self._prefijo_prof -= 1

        if self._badge_prof > 0 and tag == "span":
            self._badge_prof -= 1
            if self._badge_prof == 0:
                texto = "".join(self._badge_actual).strip()
                if texto:
                    self.badges.append(texto)

        if self._juego_tag is None:
            return

        if self._titulo_prof > 0 and tag == "h3":
            self._titulo_prof -= 1

        if self._panel_prof > 0:
            if self._stat_prof > 0:
                if self._nombre_prof > 0 and tag == "p":
                    self._nombre_prof -= 1
                if self._valor_prof > 0 and tag == "p":
                    self._valor_prof -= 1
                if tag == "div":
                    self._stat_prof -= 1
                    if self._stat_prof == 0:
                        nombre = " ".join("".join(self._nombre).split()).lower()
                        valor = "".join(self._valor).strip()
                        if nombre:
                            self._stats[nombre] = valor
            if tag == "div":
                self._panel_prof -= 1

        if tag == self._juego_tag:
            self._juego_prof -= 1
            if self._juego_prof == 0:
                titulo = " ".join("".join(self._titulo).split()).lower()
                self.juegos.append(titulo)
                if self._es_bedwars_href or titulo == "bedwars":
                    self.bedwars = self._stats
                self._juego_tag = None

    def handle_data(self, data: str):
        if self._prefijo_prof > 0:
            self.prefijo.append(data)
        if self._badge_prof > 0:
            self._badge_actual.append(data)
        if self._juego_tag is None:
            return
        if self._titulo_prof > 0:
            self._titulo.append(data)
        if self._panel_prof > 0:
            if self._nombre_prof > 0:
                self._nombre.append(data)
            if self._valor_prof > 0:
                self._valor.append(data)


def _rango(lector: _LectorPerfil) -> str | None:
    candidatos = list(lector.badges)
    prefijo = re.sub(r"[^a-zA-Z]", "", "".join(lector.prefijo))
    if prefijo:
        candidatos.insert(0, prefijo)
    for candidato in candidatos:
        rango = RANGOS.get(candidato.strip().lower())
        if rango:
            return rango
    return None


def _sin_datos(url: str, motivo: str) -> None:
    """Deja anotado por qué un jugador quedó sin datos."""
    logging.warning("Sin datos: %s: %s", urllib.parse.urlparse(url).path, motivo)


def parsear_perfil(html: str, url_final: str = "/jugador/") -> Stats | None:
    lector = _LectorPerfil()
    lector.feed(html)
    lector.close()

    if not lector.tiene_perfil:
        if _es_desafio_cloudflare(html):
            logging.warning("Desafío de Cloudflare detectado en %s", url_final)
            raise Reintentar(15)
        bajo = html.lower()
        if "/jugador/" not in url_final.lower() or "no encontrado" in bajo or "no existe" in bajo:
            return _sin_datos(url_final, "la página dice que no existe, o llevó a otra dirección")
        logging.warning("Respuesta inesperada sin perfil en %s", url_final)
        raise Reintentar(60)

    if lector.bedwars is None:
        return _sin_datos(url_final, f"el perfil no muestra BedWars; muestra {lector.juegos}")

    bw = lector.bedwars
    victorias = _entero(bw.get("victorias", bw.get("victorias totales", "0")))
    partidas = _entero(bw.get("partidas jugadas", "0"))
    asesinatos = _entero(bw.get("asesinatos", "0"))
    muertes = _entero(bw.get("muertes", "0"))
    asesinatos_finales = _entero(bw.get("asesinatos finales", "0"))
    muertes_finales = _entero(bw.get("muertes finales", "0"))

    if not any((victorias, partidas, asesinatos, muertes, asesinatos_finales, muertes_finales)):
        return _sin_datos(url_final, f"BedWars está en 0 o con otros nombres: {bw}")

    fkdr = _dividir(asesinatos_finales, muertes_finales)
    if "asesinatos" in bw or "muertes" in bw:
        kdr = _dividir(asesinatos, muertes)
    else:
        kdr = _decimal(bw.get("kdr", "0"))
    tasa_victorias = min(_dividir(victorias, partidas), 1.0) if partidas > 0 else 0.0
    nivel = _entero(bw["nivel"]) if "nivel" in bw else None
    return Stats(
        fkdr=fkdr,
        kdr=kdr,
        victorias=tasa_victorias,
        nivel=nivel,
        rango=_rango(lector),
    )


def _host_puerto(cdp_url: str) -> tuple[str, int]:
    partes = urllib.parse.urlparse(cdp_url)
    host = partes.hostname or "127.0.0.1"
    puerto = partes.port or (443 if partes.scheme == "https" else 80)
    return host, puerto


def _puerto_abierto(host: str, puerto: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=timeout):
            return True
    except OSError:
        return False


def _buscar_chrome() -> str | None:
    rutas = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), r"Google\Chrome\Application\chrome.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), r"Google\Chrome\Application\chrome.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
    ]
    for ruta in rutas:
        if ruta and os.path.isfile(ruta):
            return ruta
    return shutil.which("chrome") or shutil.which("google-chrome")


def _pagina_en_desafio(page) -> bool:
    try:
        titulo = (page.title() or "").lower()
        if "un momento" in titulo or "just a moment" in titulo or "attention required" in titulo:
            return True
        return bool(page.evaluate(
            "() => !!document.querySelector("
            "'script[src*=\"challenges.cloudflare.com\"], iframe[src*=\"challenges.cloudflare.com\"]')"
        ))
    except Exception:
        return False


class _ClienteCDP:
    def __init__(
        self,
        cdp_url: str,
        perfil_dir: Path,
        pausa: float,
        timeout: float,
        auto_abrir: bool,
        posicion: tuple[int, int] | None = None,
    ):
        self.cdp_url = cdp_url
        self.perfil_dir = perfil_dir
        self.pausa = pausa
        self.timeout = timeout
        self.auto_abrir = auto_abrir
        self.posicion = posicion

        self._ultima = 0.0
        self._ultimo_reload_cf = 0.0
        self._pw = None
        self._browser = None
        self._page = None

    def _esperar_turno(self):
        falta = self.pausa - (time.monotonic() - self._ultima)
        if falta > 0:
            time.sleep(falta)

    def _reset_conexion(self):
        self._page = None
        self._browser = None
        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:
                pass
            self._pw = None

    def _abrir_chrome(self, puerto: int, url_inicial: str): 
        chrome = _buscar_chrome()
        if not chrome:
            logging.warning("No se encontró chrome.exe para abrirlo automáticamente")
            raise Reintentar(30)
        self.perfil_dir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(
            [
                chrome,
                f"--remote-debugging-port={puerto}",
                f"--user-data-dir={self.perfil_dir}",
                *([f"--window-position={self.posicion[0]},{self.posicion[1]}"] if self.posicion else []),
                url_inicial,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        host, _ = _host_puerto(self.cdp_url)
        limite = time.monotonic() + 10.0
        while time.monotonic() < limite:
            if _puerto_abierto(host, puerto):
                return
            time.sleep(0.25)

    def _asegurar_pagina(self, url_inicial: str):
        if self._browser is None or not self._browser.is_connected():
            self._reset_conexion()
            host, puerto = _host_puerto(self.cdp_url)
            if not _puerto_abierto(host, puerto):
                if not self.auto_abrir:
                    logging.warning("Chrome no está escuchando en %s", self.cdp_url)
                    raise Reintentar(15)
                logging.info("Abriendo Chrome en %s con perfil %s", self.cdp_url, self.perfil_dir)
                self._abrir_chrome(puerto, url_inicial)
                if not _puerto_abierto(host, puerto):
                    logging.warning("Chrome no respondió en %s tras iniciarlo", self.cdp_url)
                    raise Reintentar(20)
            try:
                from playwright.sync_api import sync_playwright
            except ImportError:
                logging.error("Falta playwright (.venv\\Scripts\\pip install playwright)")
                raise Reintentar(60)
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.connect_over_cdp(self.cdp_url)

        if not self._browser.contexts:
            logging.warning("Chrome conectado en %s sin contextos abiertos", self.cdp_url)
            raise Reintentar(15)
        ctx = self._browser.contexts[0]

        if self._page is not None and not self._page.is_closed() and DOMINIO in (self._page.url or ""):
            return self._page

        pagina = next((pg for pg in ctx.pages if not pg.is_closed() and DOMINIO in (pg.url or "")), None)
        if pagina is None:
            pagina = ctx.pages[0] if ctx.pages and not ctx.pages[0].is_closed() else ctx.new_page()
            pagina.goto(url_inicial, wait_until="domcontentloaded", timeout=int(self.timeout * 1000))
        self._page = pagina
        return pagina

    def _atender_cloudflare(self, page, url: str):
        if _pagina_en_desafio(page):
            logging.warning("Cloudflare pendiente: resuelve la verificación en Chrome")
            raise Reintentar(15)
        ahora = time.monotonic()
        if ahora - self._ultimo_reload_cf >= 30.0:
            self._ultimo_reload_cf = ahora
            try:
                page.bring_to_front()
                page.goto(url, wait_until="domcontentloaded", timeout=int(self.timeout * 1000))
            except Exception as e:
                logging.warning("No se pudo recargar la pestaña para renovar Cloudflare: %s", e)
        logging.warning("Sesión de Cloudflare vencida; resuelve la verificación en Chrome")
        raise Reintentar(15)

    def buscar(self, nick: str) -> Stats | None:
        nick_limpio = nick.strip()
        if not nick_limpio:
            return None
        nick_url = urllib.parse.quote(nick_limpio, safe="")
        ruta = f"/jugador/{nick_url}"
        url = f"{URL_BASE}{ruta}"

        self._esperar_turno()
        try:
            page = self._asegurar_pagina(url)
            if _pagina_en_desafio(page):
                logging.warning("Cloudflare pendiente en Chrome; esperando verificación")
                raise Reintentar(15)
            res = page.evaluate(JS_FETCH, {"ruta": ruta, "timeoutMs": int(self.timeout * 1000)})
        except Reintentar:
            raise
        except Exception as e:
            logging.warning("Error consultando %s vía Chrome CDP: %s", nick_limpio, e)
            self._reset_conexion()
            raise Reintentar(15)
        finally:
            self._ultima = time.monotonic()

        status = int(res.get("status") or 0)
        url_final = str(res.get("url") or url)
        html = str(res.get("html") or "")
        cf = (res.get("cf") or "").lower()
        retry_after = res.get("retryAfter")

        if status == 404:
            logging.warning("La web respondió 404 para %s; puede ser falso", ruta)
            raise NoEncontrado
        if status == 429:
            espera = _segundos_espera(retry_after)
            logging.warning("Límite de consultas (429) para %s; esperando %s s", nick_limpio, espera)
            raise Reintentar(espera)
        if status == 403 and (cf == "challenge" or _es_desafio_cloudflare(html)):
            self._atender_cloudflare(page, url)
        if status != 200:
            logging.warning("UniversoCraft respondió HTTP %s para %s", status, nick_limpio)
            raise Reintentar(60)
        if _es_desafio_cloudflare(html) and 'class="Profile"' not in html:
            self._atender_cloudflare(page, url)
        return parsear_perfil(html, url_final)

    def cerrar(self):
        self._reset_conexion()


class Web:
    inventado = False

    def __init__(
        self,
        pausa: float = 0.5,
        timeout: float = 10.0,
        cdp_url: str = CDP_URL_DEFECTO,
        perfil_dir: str | Path | None = None,
        auto_abrir: bool = True,
        posicion: tuple[int, int] | None = None,  # dónde abrir Chrome
    ):
        self.pausa = pausa
        self.timeout = timeout
        self.cdp_url = cdp_url
        self.perfil_dir = Path(perfil_dir) if perfil_dir else PERFIL_DEFECTO
        self.auto_abrir = auto_abrir
        self.posicion = posicion

        self._lock = threading.Lock()
        self._cola: queue.Queue[tuple[str, queue.Queue] | None] | None = None
        self._hilo: threading.Thread | None = None

    def _bucle(self, cola: queue.Queue):
        cliente = _ClienteCDP(
            cdp_url=self.cdp_url,
            perfil_dir=self.perfil_dir,
            pausa=self.pausa,
            timeout=self.timeout,
            auto_abrir=self.auto_abrir,
            posicion=self.posicion,
        )
        try:
            while True:
                item = cola.get()
                if item is None:
                    break
                nick, respuesta = item
                try:
                    respuesta.put((True, cliente.buscar(nick)))
                except BaseException as e:
                    respuesta.put((False, e))
        finally:
            cliente.cerrar()

    def buscar(self, nick: str) -> Stats | None:
        respuesta: queue.Queue = queue.Queue(maxsize=1)
        with self._lock:
            if self._hilo is None or not self._hilo.is_alive() or self._cola is None:
                self._cola = queue.Queue()
                self._hilo = threading.Thread(
                    target=self._bucle,
                    args=(self._cola,),
                    name="universocraft-cdp",
                    daemon=True,
                )
                self._hilo.start()
            self._cola.put((nick, respuesta))
        ok, valor = respuesta.get()
        if ok:
            return valor
        raise valor

    def cerrar(self):
        with self._lock:
            hilo, cola = self._hilo, self._cola
            self._hilo = None
            self._cola = None
            if cola is not None:
                cola.put(None)
        if hilo is not None and hilo.is_alive():
            hilo.join(timeout=5.0)