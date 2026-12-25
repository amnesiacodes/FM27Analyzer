"""Siyah pencere göstermeden kuran, açan ve kapatan küçük başlatıcı. Yalnızca standart kütüphaneyi kullanır.

Baslat.bat ve masaüstü kısayolu bu dosyayı pythonw ile çalıştırır. Windows'ta uygulama kendi penceresinde açılır;
o pencere bu dosyanın `--window` ile açılan ikinci kopyasıdır. Pencere kapanınca hepsi kapanır.
"""
from __future__ import annotations

import http.client
import math
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter.font import Font

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV / "kurulu.txt"  # kurulumu biten requirements.txt kopyası
PORT_FILE = VENV / "port.txt"  # çalışan uygulamanın portu
LOG = VENV / "gunluk.txt"
WINDOW_DATA = VENV / "pencere"  # pencerenin önbelleği
SHORTCUT_MARK = VENV / "kisayol.txt"  # kısayolun gösterdiği klasör
ICON = ROOT / "data" / "icon.ico"
WINDOWS = os.name == "nt"
START_TIMEOUT = 120
WINDOW_TIMEOUT = 60
TITLE = "FM27 Kadro ve Taktik Analizi"  # uygulama penceresi; başlatıcının başlığı bundan farklı olmalı
SHORTCUT_NAME = "FM27 Analiz"
APP_ID = "amnesiacodes.FM27Analyzer"
WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"  # Microsoft'un kendi kurulum dosyası
NO_WEBVIEW2 = 3  # pencerenin çıkış kodu
# Arayüzle aynı renkler (.streamlit/config.toml, src/style.css)
BACKGROUND, PANEL, EDGE, INK, INK_BODY, INK_SOFT = "#08090a", "#141516", "#262727", "#f7f8f8", "#d0d6e0", "#8a8f98"
ACCENT, ACCENT_HOVER, PANEL_HOVER = "#e5e5e6", "#ffffff", "#1f2022"

# Başlatıcı kapanınca ya da çökünce stdin kapanır ve uygulama da kapanır; arkada gizli süreç kalmaz.
SERVER = """
import os, sys, threading
pipe = os.dup(0)  # Windows'ta okunan stdin'e başka kod dokunursa kilitlenir; boruyu ayırıp yerine boş girdi koy
os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
threading.Thread(target=lambda: (os.read(pipe, 1), os._exit(0)), daemon=True).start()
from streamlit.web.cli import main
sys.argv = ["streamlit", "run", "app.py", "--server.headless", "true", "--server.port", sys.argv[1]]
main()
"""


class LaunchError(Exception):
    """Kullanıcıya gösterilecek, ne yapacağını da söyleyen hata."""


class WindowError(LaunchError):
    """Uygulama çalışıyor ama kendi penceresi açılamadı."""


class MissingWebView2(WindowError):
    """Pencerenin dayandığı Windows bileşeni kurulu değil."""


class Cancelled(Exception):
    """Kullanıcı pencereyi kapattı."""


def venv_python(windowed: bool = False) -> Path:
    if WINDOWS:
        return VENV / "Scripts" / ("pythonw.exe" if windowed else "python.exe")
    return VENV / "bin" / "python"


def base_python() -> str:
    """pythonw ile açılmış olsak da kurulumu çıktısı okunabilen python ile yapar."""
    console = Path(sys.base_prefix) / "python.exe"
    return str(console) if WINDOWS and console.exists() else sys.executable


def is_ready(port: int) -> bool:
    connection = http.client.HTTPConnection("localhost", port, timeout=2)
    try:
        connection.request("GET", "/_stcore/health")
        return connection.getresponse().read().strip() == b"ok"
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def running_port() -> int | None:
    """Bu klasördeki uygulama zaten açıksa portunu verir."""
    try:
        port = int(PORT_FILE.read_text("ascii"))
    except (OSError, ValueError):
        return None
    return port if 0 < port < 65536 and is_ready(port) else None


def free_port(first: int = 8501, count: int = 50) -> int:
    for port in range(first, first + count):
        try:
            socket.create_connection(("localhost", port), timeout=0.5).close()
        except OSError:
            return port
    raise LaunchError("Boş bağlantı noktası bulunamadı. Bilgisayarı yeniden başlatıp tekrar dene.")


