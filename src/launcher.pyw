"""Siyah pencere göstermeden kuran, açan ve kapatan küçük başlatıcı. Yalnızca standart kütüphaneyi kullanır.

Baslat.bat ve masaüstü kısayolu bu dosyayı pythonw ile çalıştırır.
"""
from __future__ import annotations

import http.client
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
from tkinter import ttk

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV / "kurulu.txt"  # kurulumu biten requirements.txt kopyası
PORT_FILE = VENV / "port.txt"  # çalışan uygulamanın portu
LOG = VENV / "gunluk.txt"
ICON = ROOT / "data" / "icon.ico"
WINDOWS = os.name == "nt"
START_TIMEOUT = 120
SHORTCUT_NAME = "FM27 Analiz"
BACKGROUND, PANEL, INK, INK_SOFT, ACCENT, ERROR = "#0E1512", "#1F2D26", "#F3F8F5", "#B9CDC3", "#4FD18B", "#FF9B8A"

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
        self.process: subprocess.Popen | None = None
        self.cancelled = False
        self._lock = threading.Lock()

    def _spawn(self, args: list[str], **kwargs) -> subprocess.Popen:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        with self._lock:
            if self.cancelled:
                raise Cancelled
            self.process = subprocess.Popen(
                args, cwd=ROOT, env=env, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), **kwargs,
            )
            return self.process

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
        with LOG.open("wb") as log:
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
            process = self.process
        if process:
            self._end(process)
        PORT_FILE.unlink(missing_ok=True)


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
        call(file, 6, (text, ctypes.c_int), str(Path(desktop.value) / f"{SHORTCUT_NAME}.lnk"), 1)  # Save
        return True
    except OSError:
        return False
    finally:
        for target in (file, link):
            if target:
                release(target)


class Window:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.port: int | None = None
        root.title("FM27 Kadro ve Taktik Analizi")
        root.configure(bg=BACKGROUND, padx=24, pady=20)
        root.resizable(False, False)
        if WINDOWS and ICON.exists():
            root.iconbitmap(default=str(ICON))
        family = "Segoe UI" if WINDOWS else "DejaVu Sans"
        ttk.Style(root).theme_use("clam")
        ttk.Style(root).configure("Bar.Horizontal.TProgressbar", background=ACCENT, troughcolor=PANEL, borderwidth=0,
                                  lightcolor=ACCENT, darkcolor=ACCENT, bordercolor=PANEL)
        tk.Label(root, text="FM27 Kadro ve Taktik Analizi", bg=BACKGROUND, fg=INK, font=(family, 14, "bold"),
                 anchor="w").pack(fill="x")
        self.status = tk.Label(root, bg=BACKGROUND, fg=INK_SOFT, font=(family, 10), anchor="nw", justify="left",
                               width=58, height=4)
        self.status.config(wraplength=self.status.winfo_reqwidth() - 8)  # ekran ölçeğine uyar
        self.status.pack(fill="x", pady=(8, 6))
        self.bar = ttk.Progressbar(root, mode="indeterminate", style="Bar.Horizontal.TProgressbar")
        self.buttons = tk.Frame(root, bg=BACKGROUND)
        self.buttons.pack(side="bottom", fill="x", pady=(14, 0))
        self.font = (family, 10)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)
        self.start()

    def show(self, text: str, *buttons: tuple[str, object], busy: bool = False, error: bool = False) -> None:
        self.status.config(text=text, fg=ERROR if error else INK_SOFT)
        if busy:
            self.bar.pack(fill="x")
            self.bar.start(12)
        else:
            self.bar.stop()
            self.bar.pack_forget()
        for child in self.buttons.winfo_children():
            child.destroy()
        for i, (label, command) in enumerate(buttons):
            tk.Button(self.buttons, text=label, command=command, font=self.font, relief="flat", bd=0, padx=14, pady=6,
                      highlightthickness=0, bg=PANEL if i or busy else ACCENT, fg=INK if i or busy else BACKGROUND, activebackground=INK_SOFT,
                      activeforeground=BACKGROUND, cursor="hand2").pack(side="left", padx=(0, 8))

    def start(self) -> None:
        self.launcher = Launcher(lambda text: self.events.put(("busy", text)))
        self.show("Hazırlanıyor.", ("Vazgeç", self.close), busy=True)
        threading.Thread(target=self.work, args=(self.launcher,), daemon=True).start()

    def work(self, launcher: Launcher) -> None:
        try:
            launcher.install()
            self.events.put(("ready", launcher.serve()))
        except Cancelled:
            pass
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
                self.running()
                self.open_browser()
            elif kind == "error":
                self.failed(value)
        if self.port and self.launcher.process.poll() is not None:
            self.port = None
            self.failed("Uygulama beklenmedik şekilde kapandı.")
        self.root.after(200, self.poll)

    def running(self, note: str = "") -> None:
        text = "Uygulama açık. Bu pencereyi küçültebilirsin.\nPencereyi kapatırsan uygulama da kapanır."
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
        text = tk.Text(window, width=100, height=26, bg=PANEL, fg=INK, relief="flat", padx=10, pady=10)
        text.insert("1.0", LOG.read_text("utf-8", "replace")[-20000:])
        text.see("end")
        text.config(state="disabled")
        text.pack(fill="both", expand=True)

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
        webbrowser.open(f"http://localhost:{port}")
        return
    if WINDOWS:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # yazılar bulanık görünmesin
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("amnesiacodes.FM27Analyzer")
    root = tk.Tk()
    Window(root)
    root.mainloop()


if __name__ == "__main__":
    main()
