"""Gizlilik ve güvenlik testleri: depoda kişisel veri olmaması ve bozuk ya da kötü niyetli dosyalara dayanıklılık."""
import ast
import io
import re
import subprocess
import tomllib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.parser import MissingAttributesError, SquadParseError, parse_squad
from src.tactic_engine import choose_tactics
from src.visualizer import draw_tactic

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_squad.html"
SOURCES = [ROOT / "app.py", *sorted((ROOT / "src").glob("*.py"))]
PRIVATE = re.compile(
    r"[\w.+-]+@[\w-]+\.[a-z]{2,}"  # e-posta
    r"|gh[pousr]_\w{20}|github_pat_\w{20}|sk-[\w-]{20}|AKIA[0-9A-Z]{16}|AIza[\w-]{30}|xox[bap]-\w"  # erişim anahtarları
    r"|BEGIN [A-Z ]*PRIVATE KEY"
    r"|[A-Z]:\\Users\\\w|/home/\w|/Users/\w",  # kişisel klasör yolları
)


def _tracked() -> list[Path]:
    if not (ROOT / ".git").exists():
        pytest.skip("Git deposu değil (ZIP kurulumu)")
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / name for name in out.decode().split("\0") if name]


def _sample_with(name: str) -> str:
    return SAMPLE.read_text("utf-8").replace("Emre Kaplan", name)


# --- Gizlilik ------------------------------------------------------------------------
def test_no_personal_data_or_keys_in_repo():
    found = {
        f"{path.relative_to(ROOT)}: {match[0]}"
        for path in _tracked()
        if path.exists() and path != Path(__file__).resolve()
        for match in PRIVATE.finditer(path.read_text("utf-8", errors="replace"))
    }
    assert not found


def test_only_the_fictional_squad_is_tracked():
    squads = [p for p in _tracked() if p.suffix.lower() in {".html", ".htm", ".rtf"}]
    assert squads == [SAMPLE]


def test_app_is_local_and_sends_no_statistics():
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text("utf-8"))
    assert config["server"]["address"] == "localhost"
    assert config["browser"]["gatherUsageStats"] is False
    assert config["server"].get("enableXsrfProtection", True) and config["server"].get("enableCORS", True)


# --- Güvenlik ------------------------------------------------------------------------
@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.name)
def test_no_network_or_code_execution(path):
    """Uygulama internete bağlanmaz, komut çalıştırmaz ve ham HTML basmaz."""
    banned = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "subprocess", "pickle", "marshal", "ctypes"}
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            assert not banned & {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in banned
        elif isinstance(node, ast.Call):
            called = getattr(node.func, "id", getattr(node.func, "attr", ""))
            assert called not in {"eval", "exec", "system", "popen", "__import__"}
            assert "unsafe_allow_html" not in {k.arg for k in node.keywords}


def test_external_entities_are_not_read(tmp_path):
    secret = tmp_path / "gizli.txt"
    secret.write_text("COK-GIZLI", "utf-8")
    with pytest.raises(MissingAttributesError) as error:
        parse_squad(
            f'<!DOCTYPE a [<!ENTITY x SYSTEM "{secret.as_uri()}">]><table><tr><th>Name</th><th>Position</th></tr>'
            "<tr><td>Oyuncu &x;</td><td>GK</td></tr></table>"
        )
    assert "COK-GIZLI" not in error.value.squad.df.to_string()


@pytest.mark.parametrize(
    "raw",
    [b"", b"\x00" * 5000, bytes(range(256)) * 50, b"\xff\xfe\x00", b"<table>" * 2000,
     b"{\\rtf\\u" + b"9" * 6000 + b"?", b"| Name | Position |\n| a | " + b"(" * 20000 + b" |"],
    ids=["bos", "sifir", "ikili", "yarim-utf16", "ic-ice-tablo", "dev-sayi", "parantez"],
)
def test_hostile_files_are_rejected_cleanly(raw):
    # app.py yalnızca bu iki hatayı yakalar; SquadParseError da bir ValueError'dır.
    with pytest.raises((SquadParseError, ValueError)):
        parse_squad(raw)


@pytest.mark.xfail(strict=True, reason="Bilinen açık: dosyadaki resim bağlantıları Markdown olarak işleniyor")
def test_player_name_cannot_load_remote_image(monkeypatch, tmp_path):
    html = _sample_with("![x](https://example.invalid/a.png)")
    html = re.sub(r"(<td>!\[x\]\(.*?</td><td>\d+</td>)<td>.*?</td>", r"\1<td>??</td>", html)  # mevkisi okunamasın
    (tmp_path / "kadro.html").write_text(html, "utf-8")
    monkeypatch.setenv("FM27_EXPORTS", str(tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.button[0].click().run()
    assert app.warning and not any(re.search(r"(?<!\\)!\[", w.value) for w in app.warning)


@pytest.mark.xfail(strict=True, raises=ValueError, reason="Bilinen hata: isimdeki $ işareti formül sanılıyor")
def test_player_name_is_drawn_as_plain_text():
    plan, _ = choose_tactics(parse_squad(_sample_with(r"A $\frac{$ B")).df)
    draw_tactic(plan, "Plan A").savefig(io.BytesIO(), format="png")
