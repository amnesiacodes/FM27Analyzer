"""Başlatıcının pencereden bağımsız kısmı: gerçek uygulamayı açar, kapatır ve arkada süreç bırakmaz."""
import importlib.machinery
import importlib.util
import socket
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("tkinter")
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def launcher(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("launcher", str(ROOT / "src" / "launcher.pyw"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("launcher", loader))
    loader.exec_module(module)
    for name, file in (("VENV", ""), ("STAMP", "kurulu.txt"), ("PORT_FILE", "port.txt"), ("LOG", "gunluk.txt")):
        monkeypatch.setattr(module, name, tmp_path / file)
    monkeypatch.setattr(module, "venv_python", lambda windowed=False: Path(sys.executable))
    return module


def _gone(module, port: int) -> bool:
    for _ in range(50):
        if not module.is_ready(port):
            return True
        time.sleep(0.1)
    return False


def test_opens_and_closes_the_app(launcher):
    runner = launcher.Launcher()
    port = runner.serve()
    try:
        assert launcher.running_port() == port
    finally:
        runner.stop()
    assert _gone(launcher, port) and launcher.running_port() is None


def test_app_closes_when_launcher_dies(launcher):
    """Başlatıcı çökerse stdin borusu kapanır; uygulama gizli bir süreç olarak kalmamalı."""
    runner = launcher.Launcher()
    port = runner.serve()
    runner.process.stdin.close()
    assert runner.process.wait(10) == 0 and _gone(launcher, port)


def test_busy_port_is_skipped(launcher):
    with socket.create_server(("localhost", 0)) as other:
        busy = other.getsockname()[1]
        assert launcher.free_port(first=busy) != busy


def test_packages_are_installed_once(launcher, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher.Launcher, "_run", lambda self, args, problem: calls.append(args))
    launcher.Launcher().install()
    launcher.Launcher().install()
    assert len(calls) == 1 and calls[0][1:4] == ["-m", "pip", "install"]


def test_failed_command_gives_readable_error_and_log(launcher):
    with pytest.raises(launcher.LaunchError, match="olmadı"):
        launcher.Launcher()._run([sys.executable, "-c", "print('ayrıntı'); raise SystemExit(1)"], "olmadı")
    assert "ayrıntı" in launcher.LOG.read_text("utf-8")


def test_cancelled_launcher_starts_nothing(launcher):
    runner = launcher.Launcher()
    runner.stop()
    with pytest.raises(launcher.Cancelled):
        runner._run([sys.executable, "-c", ""], "")


def test_windows_files_are_consistent():
    raw = (ROOT / "Baslat.bat").read_bytes()
    assert raw.isascii() and raw.count(b"\n") == raw.count(b"\r\n")
    assert b"src\\launcher.pyw" in raw and (ROOT / "data" / "icon.ico").exists()


# --- Kendi penceresi -----------------------------------------------------------------
def _fake_window(launcher, monkeypatch, code: str) -> None:
    """Gerçek pencere yerine kısa bir betik çalıştırır; sinyal ve çıkış kodu aynı yoldan gelir."""
    spawn = launcher.Launcher._spawn
    monkeypatch.setattr(launcher.Launcher, "_spawn", lambda self, args, slot="process", **kwargs:
                        spawn(self, [sys.executable, "-c", code] if "--window" in args else args, slot, **kwargs))


def test_window_signals_when_page_is_visible(launcher, monkeypatch):
    _fake_window(launcher, monkeypatch, "print('acik', flush=True); input()")
    runner = launcher.Launcher()
    runner.open_window(1)
    assert runner.window.poll() is None
    runner.stop()
    assert runner.window.wait(10) is not None


@pytest.mark.parametrize("code, error", [("3", "MissingWebView2"), ("1", "WindowError"), ("0", "Cancelled")])
def test_window_that_does_not_open_is_explained(launcher, monkeypatch, code, error):
    _fake_window(launcher, monkeypatch, f"raise SystemExit({code})")
    with pytest.raises(getattr(launcher, error)) as raised:
        launcher.Launcher().open_window(1)
    assert type(raised.value).__name__ == error


def test_shortcut_is_offered_again_after_folder_moves(launcher, tmp_path, monkeypatch):
    link = tmp_path / "FM27 Analiz.lnk"
    link.touch()
    monkeypatch.setattr(launcher, "SHORTCUT_MARK", tmp_path / "kisayol.txt")
    assert not launcher.has_shortcut()
    launcher.SHORTCUT_MARK.write_text(f"{launcher.ROOT}\n{link}", "utf-8")
    assert launcher.has_shortcut()
    launcher.SHORTCUT_MARK.write_text(f"{tmp_path / 'eski'}\n{link}", "utf-8")
    assert not launcher.has_shortcut()
