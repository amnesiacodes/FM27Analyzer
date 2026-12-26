import os
import re
from dataclasses import replace
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from matplotlib.backends.backend_agg import FigureCanvasAgg
from streamlit.testing.v1 import AppTest

from src import parser
from src.analyzer import best_pair, role_score, team_profile, zone_depth
from src.exports import latest_export
from src.instructions_config import SETTINGS
from src.parser import ATTRIBUTES, MissingAttributesError, SquadParseError, parse_positions, parse_squad, to_attribute
from src.roles_config import (
    BY_KEY, GAME_KEYS, IP, IP_FORMATIONS, KEY, OOP, OOP_FORMATIONS, PLAY_STYLES, POSITION_WEIGHTS, ROLE_GROUP, ROLES,
    TURKISH, role_menus, roles_for,
)
from src.tactic_engine import choose_tactics
from src import visualizer
from src.visualizer import draw_tactic, phase_svg, short_role

from .squads import best_tactics, confirm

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


def test_roles_match_the_fm27_list():
    assert len(ROLES) == 68
    count = lambda phase: sum(phase in r.phases for r in ROLES.values())  # noqa: E731
    assert (count(IP), count(OOP)) == (40, 39)
    assert all(len(r.key) == 3 for r in ROLES.values())
    for position in ROLE_GROUP:
        assert all(set(ROLES[r].weights(p, position)) <= set(ATTRIBUTES) for p in (IP, OOP) for r in roles_for(position, p))


def test_key_attributes_seen_in_the_game_win_for_their_phase_only():
    role, seen = ROLES["Wide Midfielder"], {"decisions", "teamwork", "work_rate", "acceleration"}
    keys = lambda phase: {name for name, w in role.weights(phase, "MR").items() if w >= KEY}  # noqa: E731
    assert role.label(OOP) == "Çalışkan Kanat Oyuncusu" and keys(OOP) == seen
    assert keys(IP) == {"work_rate", "crossing", "stamina"}
    assert all(name in ROLES and phase in ROLES[name].phases for phase, name in GAME_KEYS)


def test_attribute_weights_follow_the_position():
    """Aynı özellik mevkiye göre farklı sayılır ve fizik, topa sahipken de orta sahanın puanına girer."""
    assert set(POSITION_WEIGHTS) == set(ROLE_GROUP.values())
    assert all(set(weights) <= set(ATTRIBUTES) and max(weights.values()) < KEY for weights in POSITION_WEIGHTS.values())
    weight = lambda role, phase, position, name: ROLES[role].weights(phase, position).get(name, 0)  # noqa: E731
    assert weight("Half-Back", IP, "DM", "stamina") > 0 and weight("Half-Back", IP, "DM", "strength") > 0
    assert POSITION_WEIGHTS["DM"]["tackling"] > POSITION_WEIGHTS["MC"]["tackling"] > POSITION_WEIGHTS["ST"]["tackling"]
    assert POSITION_WEIGHTS["DM"]["work_rate"] > POSITION_WEIGHTS["ST"]["work_rate"]
    assert not weight("Centre Forward", IP, "ST", "marking") and not weight("Defensive Midfielder", OOP, "DM", "finishing")


def test_fit_midfielder_beats_the_technical_one_in_front_of_the_defence():
    base = {**dict.fromkeys(ATTRIBUTES, 13), "positions": ["DM", "MC"], "main": ["DM"], "foot": "R"}
    technical = base | {"passing": 17, "technique": 16, "first_touch": 16, "stamina": 8, "strength": 6, "pace": 8, "acceleration": 9}
    fit = base | {"passing": 14, "stamina": 17, "work_rate": 16, "tackling": 16}
    assert best_pair(fit, "DM").score > best_pair(technical, "DM").score


def test_every_role_has_a_unique_turkish_name():
    for phase, names in TURKISH.items():
        assert set(names) == {r.name for r in ROLES.values() if phase in r.phases}
        assert len(set(names.values())) == len(names)


