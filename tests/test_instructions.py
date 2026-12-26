"""Zihniyet, takım talimatları ve kadro derinliğine göre diziliş seçimi."""
import re
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.analyzer import DEPTH_GROUPS, best_role, find_stars, team_profile
from src.instructions_config import (
    _LIKELY_OPTIONS, _SCREEN_CARDS, _SCREEN_OPTIONS, _SOURCED_OPTIONS, CARDS, IN_POSSESSION, SETTINGS,
)
from src.parser import ATTRIBUTE_GROUPS, parse_squad
from src.roles_config import BY_KEY, IP_FORMATIONS, OOP_FORMATIONS, PLAY_STYLES
from src.tactic_engine import _MENTALITIES, choose_tactics, depth_effects, cuts_tens

from .squads import best_tactics, confirm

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
        ("passing first_touch off_the_ball", {"DL"}), ("passing first_touch off_the_ball", {"DR"}),
        ("passing first_touch decisions vision", {"DM", "MC"}), ("off_the_ball anticipation acceleration", {"ST"}),
        ("finishing composure off_the_ball dribbling flair technique", WIDE | {"ST"}),
        ("tackling marking positioning reflexes handling", None),
        (everything, {"AML", "DL"}), (everything, {"AMR", "DR"}), (everything, {"AML", "AMR", "DL", "DR"}),
        (everything, {"DM", "MC", "AMC"}),
    ):
        yield shifted(squad, attributes, 5, positions)
        yield shifted(squad, attributes, -5, positions)
    # Bir kanadı baskın ama forvetleri havada zayıf kadro: orta sistemi yerine o kanattan oynar.
    yield shifted(squad, "heading jumping strength", 5, WIDE)  # uzun topu indirebilen kanatlar
    for side in ({"AML", "DL"}, {"AMR", "DR"}):
        yield shifted(shifted(squad, everything, 5, side), "heading jumping strength", -5, {"ST"})


@pytest.fixture(scope="module")
def tactics(squad):
    return [tactic for variant in variants(squad) for tactic in best_tactics(variant)]


def given(tactic) -> dict[str, str]:
    return {i.key: i.value for i in tactic.instructions}


def test_menu_matches_the_game():
    """Oyundaki iki sekmenin kartları, ekrandaki sırayla."""
    names = {phase: [c.name for c in CARDS if c.phase == phase] for phase in (IN_POSSESSION, "Top Rakipteyken")}
    assert names[IN_POSSESSION] == [
        "Pas Anlayışı", "Tempo", "Hücum Genişliği", "Hücum Geçişi", "Maç İçindeki Serbestlik",
        "Zaman Geçirme", "Duran Top Kazanmaya Çalış", "Sabır", "Uzaktan Şutlar", "Orta Açış Şekli",
        "Dripling", "Destek Koşuları", "Oynanacak Bölge", "Pas Karşılama", "Oyun Kurulumu Stratejisi",
        "Aut Atışları", "Kalecinin Topu Oyuna Sokması (Hız)", "Kalecinin Topu Oyuna Sokması",
    ]
    assert names["Top Rakipteyken"] == [
        "Baskı Hattı", "Savunma Hattı", "Savunma Hattı Hareketliliği", "Pres Şiddeti", "Savunma Geçişi",
        "Topa Müdahale Ederken", "Kaleci Top Dağıtımı - Kısa", "Pres Odağı", "Rakibe Orta Fırsatı",
    ]


def test_verified_names_replace_the_file():
    assert not set(_SCREEN_OPTIONS) & set(_SOURCED_OPTIONS) and not set(_LIKELY_OPTIONS) & (set(_SCREEN_OPTIONS) | set(_SOURCED_OPTIONS))
    names = _SCREEN_OPTIONS | _SOURCED_OPTIONS | _LIKELY_OPTIONS
    assert {(s.key, o.key): o.name for s in SETTINGS.values() for o in s.options.values()} == names
    assert set(_SCREEN_CARDS) <= {c.key for c in CARDS} | set(SETTINGS)


def test_every_instruction_is_always_given(tactics):
    for tactic in tactics:
        assert [i.key for i in tactic.instructions] == list(SETTINGS)
        assert all(i.option is SETTINGS[i.key].options[i.value] for i in tactic.instructions)
        assert tactic.mentality.value in dict(_MENTALITIES)


def test_every_option_can_be_recommended(tactics):
    """Kadro hangi özellikte olursa olsun hiç çıkmayan seçenek ölü koddur."""
    seen = {(i.key, i.value) for t in tactics for i in t.instructions}
    options = {(key, option) for key, setting in SETTINGS.items() for option in setting.options}
    assert options - seen == set()
    assert {t.mentality.value for t in tactics} == set(dict(_MENTALITIES))