class Launcher:
    """Kurulum ve süreç yönetimi; pencereden bağımsızdır. `report` durum metnini alır."""

    def __init__(self, report=lambda text: None):
        self.report = report
        self.process: subprocess.Popen | None = None  # kurulum adımı, sonra uygulamanın kendisi
        self.window: subprocess.Popen | None = None
        self.cancelled = False
        self._lock = threading.Lock()

    def _spawn(self, args: list[str], slot: str = "process", **kwargs) -> subprocess.Popen:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        with self._lock:
            if self.cancelled:
                raise Cancelled
            process = subprocess.Popen(
                args, cwd=ROOT, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                **{"stderr": subprocess.STDOUT, **kwargs},
            )
            setattr(self, slot, process)
            return process

    def _run(self, args: list[str], problem: str) -> None:
        with self._spawn(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as process:
            lines = []
            for raw in process.stdout:
                line = raw.decode("utf-8", "replace").rstrip()
                lines.append(line)
                if match := re.match(r"\s*Collecting ([\w.-]+)", line):
                    self.report(f"Gerekli parçalar indiriliyor: {match[1]}")
                elif line.startswith("Installing collected"):
                    self.report("İndirilenler kuruluyor. Bu adım biraz sürebilir.")
        if self.cancelled:
            raise Cancelled
        if process.returncode:
            if VENV.is_dir():
                LOG.write_text("\n".join(lines), "utf-8")
            raise LaunchError(problem)

    def _venv_works(self) -> bool:
        """Klasör taşınmış ya da Python kaldırılmışsa eski ortam çalışmaz."""
        if not venv_python().exists():
            return False
        try:
            process = self._spawn([str(venv_python()), "-c", "import pip"], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL)
        except OSError:
            return False
        return process.wait() == 0

    def install(self) -> None:
        if not self._venv_works():
            self.report("İlk kurulum yapılıyor. Birkaç dakika sürebilir.")
            self._run([base_python(), "-m", "venv", "--clear", str(VENV)],
                      "Kurulum klasörü hazırlanamadı. Uygulamayı Belgeler klasörüne taşıyıp tekrar dene.")
        wanted = REQUIREMENTS.read_bytes()
        if STAMP.exists() and STAMP.read_bytes() == wanted:
            return
        self.report("Gerekli parçalar indiriliyor.")
        self._run([str(venv_python()), "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
                   "-r", str(REQUIREMENTS)],
                  "Gerekli parçalar indirilemedi. İnternet bağlantını kontrol edip tekrar dene.")
        STAMP.write_bytes(wanted)

    def serve(self) -> int:
        self.report("Uygulama açılıyor.")
        port = free_port()
        LOG.write_bytes(b"")
        with LOG.open("ab") as log:
            process = self._spawn([str(venv_python()), "-c", SERVER, str(port)], stdin=subprocess.PIPE, stdout=log)
        deadline = time.monotonic() + START_TIMEOUT
        while not is_ready(port):
            if self.cancelled:
                raise Cancelled
            if process.poll() is not None or time.monotonic() > deadline:
                self._end(process)
                raise LaunchError("Uygulama açılamadı. Tekrar dene, olmazsa ayrıntıların ekran görüntüsünü al.")
            time.sleep(0.3)
        PORT_FILE.write_text(str(port), "ascii")
        return port

    def open_window(self, port: int) -> None:
        """Uygulamanın penceresini açar ve sayfa görünene kadar bekler."""
        self.report("Uygulama açılıyor.")
        with LOG.open("ab") as log:
            window = self._spawn([str(venv_python()), str(Path(__file__).resolve()), "--window", str(port)], "window",
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
        shown = window.stdout.readline().strip() == b"acik"  # pencere kapanırsa boş döner
        window.stdout.close()
        if self.cancelled:
            raise Cancelled
        if shown:
            return
        code = window.wait()
        self.window = None
        if code == NO_WEBVIEW2:
            raise MissingWebView2("Uygulama penceresi için Microsoft'un ücretsiz WebView2 bileşeni gerekiyor. "
                                  "İndir'e bas, inen dosyayı aç, kurulum bitince Tekrar dene'ye bas.")
        if code:
            raise WindowError("Uygulama penceresi açılamadı. Tekrar dene, olmazsa Tarayıcıda aç ile devam et.")
        raise Cancelled  # kullanıcı sayfa yüklenmeden pencereyi kapattı

    @staticmethod
    def _end(process: subprocess.Popen) -> None:
        if process.stdin:
            process.stdin.close()  # uygulama bunu görünce kendini kapatır
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                pass
        if process.poll() is None:
            process.terminate()

    def stop(self) -> None:
        with self._lock:
            self.cancelled = True
            processes = [p for p in (self.window, self.process) if p]
        for process in processes:
            self._end(process)
        PORT_FILE.unlink(missing_ok=True)


def has_shortcut() -> bool:
    """Bu klasörü gösteren kısayol daha önce eklendi mi? Klasör taşınırsa yeniden eklenmesi gerekir."""
    try:
        folder, link = SHORTCUT_MARK.read_text("utf-8").splitlines()
    except (OSError, ValueError):
        return False
    return folder == str(ROOT) and Path(link).exists()


def create_shortcut() -> bool:
    """Masaüstü kısayolunu Windows'un Unicode arayüzüyle (IShellLinkW) yazar; klasör adı her harfi içerebilir."""
    import ctypes
    from uuid import UUID

    ole, shell = ctypes.OleDLL("ole32"), ctypes.OleDLL("shell32")
    pointer, text = ctypes.c_void_p, ctypes.c_wchar_p

    def guid(value: str):
        return ctypes.create_string_buffer(UUID(value).bytes_le, 16)

    def call(target, index: int, types: tuple, *args) -> None:
        table = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(pointer))).contents
        ctypes.WINFUNCTYPE(ctypes.HRESULT, pointer, *types)(table[index])(target, *args)

    def release(target) -> None:
        table = ctypes.cast(target, ctypes.POINTER(ctypes.POINTER(pointer))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, pointer)(table[2])(target)

    link, file = pointer(), pointer()
    try:
        ole.CoInitialize(None)
        desktop = ctypes.create_unicode_buffer(260)
        shell.SHGetFolderPathW(None, 0x10, None, 0, desktop)
        ole.CoCreateInstance(guid("00021401-0000-0000-c000-000000000046"), None, 1,
                             guid("000214f9-0000-0000-c000-000000000046"), ctypes.byref(link))
        call(link, 20, (text,), str(venv_python(windowed=True)))  # SetPath
        call(link, 11, (text,), f'"{Path(__file__).resolve()}"')  # SetArguments
        call(link, 9, (text,), str(ROOT))  # SetWorkingDirectory
        call(link, 17, (text, ctypes.c_int), str(ICON), 0)  # SetIconLocation
        call(link, 0, (pointer, pointer), ctypes.cast(guid("0000010b-0000-0000-c000-000000000046"), pointer),
             ctypes.cast(ctypes.byref(file), pointer))  # QueryInterface(IPersistFile)
        target = Path(desktop.value) / f"{SHORTCUT_NAME}.lnk"
        call(file, 6, (text, ctypes.c_int), str(target), 1)  # Save
        SHORTCUT_MARK.write_text(f"{ROOT}\n{target}", "utf-8")
        return True
    except OSError:
        return False
    finally:
        for target in (file, link):
            if target:
                release(target)


