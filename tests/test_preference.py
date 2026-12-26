"""Kullanıcının diziliş tercihi: Plan A onun seçimi, Plan B uygulamanın kendi önerisi."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.parser import parse_squad
from src.roles_config import BY_KEY, IP, IP_FORMATIONS, OOP, OOP_FORMATIONS, familiarity, roles_for
from src.tactic_engine import choose_tactics, clash

from .squads import confirm

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_squad.html"


@pytest.fixture(scope="module")
def squad():
    return parse_squad(SAMPLE).df


@pytest.fixture(scope="module")
def own(squad):
    return choose_tactics(squad)


def pair(tactic):
    return tactic.formation.key, tactic.oop_formation.key


def test_every_pair_can_be_asked_for(squad, own):
    """Oyunda seçilebilen hiçbir çift elenmez; birbirine uzak dizilişlerde kimin uzağa koştuğu yazılır."""
    warned = 0
    for wanted in ((ip, oop) for ip in IP_FORMATIONS for oop in OOP_FORMATIONS):
        a, b = choose_tactics(squad, wanted=wanted)
        assert pair(a) == wanted and a.asked and not b.asked
        assert b == (own[1] if wanted == pair(own[0]) else own[0])
        assert a.agrees == (wanted == pair(own[0]))
        assert len({p.player for p in a.lineup}) == 11
        assert all(p.ip_role in roles_for(p.ip_slot.position, IP) and p.oop_role in roles_for(p.oop_slot.position, OOP)
                   for p in a.lineup)
        far = [p.player for p in a.lineup if familiarity([p.ip_slot.position], p.oop_slot.position) < 0.75]
        assert bool(a.warning) == bool(far) and all(name in a.warning for name in far)
        warned += bool(far)
        for short in (a.rationale, a.system_short, a.formation_short, a.oop_short, a.mentality.short):
            assert short.endswith(".") and short.count(".") == 1 and len(short) <= 120, short
    assert warned


def test_asking_for_the_own_suggestion_keeps_its_result(squad, own):
    a, _ = choose_tactics(squad, wanted=pair(own[0]))
    assert (a.system, a.lineup, a.score) == (own[0].system, own[0].lineup, own[0].score)


def test_chosen_formation_is_not_explained_as_a_suggestion(squad):
    a, _ = choose_tactics(squad, wanted=("5212", "442d"))
    assert "Senin seçimin" in a.formation_short and "sen seçtin" in a.rationale
    assert "sen seçtin" in a.formation_reason and "öne çıktı" not in a.formation_reason


@pytest.fixture
def app():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    app.sidebar.button[-1].click().run()
    return app


def shown(app, label):
    return [m.value for m in app.metric if m.label == label]


def plan_tabs(app):
    return [t.label for t in app.tabs if t.label.startswith("Plan")]


def test_nothing_is_shown_before_confirmation(app):
    confirm_button = next(b for b in app.main.button if b.label == "Onayla")
    assert "diziliş var mı?" in app.radio[0].label and confirm_button.disabled
    assert not app.metric and not app.tabs and not app.selectbox
    app.radio[0].set_value("Evet").run()
    app.selectbox[0].set_value("4321").run()
    assert next(b for b in app.main.button if b.label == "Onayla").disabled  # ikinci diziliş de gerekli
    assert not app.metric and not app.exception


def test_app_uses_the_confirmed_formations(app, own):
    confirm(app, "4321", "442d")
    assert not app.exception and plan_tabs(app) == ["Plan A (Senin Seçimin)", "Plan B (Uygulamanın Önerisi)"]
    assert shown(app, "2. Diziliş - Topa Sahipken") == [BY_KEY["4321"].name, own[0].formation.name]
    assert shown(app, "3. Diziliş - Top Rakipteyken") == [BY_KEY["442d"].name, own[0].oop_formation.name]
    # Onaylanmayan değişiklik çıktıyı değiştirmez.
    app.selectbox[0].set_value("424").run()
    assert shown(app, "2. Diziliş - Topa Sahipken")[0] == BY_KEY["4321"].name
    assert any("Cevabın değişti" in c.value for c in app.caption)
    confirm(app)
    assert plan_tabs(app) == ["Plan A (Ana Taktik)", "Plan B (Alternatif Taktik)"]
    assert shown(app, "2. Diziliş - Topa Sahipken") == [t.formation.name for t in own]


def test_app_says_when_the_choice_matches_its_own(app, own):
    confirm(app, *pair(own[0]))
    assert plan_tabs(app) == ["Plan A (Senin Seçimin)", "Plan B (Alternatif Taktik)"]
    assert any("kendi önerisiyle aynı" in i.value for i in app.info)
    assert shown(app, "2. Diziliş - Topa Sahipken") == [t.formation.name for t in own]


def places(tactic):
    return {a.player: a.ip_slot.position for a in tactic.lineup}


def test_forced_player_starts_where_asked(squad, own):
    """En zayıf seçimde bile oyuncu istenen yerde oynar; uyumu şişirilmez, Plan B uygulamanın önerisi kalır."""
    for name in (squad["name"].iloc[-1], next(n for n in squad["name"] if n not in places(own[0]))):
        for position in ("GK", "DC", "WBL", "ML", "AML", "ST"):
            a, b = choose_tactics(squad, forced=[(name, position)])
            assert places(a)[name] == position and len(places(a)) == 11
            assert b == own[0]
            score = next(p.score for p in a.lineup if p.player == name)
            assert score <= 100 and f"%{score:.0f}" in a.forced_note
            assert ("gerisinde" in a.forced_note) == (score < a.xi_score - 4)


def test_forced_players_fit_the_chosen_formation(squad):
    names = [n for n, p in zip(squad["name"], squad["positions"]) if "GK" not in p][:3]
    forced = list(zip(names, ("DC", "DC", "AMC")))
    a, _ = choose_tactics(squad, wanted=("4321", "4141"), forced=forced)
    assert pair(a) == ("4321", "4141") and all(places(a)[n] == p for n, p in forced)
    with pytest.raises(ValueError, match="Sol Kanat yeri yok"):
        choose_tactics(squad, wanted=("4321", "4141"), forced=[(names[0], "AML")])


def test_clashes_are_explained():
    assert clash(["GK", "DC", "DC", "ST"]) == clash([]) == clash(["AMC", "AMC"], "4321") == ""
    assert "1 Kaleci yeri var, sen 2" in clash(["GK", "GK"], "4321")
    assert "hiçbir dizilişte yok" in clash(["DL", "WBL"])


def test_forcing_the_own_choice_changes_nothing(squad, own):
    first = own[0].lineup[-1]
    a, b = choose_tactics(squad, forced=[(first.player, first.ip_slot.position)])
    assert a.agrees and a.lineup == own[0].lineup and b == own[1]


def test_app_forces_a_player(app, own):
    name = next(a.player for a in own[0].bench)
    button = lambda: next(b for b in app.main.button if b.label == "Onayla")
    app.radio[0].set_value("Hayır").run()
    forced = next(m for m in app.multiselect if "Kesin oynamasını" in m.label)
    forced.select(name).run()
    assert button().disabled  # mevki de gerekli
    app.selectbox[0].set_value("WBL").run()
    button().click().run()
    assert not app.exception and plan_tabs(app) == ["Plan A (Senin Seçimin)", "Plan B (Uygulamanın Önerisi)"]
    assert sum("**Kesin oynayanlar:**" in m.value for m in app.markdown) == 1
    # Seçilen dizilişte o yer yoksa onaylanamaz.
    app.radio[0].set_value("Evet").run()
    app.selectbox[0].set_value("4321").run()
    app.selectbox[1].set_value("4141").run()
    assert button().disabled and any("Sol Kanat Bek yeri yok" in w.value for w in app.warning)
    # Kadro dışı kalan oyuncu kesin oynatılamaz.
    app.multiselect[0].select(name).run()
    assert not app.exception and button().disabled and any("kadro dışı listesinde" in w.value for w in app.warning)


def test_stars_box_explains_how_stars_are_chosen(app):
    assert any("yalnızca statü değil" in c.value and "garanti etmez" in c.value for c in app.caption)