def test_score_bounds():
    top = {**dict.fromkeys(ATTRIBUTES, 20), "positions": ["ST"], "foot": "R"}
    assert role_score(top, "Poacher", IP, "ST") == 100
    assert role_score({**top, **dict.fromkeys(ATTRIBUTES, 0)}, "Poacher", IP, "ST") == 0
    assert best_pair(top, "ST").score == 100


def test_playing_away_from_the_best_position_costs_points():
    base = {**dict.fromkeys(ATTRIBUTES, 15), "positions": ["MC", "AMC", "ST"], "foot": "R"}
    ten = {**base, "main": ["AMC"]}
    assert best_pair(ten, "AMC").score == best_pair(base, "AMC").score == 75
    assert best_pair(base, "ST").score == 75  # sütun yoksa oynayabildiği mevkiler eşit
    assert 69 <= best_pair(ten, "ST").score < 75
    assert best_pair({**ten, "positions": ["AMC"]}, "ST").score < 0.8 * 75  # hiç oynayamadığı mevkide kayıp çok daha büyük


@pytest.mark.parametrize("text,amount", [
    ("£918B aylık", 918_000), ("£1,5B aylık", 1_500), ("£150K p/w", 150_000), ("£1,250 p/w", 1_250), ("€20M - €30M", 25_000_000),
    ("4.0-5.0", 4.5), ("3.5", 3.5), ("-", 0), ("", 0),
])
def test_amounts(text, amount):
    assert parser.parse_amount(text) == amount


def test_best_position_column_is_optional(squad):
    assert all(main == [] for main in squad["main"])
    soup = BeautifulSoup(SAMPLE.read_text("utf-8"), "lxml")
    for i, row in enumerate(soup.find("table").find_all("tr")):
        cell = soup.new_tag("td")
        cell.string = "En İyi Mev" if i == 0 else row.find_all(["td", "th"])[index_of(soup, "position")].get_text()
        row.append(cell)
    parsed = parse_squad(str(soup))
    assert "En İyi Mev" not in parsed.unknown_headers
    assert parsed.df["main"].tolist() == parsed.df["positions"].tolist()


def index_of(soup: BeautifulSoup, key: str) -> int:
    header = [c.get_text(" ", strip=True) for c in soup.find("table").find("tr").find_all(["td", "th"])]
    return next(i for i, title in enumerate(header) if title in parser.META[key])


def test_two_distinct_plans(squad):
    a, b = choose_tactics(squad)
    assert a.formation.key != b.formation.key and a.score >= b.score
    for tactic in (a, b):
        assert len({p.player for p in tactic.lineup}) == 11
        assert not {p.player for p in tactic.lineup} & {p.player for p in tactic.bench}
        assert [i.key for i in tactic.instructions] == list(SETTINGS)


@pytest.mark.parametrize("boost,expected", [
    ("work_rate stamina teamwork pace acceleration", "Baskı"),
    ("passing vision first_touch dribbling technique flair", "Pas"),
    ("tackling marking positioning heading jumping strength concentration decisions", "Savunma"),
])
def test_plan_follows_squad_strengths(squad, boost, expected):
    changed = squad.copy()
    changed[boost.split()] = (changed[boost.split()] + 3).clip(upper=20)
    assert choose_tactics(changed)[0].system.approach == expected


def test_instructions_stay_coherent(squad):
    """Yavaş stoperle ofsayt taktiği, yorgun takımla önde baskı önerilmez."""
    weak = squad.copy()
    weak[["pace", "acceleration", "work_rate", "stamina"]] = 8
    for tactic in best_tactics(weak):
        values = {i.key: i.value for i in tactic.instructions}
        assert values["defensive_line"] not in {"higher", "much_higher"} and values["defensive_line_behaviour"] != "step_up_more"
        assert values["line_of_engagement"] != "high_press" and values["trigger_press"] not in {"more_often", "much_more_often"}
        assert values["defensive_transition"] != "counter_press"


def test_small_and_duplicate_squads(squad):
    with pytest.raises(ValueError, match="en az 11"):
        choose_tactics(squad.head(10))
    exact = squad.head(11).assign(name="Aynı İsim")
    assert len(choose_tactics(exact)[0].lineup) == 11