def dark_title(handle: int) -> None:
    """Pencerenin başlık çubuğunu koyu yapar. Rengi seçmek Windows 11'de çalışır, 10'da yalnızca koyu olur."""
    import ctypes

    red, green, blue = bytes.fromhex(BACKGROUND[1:])
    for attribute, value in ((20, 1), (35, blue << 16 | green << 8 | red)):  # koyu mod, başlık rengi
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(handle), attribute, ctypes.byref(ctypes.c_int(value)), 4)
        except OSError:
            pass


def run_window(port: int) -> None:
    """Uygulamayı kendi penceresinde gösterir. Sayfa görününce başlatıcıya "acik" yazar."""
    import ctypes

    pipe, signal = os.dup(0), os.dup(1)
    os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
    os.dup2(2, 1)  # kütüphanelerin yazdıkları günlüğe gitsin, sinyale karışmasın
    threading.Thread(target=lambda: (os.read(pipe, 1), os._exit(0)), daemon=True).start()
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)

    import webview
    from webview.menu import MenuAction

    webview.settings["ALLOW_DOWNLOADS"] = True  # harita PNG'si
    webview.settings["ALLOW_FILE_URLS"] = False
    window = webview.create_window(TITLE, f"http://localhost:{port}", width=1200, height=720, min_size=(800, 560),
                                   maximized=True, hidden=True, background_color=BACKGROUND, text_select=True)

    def check_engine(renderer: str) -> None:
        if renderer != "edgechromium":  # WebView2 yoksa Internet Explorer'a düşer, uygulama onda çalışmaz
            os._exit(NO_WEBVIEW2)

    def paint_frame() -> None:
        from System.Drawing import ColorTranslator

        dark_title(window.native.Handle.ToInt64())
        for strip in window.native.Controls:
            if type(strip).__name__ == "MenuStrip":
                rest, over = map(ColorTranslator.FromHtml, (INK_BODY, BACKGROUND))
                strip.BackColor, strip.ForeColor = over, rest
                for item in strip.Items:  # Windows üstüne gelinen öğenin zeminini açık renge boyar, yazı koyulaşmalı
                    item.MouseEnter += lambda sender, _: setattr(sender, "ForeColor", over)
                    item.MouseLeave += lambda sender, _: setattr(sender, "ForeColor", rest)

    def add_shortcut() -> None:
        text = f'Masaüstüne "{SHORTCUT_NAME}" kısayolu eklendi.' if create_shortcut() else "Kısayol eklenemedi."
        ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x40 | 0x10000 | 0x40000)  # bilgi simgesi, en önde

    def announce() -> None:
        if not window.events.loaded.wait(WINDOW_TIMEOUT):
            print("Sayfa zamanında yüklenmedi.", file=sys.stderr, flush=True)
            os._exit(1)
        deadline = time.monotonic() + 20  # boş ekran görünmesin: arayüz çizilene kadar başlatıcı bekler
        while not window.evaluate_js("!!document.querySelector('[data-testid=stSidebar]')"):
            if time.monotonic() > deadline:
                break
            time.sleep(0.2)
        window.show()
        os.write(signal, b"acik\n")

    window.events.initialized += check_engine
    window.events.before_show += paint_frame
    webview.start(announce, gui="edgechromium", private_mode=False, storage_path=str(WINDOW_DATA), icon=str(ICON),
                  localization={"windows.fileFilter.allFiles": "Tüm dosyalar"},
                  menu=[] if has_shortcut() else [MenuAction("Masaüstüne kısayol ekle", add_shortcut)])
    os._exit(0)