def test_instructions_never_contradict(tactics):
    for tactic in tactics:
        v = given(tactic)
        where = (tactic.system.name, tactic.formation.name, v)
        cautious = tactic.mentality.value in {"Çok Savunmacı", "Savunmacı", "Temkinli"}
        deep, high = {"lower", "much_lower"}, {"higher", "much_higher"}
        assert not (v["shots_from_distance"] == "encourage" and v["patience"] == "work_ball_into_box"), where
        assert not (v["patience"] == "hit_early_crosses" and v["progress_through"] == "middle"), where
        assert not (v["progress_through"] == "middle" and v["attacking_width"] in {"wider", "much_wider"}), where
        assert not (v["progress_through"] == "both_flanks" and v["attacking_width"] == "much_narrower"), where
        # Aynı kanatta hem dıştan hem içten bindirme istenmez.
        sides = {"left": {"left"}, "right": {"right"}, "both_flanks": {"left", "right"}, "balanced": set()}
        assert not sides[v["overlap"]] & sides[v["underlap"]], where
        # Oyunun kontra atak sistemleri Temkinli zihniyetle hızlı oynar; zaman geçirmek onlara ters.
        counter = v["attacking_transition"] == "counter_attack"
        assert (v["time_wasting"] == "more_often") == (cautious and not counter), where
        quickly = v["gk_distribution_speed"] == "distribute_quickly"
        assert not (quickly and (v["time_wasting"] == "more_often" or v["attacking_transition"] == "hold_shape")), where
        assert (v["gk_distribution"] in {"centre_backs", "playmaker"}) == (v["goal_kicks"] == "short"), where
        assert (v["short_goalkeeper_distribution"] == "yes") == (v["line_of_engagement"] == "high_press"), where
        assert not (v["defensive_line"] in deep and v["defensive_line_behaviour"] == "step_up_more"), where
        assert not (v["line_of_engagement"] == "low_block" and v["defensive_line"] in high), where
        assert not (v["trigger_press"] in {"less_often", "much_less_often"} and v["tackling"] == "get_stuck_in"), where
        assert not (cautious and not counter and v["tempo"] in high), where
        assert not (cautious and not counter and v["creative_freedom"] == "more_expressive"), where


def test_system_keeps_its_core_instructions(tactics):
    """Kadro verisi, seçilen sistemi o sistem yapan talimatların yönünü bozmaz; en fazla bir kademe ileri götürür."""
    for tactic in tactics:
        system, values = tactic.system, given(tactic)
        assert tactic.formation.key in system.ip
        for key in system.core:
            assert values[key] in {system.base[key], f"much_{system.base[key]}"}, (system.name, key)
        if system.name == "Catenaccio":
            assert tactic.formation.count("DC") == 3


def test_every_system_is_valid_and_reachable(tactics):
    assert len(PLAY_STYLES) == 10
    for system in PLAY_STYLES:
        assert system.core <= set(system.base) <= set(SETTINGS)
        assert all(value in SETTINGS[key].options for key, value in system.base.items())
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
    assert "4 kaliteli forvet" in plan.formation_reason and "çift forvetli" in plan.formation_reason


def test_many_good_wingers_bring_a_winger_plan(squad):
    for plan in choose_tactics(with_depth(squad, "kanat", 2)):
        assert plan.formation.count("AML", "AMR", "ML", "MR") == 2


def test_many_good_number_tens_keep_the_position_in_both_plans(squad):
    deep = with_depth(squad, "10 numara", 3)
    assert len(team_profile(deep).starters["10 numara"]) >= 4
    for plan in choose_tactics(deep):
        assert plan.formation.count("AMC") >= 1
    assert cuts_tens(BY_KEY["433"], team_profile(deep)) and not cuts_tens(BY_KEY["433"], team_profile(squad))


def test_central_depth_without_wingers_brings_a_central_plan(squad):
    central = with_depth(squad, "merkez orta saha", 3)
    central = central[[not {"AML", "AMR", "ML", "MR"}.intersection(p) for p in central["positions"]]]
    central = central.reset_index(drop=True)
    assert choose_tactics(central)[0].formation.count("AML", "AMR", "ML", "MR") == 0


def test_star_weight_decides_close_calls_only(squad):
    """Yıldız, yakın puanlı rakibinin yerine geçer; çok geride kalan oyuncu yalnızca adı yüzünden ilk 11'e giremez."""
    slots = {a.player: a.ip_slot.position for a in choose_tactics(squad)[0].lineup}
    starter = next(n for n, position in slots.items() if position == "ST")
    row = squad[squad["name"] == starter]
    skills = [a for group in ATTRIBUTE_GROUPS.values() for a in group]
    for drop, plays in ((1, True), (6, False)):
        rival = row.assign(name="Rakip", **{a: (row[a] - drop).clip(lower=1) for a in skills})
        # Diziliş ikinci forvete yer açmasın diye asıl oyuncunun bir eşi daha var.
        both = pd.concat([squad, row.assign(name="Eş"), rival], ignore_index=True)
        assert "Rakip" not in {a.player for a in choose_tactics(both, stars=[])[0].lineup}
        plan = choose_tactics(both, stars=["Rakip"])[0]
        assert ("Rakip" in {a.player for a in plan.lineup}) is plays
        assert ("giremedi" in plan.star_note) is not plays


