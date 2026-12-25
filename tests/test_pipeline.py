import os
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from matplotlib.backends.backend_agg import FigureCanvasAgg
from streamlit.testing.v1 import AppTest

from src import parser
from src.analyzer import role_score, team_profile, zone_depth
from src.exports import latest_export
from src.parser import ATTRIBUTES, MissingAttributesError, SquadParseError, parse_positions, parse_squad, to_attribute
from src.roles_config import FORMATIONS, POSITION_ROLES, ROLES, fm27_roles
from src.tactic_engine import choose_tactics, evaluate
from src.visualizer import draw_tactic

ROOT = Path(__file__).parent.parent
SAMPLE = ROOT / "data" / "sample_squad.html"


@pytest.fixture(scope="module")
def squad():
    return parse_squad(SAMPLE).df


def _rewrite(header_index: int) -> str:
    """Örnek dosyanın başlıklarını eşleme sözlüğündeki başka bir yazımla değiştirir."""
    names = {**parser.META, **{k: v for g in parser.ATTRIBUTE_GROUPS.values() for k, v in g.items()}}
    soup = BeautifulSoup(SAMPLE.read_text("utf-8"), "lxml")
    for th, key in zip(soup.find_all("th"), ["name", "age", "position", "foot", *ATTRIBUTES]):
        th.string = names[key][header_index]
    return str(soup)


def test_sample_is_complete(squad):
    parsed = parse_squad(SAMPLE)
    assert len(squad) == 22 and not parsed.missing_attributes and not parsed.warnings
    assert all(squad[a].dtype.kind == "i" and squad[a].between(0, 20).all() for a in ATTRIBUTES)


@pytest.mark.parametrize("index", [0, -1])
def test_english_and_turkish_headers_give_same_data(squad, index):
    parsed = parse_squad(_rewrite(index))
    assert not parsed.missing_attributes
    assert parsed.df[["name", "positions", *ATTRIBUTES]].equals(squad[["name", "positions", *ATTRIBUTES]])


def test_ambiguous_pos_and_nat_headers():
    """'Pos' hem mevki hem Pozisyon Alma, 'Nat' hem uyruk hem Doğal Form olabilir."""
    html = SAMPLE.read_text("utf-8").replace("<th>Position</th>", "<th>Pos</th>")
    html = html.replace("<th>Age</th>", "<th>Nat</th>")
    html = re.sub(r"(<tr><td>[^<]+</td>)<td>\d+</td>", r"\1<td>TUR</td>", html)
    df = parse_squad(html).df
    assert df["positions"].iloc[0] == ["GK"]
    assert (df["positioning"] > 0).all() and (df["natural_fitness"] > 0).all()


def test_text_export_and_cp1254(squad):
    rows = [[c.get_text() for c in tr.find_all(["th", "td"])]
            for tr in BeautifulSoup(SAMPLE.read_text("utf-8"), "lxml").find_all("tr")]
    text = "\n| --- | --- |\n".join("| " + " | ".join(r) + " |" for r in rows)
    assert len(parse_squad(text).df) == 22
    assert parse_squad("<table>".join(["", _rewrite(-1).split("<table>")[1]]).replace("ø", "o").encode("cp1254", "ignore")
                       ).df["name"].iloc[2] == "Mert Aydın"


@pytest.mark.parametrize("raw,expected", [
    ("14", 14), ("-", 0), ("", 0), (None, 0), ("12-15", 14), ("12 - 14", 13), ("abc", 0), ("99", 0),
])
def test_attribute_cleaning(raw, expected):
    assert to_attribute(raw) == expected


@pytest.mark.parametrize("text,expected", [
    ("GK", ["GK"]), ("D/WB (R), DM, M (C)", ["DR", "WBR", "DM", "MC"]), ("D (RLC)", ["DR", "DL", "DC"]),
    ("M/AM (RL), ST (C)", ["MR", "ML", "AMR", "AML", "ST"]), ("DOS, OS (M)", ["DM", "MC"]),
    ("Stoper, Sağ Bek", ["DC", "DR"]), ("OOS (SğSl)", ["AMR", "AML"]),
    # Türkçe FM27 dosyasında görülen yazımlar
    ("KL", ["GK"]), ("D/KB (Sğ)", ["DR", "WBR"]), ("D (SlM)", ["DL", "DC"]), ("DOS, OS (SlM)", ["DM", "ML", "MC"]),
    ("OS (Sğ), OOS (SğSl)", ["MR", "AMR", "AML"]), ("DOS, OS/OOS (M)", ["DM", "MC", "AMC"]),
    ("OOS (Sl), ST (M)", ["AML", "ST"]), ("D/KB/OS/OOS (Sl)", ["DL", "WBL", "ML", "AML"]), ("?", []),
])
def test_positions(text, expected):
    assert parse_positions(text) == expected


