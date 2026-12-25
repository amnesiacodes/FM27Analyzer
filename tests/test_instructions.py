"""Zihniyet, takım talimatları ve kadro derinliğine göre diziliş seçimi."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analyzer import DEPTH_GROUPS, team_profile
from src.parser import ATTRIBUTE_GROUPS, parse_squad
from src.roles_config import BY_KEY, IP_FORMATIONS, OOP_FORMATIONS, PLAY_STYLES
from src.tactic_engine import _FIELDS, _MENTALITIES, choose_tactics, depth_effects

from .squads import best_tactics

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_squad.html"
WIDE = {"AML", "AMR", "AMC", "ML", "MR"}


@pytest.fixture(scope="module")
def squad():
    return parse_squad(SAMPLE).df


def shifted(squad: pd.DataFrame, attributes: str, amount: int, positions: set[str] | None = None) -> pd.DataFrame:
    changed, names = squad.copy(), attributes.split()
    rows = [positions is None or bool(positions.intersection(p)) for p in squad["positions"]]
    changed.loc[rows, names] = (changed.loc[rows, names] + amount).clip(1, 20)
    return changed


def variants(squad: pd.DataFrame):
    """Farklı güçte ve karakterde kadrolar."""
    everything = " ".join(a for group in ATTRIBUTE_GROUPS.values() for a in group)
    yield squad
    for amount in (-6, -3, 4):
        yield shifted(squad, everything, amount)
    yield shifted(shifted(squad, everything, -6), "tackling marking positioning reflexes handling one_on_ones", 4)
    for attributes, positions in (
        ("long_shots", None), ("dribbling agility pace acceleration", WIDE | {"ST"}), ("flair vision decisions", None),
        ("heading jumping strength", None), ("heading jumping", {"DC"}), ("corners free_kicks heading jumping", None),
        ("pace stamina crossing", {"DL", "DR", "WBL", "WBR"}), ("passing first_touch off_the_ball", {"DL", "DR"}),
        ("tackling work_rate aggression", {"DM", "MC"}), ("tackling work_rate", {"DL", "DR", "WBL", "WBR"}),
        ("pace acceleration", {"DC"}), ("work_rate stamina", None), ("passing first_touch kicking", None),
        ("finishing composure off_the_ball dribbling flair technique", WIDE | {"ST"}),
        ("tackling marking positioning reflexes handling", None),
        (everything, {"AML", "DL"}), (everything, {"AMR", "DR"}), (everything, {"AML", "AMR", "DL", "DR"}),
        (everything, {"DM", "MC", "AMC"}),
    ):
        yield shifted(squad, attributes, 5, positions)
        yield shifted(squad, attributes, -5, positions)
    # Bir kanadı baskın ama forvetleri havada zayıf kadro: orta sistemi yerine o kanattan oynar.
    for side in ({"AML", "DL"}, {"AMR", "DR"}):
        yield shifted(shifted(squad, everything, 5, side), "heading jumping strength", -5, {"ST"})


@pytest.fixture(scope="module")
def tactics(squad):
    return [tactic for variant in variants(squad) for tactic in best_tactics(variant)]


def test_every_instruction_is_always_given(tactics):
    names = {name for _, name, _, _ in _FIELDS.values()}
    allowed = {name: {value for value, _ in values.values()} for _, name, _, values in _FIELDS.values()}
    for tactic in tactics:
        assert {i.name for i in tactic.instructions} == names and len(tactic.instructions) == len(names)
        assert all(i.value in allowed[i.name] for i in tactic.instructions)
        assert tactic.mentality.value in dict(_MENTALITIES)


def test_every_option_can_be_recommended(tactics):
    """Kadro hangi özellikte olursa olsun hiç çıkmayan seçenek ölü koddur."""
    seen = {(i.name, i.value) for t in tactics for i in t.instructions}
    options = {(name, value) for _, name, _, values in _FIELDS.values() for value, _ in values.values()}
    assert options - seen == set()
    assert {t.mentality.value for t in tactics} == set(dict(_MENTALITIES))


def test_instructions_never_contradict(tactics):
    for tactic in tactics:
        v = {i.name: i.value for i in tactic.instructions}
        where = (tactic.system.name, tactic.formation.name, v)
        cautious = tactic.mentality.value in {"Çok Savunmacı", "Savunmacı", "Temkinli"}
        assert not (v["Uzaktan Şutlar"] == "Gördüğün Yerden Vur" and v["Pas Sabrı"].startswith("Ceza")), where
        assert not (v["Pas Sabrı"] == "Erken Orta Yap" and v["Oynanacak Bölge"] == "Merkezden Oyna"), where
        assert not (v["Oynanacak Bölge"] == "Merkezden Oyna" and v["Hücum Genişliği"] == "Daha Geniş"), where
        # Oyunun kontra atak sistemleri Temkinli zihniyetle hızlı oynar; zaman geçirmek onlara ters.
        counter = v["Hücum Geçişi"] == "Kontra Atağa Kalk"
        assert (v["Zaman Geçirme"] == "Daha Sık") == (cautious and not counter), where
        assert not (v["Zaman Geçirme"] == "Daha Sık" and v["Top Kalecideyken: Oyuna Sokma Hızı"].startswith("Hızlı")), where
        assert not (v["Hücum Geçişi"] == "Dağılımı Koru" and v["Top Kalecideyken: Oyuna Sokma Hızı"].startswith("Hızlı")), where
        short = v["Top Kalecideyken: Dağıtım Hedefi"].startswith("Defans")
        assert short == (v["Top Kalecideyken: Aut Atışları"] == "Kısa Pasla Başla"), where
        assert v["Rakip Kaleci Top Dağıtımı"].startswith("Evet") == (v["Pres Hattı"] == "Önde Pres"), where
        assert not (v["Savunma Hattı"] == "Daha Geride" and v["Savunma Hattı Hareketliliği"].startswith("Ofsayt")), where
        assert not (v["Pres Şiddeti"] == "Daha Az" and v["Topa Müdahale Ederken"].startswith("Daha Sert")), where
        assert not (cautious and not counter and v["Tempo"] == "Daha Yüksek"), where
        assert not (cautious and not counter and v["Maç İçi Serbestlik"] == "Daha Yaratıcı Oyna"), where


def test_system_keeps_its_core_instructions(tactics):
    """Kadro verisi, seçilen sistemi o sistem yapan talimatları bozmaz."""
    for tactic in tactics:
        system, given = tactic.system, {i.name: i.value for i in tactic.instructions}
        assert tactic.formation.key in system.ip
        for key in system.core:
            _, name, _, values = _FIELDS[key]
            assert given[name] == values[system.base[key]][0], (system.name, name)
        if system.name == "Catenaccio":
            assert tactic.formation.count("DC") == 3


def test_every_system_is_valid_and_reachable(tactics):
    assert len(PLAY_STYLES) == 10
    for system in PLAY_STYLES:
        assert system.core <= set(system.base) <= set(_FIELDS)
        assert all(value in _FIELDS[key][3] for key, value in system.base.items())
        assert set(system.ip + system.oop) <= set(BY_KEY)
    assert {t.system.name for t in tactics} == {s.name for s in PLAY_STYLES}


def with_depth(squad: pd.DataFrame, group: str, extra: int) -> pd.DataFrame:
    """Gruptaki en iyi oyuncunun kopyalarını ekler."""
    best = team_profile(squad).starters[group][0]
    row = squad[squad["name"] == best]
    return pd.concat([squad, *[row.assign(name=f"{best} {i}") for i in range(extra)]], ignore_index=True)


def test_many_good_strikers_bring_a_two_striker_plan(squad):
    deep = with_depth(squad, "forvet", 3)
    assert len(team_profile(deep).starters["forvet"]) == 4
    plan = choose_tactics(deep)[0]
    assert plan.formation.count("ST") == 2
    assert "4 kaliteli forvet bulunduğu için çift forvetli" in plan.formation_reason


def test_many_good_wingers_bring_a_winger_plan(squad):
    assert choose_tactics(with_depth(squad, "kanat/ofansif orta saha", 2))[0].formation.count("AML", "AMR", "AMC") >= 2


def test_central_depth_without_wingers_brings_a_central_plan(squad):
    central = with_depth(squad, "merkez orta saha", 3)
    central = central[[not {"AML", "AMR", "ML", "MR"}.intersection(p) for p in central["positions"]]]
    central = central.reset_index(drop=True)
    assert choose_tactics(central)[0].formation.count("AML", "AMR", "ML", "MR") == 0


def test_depth_rewards_only_formations_that_use_it(squad):
    profile = team_profile(with_depth(squad, "forvet", 3))
    assert depth_effects(BY_KEY["4222"], profile)["forvet"] > 0 > depth_effects(BY_KEY["4231"], profile)["forvet"]


def test_starters_are_counted_in_their_natural_position(squad):
    positions = dict(zip(squad["name"], squad["positions"]))
    for group, names in team_profile(squad).starters.items():
        assert all(DEPTH_GROUPS[group][0].intersection(positions[name]) for name in names)


def test_app_shows_mentality_and_all_instructions():
    app = AppTest.from_file(str(SAMPLE.parents[1] / "app.py"), default_timeout=60).run()
    app.sidebar.button[-1].click().run()
    assert not app.exception and not app.error
    assert [m.value in dict(_MENTALITIES) for m in app.metric if m.label == "Zihniyet"] == [True, True]
    systems = {s.name for s in PLAY_STYLES}
    assert [m.value in systems for m in app.metric if m.label == "1. Oyun Sistemi"] == [True, True]
    for label, keys in (("2. Diziliş - Topa Sahipken", IP_FORMATIONS), ("3. Diziliş - Top Rakipteyken", OOP_FORMATIONS)):
        names = {BY_KEY[key].name for key in keys}
        assert [m.value in names for m in app.metric if m.label == label] == [True, True]
    shown = [m.value for m in app.markdown]
    for _, name, _, _ in _FIELDS.values():
        assert sum(text.startswith(f"{name}: **") for text in shown) == 2, name
