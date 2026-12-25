"""Topa sahipken ve top rakipteyken dizilişleri: oyundaki listeler, geçişler ve kadroya göre seçim."""
import numpy as np
import pytest

from src.roles_config import (
    BY_KEY, FORMATIONS, IP, IP_FORMATIONS, OOP, OOP_FORMATIONS, PLAY_STYLES, ROLES, SUGGESTED, familiarity, role_menus, roles_for,
)
from src.tactic_engine import choose_tactics, out_of_possession_options, pair_slots

from .squads import squad_for

COMBINATIONS = [
    (system, BY_KEY[ip], BY_KEY[oop])
    for system in PLAY_STYLES for ip in system.ip for oop in out_of_possession_options(system, BY_KEY[ip])
]


def test_formations_match_the_game_lists():
    """Adlar oyunun iki "Hepsi" sekmesiyle aynı."""
    assert {BY_KEY[k].name for k in IP_FORMATIONS} == {
        "3-2-4-1", "4-2-2-2 OOS Dar", "4-2-3-1 DOS Geniş", "4-3-3 DOS Geniş", "4-4-2 Baklava Dar", "4-2-4 DOS Geniş",
        "4-2-2-2 DOS Geniş", "4-3-2-1 DOS Dar", "5-2-1-2 DOS KB", "3-4-3 DOS Dar", "3-4-3 DOS Geniş", "5-1-2-2 DOS KB",
    }
    assert {BY_KEY[k].name for k in OOP_FORMATIONS} == {
        "4-2-2-2 DOS Geniş", "4-4-1-1 2 DOS", "4-1-4-1 DOS", "4-4-2 Baklava Dar", "4-3-2-1 DOS Dar", "4-3-3 DOS Geniş",
        "5-2-1-2 DOS KB", "3-4-3 DOS Dar", "3-4-3 DOS Geniş", "5-1-2-2 DOS KB",
    }
    assert set(BY_KEY) == set(IP_FORMATIONS) | set(OOP_FORMATIONS)
    assert all(len(f.slots) == 11 and f.slots[0].position == "GK" for f in FORMATIONS)


def test_wing_play_suggestions_match_the_game_screen():
    wing_play = next(s for s in PLAY_STYLES if s.name == "Kanat Oyunu")
    assert [BY_KEY[k].name for k in wing_play.ip[:SUGGESTED]] == ["4-2-4 DOS Geniş", "4-3-3 DOS Geniş", "4-2-3-1 DOS Geniş"]
    assert [BY_KEY[k].name for k in wing_play.oop[:SUGGESTED]] == ["4-2-2-2 DOS Geniş", "4-4-1-1 2 DOS", "5-1-2-2 DOS KB"]


def test_every_formation_is_offered_by_some_system():
    assert {ip.key for _, ip, _ in COMBINATIONS} == set(IP_FORMATIONS)
    assert {oop.key for _, _, oop in COMBINATIONS} == set(OOP_FORMATIONS)
    for system in PLAY_STYLES:
        assert all(out_of_possession_options(system, BY_KEY[key]) for key in system.ip)


def test_players_move_to_a_nearby_position():
    for system, ip, oop in COMBINATIONS:
        targets = pair_slots(ip, oop)
        assert sorted(targets) == list(range(11))
        moves = [(ip.slots[i].position, oop.slots[j].position) for i, j in enumerate(targets)]
        assert all(familiarity([a], b) >= 0.75 for a, b in moves), (ip.name, oop.name, moves)
        assert ip is not oop or all(a == b for a, b in moves)


def test_menus_only_use_roles_selectable_there():
    for system, ip, oop in COMBINATIONS:
        for formation, phase in ((ip, IP), (oop, OOP)):
            for slot, menu in zip(formation.slots, role_menus(formation, phase, system), strict=True):
                assert menu and set(menu) <= set(roles_for(slot.position, phase)), (formation.name, slot, menu)