def focus_window(wait: float = 3) -> bool:
    """Açık olan uygulama penceresini öne getirir."""
    if not WINDOWS:
        return False
    import ctypes

    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.restype = ctypes.c_void_p
    deadline = time.monotonic() + wait  # pencere o sırada açılıyor olabilir
    while not (handle := ctypes.c_void_p(user32.FindWindowW(None, TITLE))):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.2)
    if user32.IsIconic(handle):
        user32.ShowWindow(handle, 9)  # SW_RESTORE
    user32.SetForegroundWindow(handle)
    return True


def pill(width: int, height: int, fill: str, edge: str) -> tk.PhotoImage:
    """Hap biçimli düğme zemini. Tk'nin kendi yuvarlakları tırtıklı olduğu için kenarlar burada yumuşatılır."""
    outside, border, inside = (tuple(bytes.fromhex(color[1:])) for color in (BACKGROUND, edge, fill))
    radius = height / 2
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            beyond = max(radius - x - 0.5, x + 0.5 - (width - radius), 0)
            depth = radius - math.hypot(beyond, y + 0.5 - radius)  # kenardan içeri uzaklık
            shape, core = (min(max(depth + shift, 0), 1) for shift in (0.5, -0.5))
            mixed = (o + (b + (i - b) * core - o) * shape for o, b, i in zip(outside, border, inside))
            row.append("#%02x%02x%02x" % tuple(map(round, mixed)))
        rows.append("{" + " ".join(row) + "}")
    image = tk.PhotoImage(width=width, height=height)
    image.put(" ".join(rows))
    return image