@pytest.mark.parametrize("bad", ["", "<html></html>", "<table><tr><th>Name</th></tr><tr><td>A</td></tr></table>"])
def test_bad_files_raise_readable_error(bad):
    with pytest.raises(SquadParseError):
        parse_squad(bad)


def _status_view(rows: int = 12) -> str:
    """Türkçe FM27'nin varsayılan kadro görünümü: istatistik var, özellik yok."""
    head = ["Seçildi", "Bil", "Oyuncu", "Mevki", "Knd", "Mko", "Mor", "Form", "Maç", "Ort."]
    body = [["KL", "", f"Oyuncu {i}", "D/KB (Sğ)", "93", "100", "18", "", "12 (1)", "6,92"] for i in range(rows)]
    def line(cells, tag):
        return "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"

    return "<table>" + line(head, "th") + "".join(line(r, "td") for r in body) + "</table>"


def test_view_without_attributes_is_refused_but_readable():
    with pytest.raises(MissingAttributesError) as error:
        parse_squad(_status_view())
    squad = error.value.squad
    assert len(squad.df) == 12 and squad.df["positions"].iloc[0] == ["DR", "WBR"]
    assert zone_depth(squad.df).set_index("Bölge").loc["Sağ bek", "Oyuncu"] == 12


def test_real_turkish_fm27_headers():
    """Türkçe FM27'nin Ctrl+F8 ile yazdığı 47 başlık; elle eklenen Güç en başta durur."""
    titles = (
        "Güç|Korner|Orta Yapma|Dripling|Bitiricilik|İlk Kontrol|Serbest Vuruş Kullanma|Kafa Vuruşu|Uzaktan Şut|Uzun Taç|"
        "Markaj|Pas|Penaltı Kullanma|Top Kapma|Teknik|Agresiflik|Önsezi|Cesaret|Soğukkanlılık|Konsantrasyon|Karar Alma|"
        "Kararlılık|Özel Yetenek|Liderlik|Topsuz Alan|Mevki Alma|İşbirliği|Vizyon|Çalışkanlık|Hızlanma|Çeviklik|Denge|"
        "Hava Topu Erişimi|Vücut Zindeliği|Hız|Dayanıklılık|Hava Topları|Bölge Hakimiyeti|İletişim|Eksantriklik|"
        "Elle Kontrol|Degaj|Birebir|Yumruklama|Refleksler|Ani Çıkış Eğilimi|Elle Oyun Başlatma"
    ).split("|")
    rows = "".join(f"<td>{1 + i % 20}</td>" for i in range(47))
    html = "<table><tr><th>Oyuncu</th><th>Mevki</th>" + "".join(f"<th>{t}</th>" for t in titles)
    parsed = parse_squad(html + f"</tr><tr><td>A B</td><td>KL</td>{rows}</tr></table>")
    assert not parsed.missing_attributes and not parsed.unknown_headers
    row = parsed.df.iloc[0]
    assert [row[a] for a in ("strength", "corners", "positioning", "jumping", "aerial_reach", "throwing")] == [
        1 + titles.index(t) % 20
        for t in ("Güç", "Korner", "Mevki Alma", "Hava Topu Erişimi", "Hava Topları", "Elle Oyun Başlatma")
    ]


def test_config_is_consistent():
    for role in ROLES.values():
        assert set(role.duties) == set(role.fm27)
        assert all(set(role.weights(d)) <= set(ATTRIBUTES) for d in role.duties)
    assert all(r in ROLES for roles in POSITION_ROLES.values() for r in roles)
    for formation in FORMATIONS:
        assert len(formation.slots) == 11 and formation.slots[0].position == "GK"
        assert all(d in ROLES[r].duties for s in formation.slots for r, d in s.options)


def test_game_roles_exist_at_their_position():
    """DM/MC/kenar orta saha rolleri oyunda yalnızca kendi mevkilerinde seçilebilir."""
    group = {"DM": "Defensive Midfielder", "MC": "Central Midfielder", "ML": "Wide Midfielder", "MR": "Wide Midfielder"}
    for formation in FORMATIONS:
        for slot in formation.slots:
            for role, duty in slot.options:
                out = fm27_roles(role, duty, slot.position)[1]
                if slot.position in group:
                    assert out.endswith(group[slot.position])
                else:
                    assert not out.endswith(tuple(group.values()))