GAME_ROLES = {
    IP: {
        "GK": "Kaleci, Ayağı İyi Kaleci, Risksiz Oynayan Kaleci",
        "DC": "Stoper, Topla Çıkan Stoper, Ayağı İyi Stoper, Çakılı Stoper, Kenar Stoper, Çizgiden Bindiren Stoper",
        "DL": "Standart Bek, Kanat Bek, İç Koridorda Oynayan Kanat Bek, Stoperleşen Bek, Oyun Kurucu Kanat Bek",
        "WBL": "Kanat Bek, Ofansif Bek, İç Koridorda Oynayan Kanat Bek, Oyun Kurucu Kanat Bek",
        "DM": "Defansif Orta Saha, Derin Oyun Kurucu, İki Yönlü Orta Saha, Gizli Libero, İki Yönlü Oyun Kurucu",
        "MC": "Merkez Orta Saha, Ofansif Orta Saha, Ofansif Oyun Kurucu, Geniş Alanda Oynayan Merkez Orta Saha, "
              "İç Merkez Orta Saha, Oyun Kurucu Orta Saha",
        "ML": "Kanat Orta Saha, Kanat Oyuncusu, Oyun Kurucu Kanat, İç Kanat Oyuncusu",
        "AMC": "Ofansif Orta Saha, Ofansif Oyun Kurucu, Serbest Oyuncu, İkinci Forvet, İç Merkez Orta Saha",
        "AML": "Kanat Oyuncusu, Kanat Forvet, Oyun Kurucu Kanat, Dış Kanat Forvet, İç Kanat Oyuncusu",
        "ST": "Yardımcı Forvet, Merkez Forvet, Pivot Santrafor, Fırsatçı Golcü, İç Forvet, Sahte 9",
    },
    OOP: {
        "GK": "Kaleci, Libero Kaleci, Çizgi Kalecisi",
        "DC": "Stoper, Kesici Stoper, Alan Savunan Stoper, Kenar Stoper, Dar Alanda Oynayan Stoper, "
              "Geniş Alanda Oynayan Stoper",
        "DL": "Standart Bek, Presçi Bek, Alan Savunan Bek",
        "WBL": "Kanat Bek, Presçi Kanat Bek, Alan Savunan Kanat Bek",
        "DM": "Defansif Orta Saha, İçeri Sarkan Defansif Orta Saha, Presçi Defansif Orta Saha, "
              "Karşılayıcı Defansif Orta Saha, Geniş Alanda Oynayan Defansif Orta Saha",
        "MC": "Merkez Orta Saha, Presçi Merkez Orta Saha, Markajcı Merkez Orta Saha, Geniş Bölgede Oynayan Merkez Orta Saha",
        "ML": "Çalışkan Kanat Oyuncusu, Çalışkan Dış Orta Saha, Pres Kırıcı Dış Orta Saha",
        "AML": "Kanat Oyuncusu, Takipçi Kanat, İç Koridorda Bekleyen Kanat, Hareketli Kanat Oyuncusu",
        "AMC": "Ofansif Orta Saha, Takipçi Ofansif Orta Saha, Pres Kırıcı Merkez Ofansif Orta Saha, Hareketli Ofansif Orta Saha",
        "ST": "Merkez Forvet, Takipçi Forvet, Bağlantı Oyuncusu, Hareketli Forvet",
    },
}


@pytest.mark.parametrize("phase,position", [(phase, position) for phase, rows in GAME_ROLES.items() for position in rows])
def test_roles_match_the_game(phase, position):
    assert {ROLES[r].label(phase) for r in roles_for(position, phase)} == set(GAME_ROLES[phase][position].split(", "))


def test_every_role_can_be_recommended():
    offered = {IP: set(), OOP: set()}
    for system, ip, oop in COMBINATIONS:
        for formation, phase in ((ip, IP), (oop, OOP)):
            offered[phase] |= {role for menu in role_menus(formation, phase, system) for role in menu}
    for phase, names in offered.items():
        assert names == {r.name for r in ROLES.values() if phase in r.phases}


@pytest.fixture(scope="module")
def plans():
    """Her sistem ve diziliş çifti için o çifte uygun rastgele bir kadronun Plan A ve Plan B'si."""
    rng = np.random.default_rng(27)
    return [(system, choose_tactics(squad_for(system, ip, oop, rng))) for system, ip, oop in COMBINATIONS]


def test_every_system_and_formation_can_be_the_plan(plans):
    chosen = [plan for _, pair in plans for plan in pair]
    assert {p.system.name for p in chosen} == {s.name for s in PLAY_STYLES}
    assert {p.formation.key for p in chosen} == set(IP_FORMATIONS)
    assert {p.oop_formation.key for p in chosen} == set(OOP_FORMATIONS)


def test_squads_built_for_a_system_get_that_system(plans):
    """Yakın akraba sistemler karışabilir ama kadroların büyük çoğunluğu kendi sistemini almalı."""
    hits = [any(p.system is system for p in pair) for system, pair in plans]
    assert np.mean(hits) >= 0.8
    for system in PLAY_STYLES:
        assert any(pair[0].system is system for wanted, pair in plans if wanted is system), system.name


def test_plans_are_consistent(plans):
    for _, (a, b) in plans:
        assert a.system is not b.system and a.formation is not b.formation
        for plan in (a, b):
            assert len({p.player for p in plan.lineup}) == 11
            assert plan.oop_formation.key in out_of_possession_options(plan.system, plan.formation)
            assert sorted(p.ip_slot.position for p in plan.lineup) == sorted(s.position for s in plan.formation.slots)
            assert sorted(p.oop_slot.position for p in plan.lineup) == sorted(s.position for s in plan.oop_formation.slots)
            for p in plan.lineup:
                assert p.ip_role in roles_for(p.ip_slot.position, IP) and p.oop_role in roles_for(p.oop_slot.position, OOP)
                assert not p.moves or p.player in plan.oop_reason
            weak = {w.position for w in plan.weak_spots}
            assert all(p.score >= plan.xi_score - 4.1 for p in plan.lineup if p.position_label not in weak)
            assert [w.score for w in plan.weak_spots] == sorted(w.score for w in plan.weak_spots) and all(w.reason for w in plan.weak_spots)
            for short in (plan.rationale, plan.system_short, plan.formation_short, plan.oop_short, plan.mentality.short):
                assert short.endswith(".") and short.count(".") == 1 and len(short) <= 110, short  # planda tek kısa cümle