class Window:
    """Kurulumu ve hataları gösteren küçük başlatıcı penceresi; uygulama penceresi açılınca gizlenir."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.launcher: Launcher | None = None
        self.port: int | None = None
        self.window_open = False
        root.title(SHORTCUT_NAME)
        root.configure(bg=BACKGROUND, padx=28, pady=24)
        root.resizable(False, False)
        if WINDOWS and ICON.exists():
            root.iconbitmap(default=str(ICON))
        family = "Segoe UI" if WINDOWS else "DejaVu Sans"
        heading = ("Segoe UI Semibold", 15) if WINDOWS else (family, 14, "bold")
        tk.Label(root, text=TITLE, bg=BACKGROUND, fg=INK, font=heading, bd=0, padx=0, anchor="w").pack(fill="x")
        self.status = tk.Label(root, bg=BACKGROUND, fg=INK_SOFT, font=(family, 10), bd=0, padx=0, anchor="nw", justify="left",
                               width=58, height=4)
        self.status.config(wraplength=self.status.winfo_reqwidth() - 8)  # ekran ölçeğine uyar
        self.status.pack(fill="x", pady=(8, 6))
        self.bar = tk.Frame(root, bg=PANEL_HOVER, height=max(2, round(root.winfo_fpixels("1.5p"))))
        self.runner = tk.Frame(self.bar, bg=INK)
        self.bar_timer: str | None = None
        self.buttons = tk.Frame(root, bg=BACKGROUND)
        self.buttons.pack(side="bottom", fill="x", pady=(18, 0))
        self.font = Font(root, (family, 10))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)
        self.start()
        self.darken(root)

    def show(self, text: str, *buttons: tuple[str, object], busy: bool = False, error: bool = False) -> None:
        self.status.config(text=text, fg=INK_BODY if error else INK_SOFT)
        if self.bar_timer:
            self.root.after_cancel(self.bar_timer)
            self.bar_timer = None
        if busy:
            self.bar.pack(fill="x")
            self.slide(time.monotonic())
        else:
            self.bar.pack_forget()
        for child in self.buttons.winfo_children():
            child.destroy()
        for i, (label, command) in enumerate(buttons):
            self.button(label, command, primary=not (i or busy)).pack(side="left", padx=(0, 8))

    def slide(self, started: float) -> None:
        """Ne kadar süreceği bilinmeyen işin çizgisi: ışık soldan girer, sağdan çıkar."""
        width = 0.25
        position = (time.monotonic() - started) / 1.8 % 1
        self.runner.place(relx=position * (1 + width) - width, relwidth=width, relheight=1)
        self.bar_timer = self.root.after(16, self.slide, started)

    def button(self, label: str, command, primary: bool) -> tk.Button:
        height = round(self.font.metrics("linespace") * 2)
        size = self.font.measure(label) + height + 4, height
        fill, hover, edge, ink = (ACCENT, ACCENT_HOVER, ACCENT, BACKGROUND) if primary else (PANEL, PANEL_HOVER, EDGE, INK_BODY)
        rest, active = pill(*size, fill, edge), pill(*size, hover, hover if primary else INK_SOFT)
        button = tk.Button(self.buttons, text=label, command=command, font=self.font, image=rest, compound="center",
                           relief="flat", overrelief="flat", bd=0, padx=0, pady=0, highlightthickness=0, bg=BACKGROUND,
                           activebackground=BACKGROUND, fg=ink, activeforeground=ink, cursor="hand2")
        button.images = rest, active  # Tk resme sahip çıkmaz; silinmesin
        for event, image in (("<Enter>", active), ("<FocusIn>", active), ("<Leave>", rest), ("<FocusOut>", rest)):
            button.bind(event, lambda _, image=image: button.config(image=image))
        return button

    @staticmethod
    def darken(window: tk.Tk | tk.Toplevel) -> None:
        if WINDOWS:
            window.update_idletasks()
            dark_title(int(window.wm_frame(), 16))

    def start(self) -> None:
        if self.launcher:
            self.launcher.stop()
        self.launcher = Launcher(lambda text: self.events.put(("busy", text)))
        self.port = None
        self.run(self.launch)

    def run(self, work) -> None:
        self.show("Hazırlanıyor.", ("Vazgeç", self.close), busy=True)
        threading.Thread(target=self.guard, args=(work, self.launcher), daemon=True).start()

    def launch(self, launcher: Launcher) -> None:
        launcher.install()
        port = launcher.serve()
        self.events.put(("ready", port))
        if WINDOWS:
            launcher.open_window(port)
            self.events.put(("window", None))
        else:
            self.events.put(("browser", None))

    def reopen(self, launcher: Launcher) -> None:
        launcher.open_window(self.port)
        self.events.put(("window", None))

    def guard(self, work, launcher: Launcher) -> None:
        try:
            work(launcher)
        except Cancelled:
            self.events.put(("closed", None))
        except WindowError as error:
            self.events.put(("no_window", error))
        except LaunchError as error:
            self.events.put(("error", str(error)))
        except Exception as error:  # pencere sessizce takılı kalmasın
            self.events.put(("error", f"Beklenmeyen bir sorun çıktı: {error}"))

    def poll(self) -> None:
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "busy":
                self.status.config(text=value)
            elif kind == "ready":
                self.port = value
            elif kind == "window":
                self.window_open = True
                self.root.withdraw()
            elif kind == "browser":
                self.use_browser()
            elif kind == "no_window":
                self.no_window(value)
            elif kind == "error":
                self.failed(value)
            elif kind == "closed":
                return self.close()
        if self.port and self.launcher.process.poll() is not None:
            self.port, self.window_open = None, False
            self.launcher.stop()
            self.root.deiconify()
            self.failed("Uygulama beklenmedik şekilde kapandı.")
        elif self.window_open and (code := self.launcher.window.poll()) is not None:
            if code == 0:
                return self.close()
            self.window_open = False
            self.root.deiconify()
            self.no_window(WindowError("Uygulama penceresi beklenmedik şekilde kapandı."))
        self.root.after(200, self.poll)

    def use_browser(self) -> None:
        self.running()
        self.open_browser()

    def no_window(self, error: WindowError) -> None:
        """Uygulama çalışıyor, yalnızca penceresi açılamadı: bileşeni kurdur ya da tarayıcıyla devam ettir."""
        buttons = [("Tekrar dene", lambda: self.run(self.reopen)), ("Tarayıcıda aç", self.use_browser)]
        if isinstance(error, MissingWebView2):
            buttons.insert(0, ("İndir", lambda: webbrowser.open(WEBVIEW2_URL)))
        else:
            buttons.append(("Ayrıntılar", self.details))
        self.show(str(error), *buttons, error=True)

    def running(self, note: str = "") -> None:
        text = "Uygulama tarayıcında açık. Bu pencereyi küçültebilirsin.\nPencereyi kapatırsan uygulama da kapanır."
        buttons = [("Tarayıcıda aç", self.open_browser), ("Uygulamayı kapat", self.close)]
        if WINDOWS:
            buttons.insert(1, ("Masaüstüne kısayol ekle", self.shortcut))
        self.show(f"{text}\n{note}" if note else text, *buttons)

    def failed(self, message: str) -> None:
        buttons = [("Tekrar dene", self.start), ("Kapat", self.close)]
        if LOG.exists():
            buttons.insert(1, ("Ayrıntılar", self.details))
        self.show(message, *buttons, error=True)

    def details(self) -> None:
        window = tk.Toplevel(self.root, bg=BACKGROUND)
        window.title("Ayrıntılar")
        text = tk.Text(window, width=100, height=26, bg=PANEL, fg=INK_BODY, relief="flat", padx=16, pady=14,
                       font=("Consolas" if WINDOWS else "DejaVu Sans Mono", 9), highlightthickness=0)
        text.insert("1.0", LOG.read_text("utf-8", "replace")[-20000:])
        text.see("end")
        text.config(state="disabled")
        text.pack(fill="both", expand=True)
        self.darken(window)

    def shortcut(self) -> None:
        done = create_shortcut()
        self.running(f"Masaüstüne \"{SHORTCUT_NAME}\" kısayolu eklendi." if done else "Kısayol eklenemedi.")

    def open_browser(self) -> None:
        webbrowser.open(f"http://localhost:{self.port}")

    def close(self) -> None:
        self.root.withdraw()
        self.launcher.stop()
        self.root.destroy()


def main() -> None:
    if port := running_port():  # ikinci kez açıldı: yeni kopya yerine açık olanı göster
        if not focus_window():
            webbrowser.open(f"http://localhost:{port}")
        return
    if WINDOWS:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # yazılar bulanık görünmesin
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    root = tk.Tk()
    Window(root)
    root.mainloop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--window"]:
        run_window(int(sys.argv[2]))
    else:
        main()
