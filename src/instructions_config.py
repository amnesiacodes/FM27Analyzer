"""Oyundaki Takım Talimatları menüsü: kartlar, seçenekler ve Türkçe adları.

Seçeneklerin tamamı data/team_instructions.json dosyasından gelir. Oyun ekranında görülen adlar dosyadakinin yerine geçer.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "team_instructions.json"
IN_POSSESSION, OUT_OF_POSSESSION = "Topa Sahipken", "Top Rakipteyken"

# Oyundaki kartlardan okunan adlar. "…" ile bitenler oyunda da kesik görünüyor, devamı bilinmiyor.
_SCREEN_CARDS = {
    "creative_freedom": "Maç İçindeki Serbestlik",
    "shots_from_distance": "Uzaktan Şutlar",
    "crossing_style": "Orta Açış Şekli",
    "dribbling": "Dripling",
    "build_up_strategy": "Oyun Kurulumu Stratejisi",
    "goal_kicks": "Aut Atışları",
    "gk_distribution_speed": "Kalecinin Topu Oyuna S… (Hız)",  # oyunda iki kartın görünen kısmı aynı
    "gk_distribution": "Kalecinin Topu Oyuna S… (Hedef)",
    "defensive_line_behaviour": "Savunma Hattı Hareketliliği",
    "trigger_press": "Pres Şiddeti",
    "tackling": "Topa Müdahale Ederken",
    "short_goalkeeper_distribution": "Kaleci Top Dağıtımı - Kısa",
}
_SCREEN_OPTIONS = {
    ("passing_directness", "more_direct"): "Dikine Uzun …",
    ("tempo", "higher"): "Yüksek",
    ("attacking_width", "much_wider"): "Çok Geniş Alan",
    ("attacking_transition", "counter_attack"): "Kontratak",
    ("creative_freedom", "balanced"): "Dengeli",
    ("time_wasting", "less_often"): "Daha Seyrek",
    ("play_for_set_pieces", "keep_ball_in_play"): "Top Oyun İçin…",
    ("patience", "balanced"): "Standart",
    ("shots_from_distance", "balanced"): "Dengeli",
    ("crossing_style", "balanced"): "Dengeli",
    ("dribbling", "balanced"): "Dengeli",
    ("overlap", "both_flanks"): "İki Kanatta B…",
    ("progress_through", "both_flanks"): "Her İki Kanat",
    ("pass_reception", "balanced"): "Dengeli",
    # Oyunun resmi Türkçe sitesinden: footballmanager.com/tr, "Topa Sahipken, Top Rakipteyken"
    ("pass_reception", "pass_to_feet"): "Ayağa Pas",
    ("build_up_strategy", "balanced"): "Dengeli",
    ("goal_kicks", "mixed"): "Karışık",
    ("gk_distribution_speed", "balanced"): "Dengeli",
    ("gk_distribution", "full_backs"): "Bekler",
    ("line_of_engagement", "mid_block"): "Orta Bölgede Pres",
    ("defensive_line", "standard"): "Standart",
    ("defensive_line_behaviour", "balanced"): "Dengeli",
    ("trigger_press", "much_more_often"): "Çok Şiddetli",
    ("defensive_transition", "standard"): "Standart",
    ("tackling", "standard"): "Standart",
    ("short_goalkeeper_distribution", "no"): "Hayır",
    ("pressing_trap", "trap_outside"): "Rakibi Kanatlardan Oynamaya Zorla",
    ("cross_engagement", "balanced"): "Dengeli",
}
# Oyundaki menüde kaleci kartlarının sırası dosyadakinden farklı.
_LAST_CARDS = ("goal_kicks", "gk_distribution_speed", "gk_distribution")


@dataclass(frozen=True)
class Option:
    key: str
    name: str
    english: str
    confirmed: bool  # adı oyundan görüldü mü


@dataclass(frozen=True)
class Setting:
    """Tek bir seçim. Destek Koşuları kartında iki tane, diğer kartlarda bir tane var."""

    key: str
    name: str
    english: str
    options: dict[str, Option]

    @property
    def default(self) -> str:
        return next(k for k in ("standard", "balanced", "mixed", "mid_block", "no") if k in self.options)


@dataclass(frozen=True)
class Card:
    key: str
    phase: str
    name: str
    english: str
    summary: str
    settings: tuple[Setting, ...]


def _setting(raw: dict, name: str) -> Setting:
    options = {}
    for option in raw["secenekler"]:
        seen = _SCREEN_OPTIONS.get((raw["id"], option["id"]))
        options[option["id"]] = Option(option["id"], seen or option["ad"], option["adEn"], seen is not None)
    return Setting(raw["id"], name, raw["adEn"], options)


def _load() -> tuple[Card, ...]:
    cards = []
    for phase, category in zip((IN_POSSESSION, OUT_OF_POSSESSION), json.loads(DATA.read_text(encoding="utf-8"))["kategoriler"]):
        items = category["talimatlar"]
        items.sort(key=lambda i: _LAST_CARDS.index(i["id"]) if i["id"] in _LAST_CARDS else -1)
        for item in items:
            name = _SCREEN_CARDS.get(item["id"], item["ad"])
            parts = item.get("altAyarlar")
            settings = tuple(_setting(p, p["ad"]) for p in parts) if parts else (_setting(item, name),)
            cards.append(Card(item["id"], phase, name, item["adEn"], item["aciklama"], settings))
    return tuple(cards)


CARDS = _load()
SETTINGS = {setting.key: setting for card in CARDS for setting in card.settings}