def test_side_positions_count_half_in_depth(squad):
    """Yan mevkileri olan 10 numaralar kanatta ve forvette bolluk gibi görünmez."""
    deep = with_depth(squad, "10 numara", 3)
    wide = deep.assign(positions=[sorted({*p, "AMR", "ST"}) if "AMC" in p else p for p in deep["positions"]])
    full, half = team_profile(wide), team_profile(wide.assign(main=[["AMC"] if "AMC" in p else p for p in wide["positions"]]))
    assert full.depth == {g: len(names) for g, names in full.starters.items()}
    assert half.depth["10 numara"] == full.depth["10 numara"]
    assert half.depth["forvet"] < full.depth["forvet"] and half.depth["kanat"] < full.depth["kanat"]


def test_stars_that_share_one_position_do_not_break_the_plans(squad):
    keepers = [n for n, p in zip(squad["name"], squad["positions"]) if p == ["GK"]][:2]
    for plan in choose_tactics(squad, stars=keepers):
        assert "giremedi" in plan.star_note and len({a.player for a in plan.lineup}) == 11


def test_stars_come_from_ability_wage_and_status(squad):
    assert find_stars(squad) == []  # örnek dosyada bu sütunlar yok
    known = squad.assign(ability=3.0, wage=range(1, len(squad) + 1), star_status=False)
    first, rich = squad["name"].iloc[0], squad["name"].iloc[-1]
    known.loc[known["name"] == first, ["ability", "wage", "star_status"]] = [4.0, 99, True]
    assert find_stars(known) == [first]
    assert rich not in find_stars(known)  # yalnızca maaşı yüksek olan yıldız sayılmaz
    assert find_stars(squad.assign(wage=known["wage"])) == []


def test_app_builds_around_the_chosen_star():
    app = AppTest.from_file(str(SAMPLE.parents[1] / "app.py"), default_timeout=60).run()
    app.sidebar.button[-1].click().run()
    confirm(app)
    app.multiselect[1].select("Leonardo Ricci").run()
    assert not app.exception and sum("Leonardo Ricci (" in m.value.replace("\\", "") for m in app.markdown if "**Yıldızlar:**" in m.value) == 2
    app.multiselect[0].select("Leonardo Ricci").run()
    assert not app.exception and not any("**Yıldızlar:**" in m.value for m in app.markdown)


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
    confirm(app)
    assert not app.exception and not app.error
    assert [m.value in dict(_MENTALITIES) for m in app.metric if m.label == "Zihniyet"] == [True, True]
    systems = {s.name for s in PLAY_STYLES}
    assert [m.value in systems for m in app.metric if m.label == "1. Oyun Sistemi"] == [True, True]
    for label, keys in (("2. Diziliş - Topa Sahipken", IP_FORMATIONS), ("3. Diziliş - Top Rakipteyken", OOP_FORMATIONS)):
        names = {BY_KEY[key].name for key in keys}
        assert [m.value in names for m in app.metric if m.label == label] == [True, True]
    shown = [m.value for m in app.markdown]
    assert shown.count("**Neden bu taktik?**") == 2
    boxes = [text for text in shown if text.startswith("**Zayıf bölgeler**")]
    assert len(boxes) == 2 and all("eşleşme" not in box for box in boxes)
    for card in CARDS:
        assert sum(re.sub(r"\\(.)", r"\1", text) == f":small[:gray[{card.name}]]" for text in shown) == 2, card.name
    for setting in SETTINGS.values():
        for option in setting.options.values():
            assert sum(f":small[:gray[{option.english}]]" in re.sub(r"\\(.)", r"\1", text) for text in shown) >= 2, option


def test_weak_positions_say_why(squad):
    """Zayıf bölgenin nedeni, oyuncunun gerçekten düşük özelliğini ya da mevkisi dışında oynamasını söyler."""
    weak = squad.copy()
    weak.loc[weak["positions"].map(lambda p: "GK" in p), ["reflexes", "handling", "command_of_area"]] = 1
    spot = next(w for t in choose_tactics(weak) for w in t.weak_spots if w.position == "Kaleci")
    assert "(1)" in spot.reason
    moved = squad.copy()
    moved["positions"] = [p if "GK" in p else ["DC"] for p in moved["positions"]]
    assert any("sıl mevki" in w.reason for w in choose_tactics(moved)[0].weak_spots)