def test_score_bounds():
    top = {**dict.fromkeys(ATTRIBUTES, 20), "positions": ["ST"], "foot": "R"}
    assert role_score(top, "poacher", "Hücum", "ST") == 100
    assert role_score({**top, **dict.fromkeys(ATTRIBUTES, 0)}, "poacher", "Hücum", "ST") == 0


def test_two_distinct_plans(squad):
    a, b = choose_tactics(squad)
    assert a.formation.key != b.formation.key and a.score >= b.score
    for tactic in (a, b):
        assert len({p.player for p in tactic.lineup}) == 11
        assert not {p.player for p in tactic.lineup} & {p.player for p in tactic.bench}
        assert {i.phase for i in tactic.instructions} == {"Topa Sahipken", "Geçiş Oyununda", "Top Rakipteyken"}


@pytest.mark.parametrize("boost,expected", [
    ("work_rate stamina teamwork pace acceleration", "4231"),
    ("passing vision first_touch dribbling technique flair", "433"),
    ("tackling marking positioning heading jumping strength concentration decisions", "5212"),
])
def test_plan_follows_squad_strengths(squad, boost, expected):
    changed = squad.copy()
    changed[boost.split()] = (changed[boost.split()] + 3).clip(upper=20)
    assert choose_tactics(changed)[0].formation.key == expected


def test_instructions_stay_coherent(squad):
    """Yavaş stoperle ofsayt taktiği, yorgun takımla önde baskı önerilmez."""
    weak = squad.copy()
    weak[["pace", "acceleration", "work_rate", "stamina"]] = 8
    profile = team_profile(weak)
    for formation in FORMATIONS:
        values = {i.name: i.value for i in evaluate(formation, weak, profile).instructions}
        assert values["Savunma Hattı"] != "Daha Önde" and values["Hat Davranışı"] != "Ofsayt Taktiği"
        assert values["Pres Hattı"] != "Önde Pres" and values["Pres Şiddeti"] != "Daha Sık"
        assert values["Top Kaybedilince"] != "Karşı Pres"


def test_small_and_duplicate_squads(squad):
    with pytest.raises(ValueError, match="en az 11"):
        choose_tactics(squad.head(10))
    exact = squad.head(11).assign(name="Aynı İsim")
    assert len(choose_tactics(exact)[0].lineup) == 11


@pytest.mark.parametrize("formation", FORMATIONS, ids=lambda f: f.shape)
def test_labels_do_not_overlap(squad, formation):
    long_names = squad.assign(name=[f"Maximiliano Wojciechowski{i}" for i in range(len(squad))])
    fig = draw_tactic(evaluate(formation, long_names, team_profile(squad)))
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    ax = fig.axes[0]
    boxes = [a.get_window_extent(renderer) for a in ax.artists if a.get_gid() == "label"]
    circles = [p.get_window_extent(renderer) for p in ax.patches if p.get_zorder() == 3]
    assert len(boxes) == len(circles) == 11
    for i, box in enumerate(boxes):
        assert box.x0 >= 0 and box.x1 <= fig.bbox.x1 and box.y0 >= 0
        assert not any(box.overlaps(o) for o in boxes[i + 1:])
        assert not any(box.overlaps(c) for j, c in enumerate(circles) if j != i)


def test_app_opens_newest_export(tmp_path, monkeypatch):
    monkeypatch.setenv("FM27_EXPORTS", str(tmp_path))
    assert latest_export() is None
    (tmp_path / "eski.html").write_text("<p>bos</p>", "utf-8")
    os.utime(tmp_path / "eski.html", (1, 1))
    (tmp_path / "yeni.html").write_bytes(SAMPLE.read_bytes())
    assert latest_export().name == "yeni.html"
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.button[0].click().run()
    assert not app.exception and not app.error and len(app.tabs) == 2
    assert "yeni.html" in app.sidebar.success[0].value


def test_app_runs_with_sample():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception and app.info
    app.sidebar.button[0].click().run()
    assert not app.exception and not app.error
    assert [t.label for t in app.tabs] == ["Plan A (Ana Taktik)", "Plan B (Alternatif Taktik)"]
    app.multiselect[0].select("Can Özdemir").run()
    assert not app.exception and app.metric[0].value == "21"
    assert all("Can Özdemir" not in d.value.to_string() for d in app.dataframe)