@pytest.mark.parametrize("fonts,sizes", [(visualizer.FONTS, (visualizer.NAME_SIZE, visualizer.ROLE_SIZE)), (["DejaVu Sans"], (9.2, 8.2))])
def test_labels_do_not_overlap(squad, monkeypatch, fonts, sizes):
    """Her dizilişte, seçilebilecek en uzun isim ve rol adları aynı anda çıksa bile etiketler sığmalı."""
    monkeypatch.setattr(visualizer, "FONTS", fonts)
    monkeypatch.setattr(visualizer, "NAME_SIZE", sizes[0])
    monkeypatch.setattr(visualizer, "ROLE_SIZE", sizes[1])
    tactic = choose_tactics(squad)[0]

    def longest(formation, phase):
        menus = zip(*(role_menus(formation, phase, system) for system in PLAY_STYLES))
        return [max((r for menu in options for r in menu), key=lambda r: len(short_role(ROLES[r].label(phase)))) for options in menus]

    for i, key in enumerate(IP_FORMATIONS):
        ip, oop = BY_KEY[key], BY_KEY[OOP_FORMATIONS[i % len(OOP_FORMATIONS)]]
        lineup = [
            replace(a, player="Maximiliano Wojciechowski", ip_slot=s, oop_slot=t, ip_role=r, oop_role=q)
            for a, s, t, r, q in zip(tactic.lineup, ip.slots, oop.slots, longest(ip, IP), longest(oop, OOP))
        ]
        _check_labels(draw_tactic(replace(tactic, formation=ip, oop_formation=oop, lineup=lineup)))


def _check_labels(fig):
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    assert len(fig.axes) == 2
    for ax in fig.axes:
        area = ax.get_window_extent(renderer)
        boxes = [a.get_window_extent(renderer) for a in ax.artists if a.get_gid() == "label"]
        circles = [p.get_window_extent(renderer) for p in ax.patches if p.get_zorder() == 3]
        assert len(boxes) == len(circles) == 11
        for i, box in enumerate(boxes):
            assert box.x0 >= area.x0 - 25 and box.x1 <= area.x1 + 25 and box.y0 >= 0
            assert not any(box.overlaps(o) for o in boxes[i + 1:])
            assert not any(box.overlaps(c) for j, c in enumerate(circles) if j != i)


def test_screen_map_is_vector(squad):
    """Ekrandaki harita her ekran ölçeğinde net kalsın diye SVG'dir; içinde gömülü resim yoktur."""
    tactic = choose_tactics(squad)[0]
    for phase in (IP, OOP):
        svg = phase_svg(tactic, phase)
        assert b"<svg" in svg and b"<image" not in svg and len(svg) < 500_000


def test_app_opens_newest_export(tmp_path, monkeypatch):
    monkeypatch.setenv("FM27_EXPORTS", str(tmp_path))
    assert latest_export() is None
    (tmp_path / "eski.html").write_text("<p>bos</p>", "utf-8")
    os.utime(tmp_path / "eski.html", (1, 1))
    (tmp_path / "yeni.html").write_bytes(SAMPLE.read_bytes())
    assert latest_export().name == "yeni.html"
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.button[0].click().run()
    confirm(app)
    assert not app.exception and not app.error and len(app.tabs) == 8
    assert "yeni.html" in app.sidebar.success[0].value


def test_sidebar_explains_export_below_the_open_squad():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert "F8" in app.sidebar.markdown[0].value and "Transferden sonra" in app.sidebar.info[0].value
    app.sidebar.button[-1].click().run()
    kinds = [e.type for e in app.sidebar]
    assert kinds.index("success") < kinds.index("markdown") < kinds.index("info")


def test_app_runs_with_sample():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception and app.info
    app.sidebar.button[0].click().run()
    confirm(app)
    assert not app.exception and not app.error
    assert [t.label for t in app.tabs if t.label.startswith("Plan")] == ["Plan A (Ana Taktik)", "Plan B (Alternatif Taktik)"]
    app.multiselect[0].select("Can Özdemir").run()
    assert not app.exception and app.metric[0].value == "21"
    assert all("Can Özdemir" not in d.value.to_string() for d in app.dataframe)
