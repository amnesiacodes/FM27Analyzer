"""Oyundaki Takım Talimatları menüsü: kartlar, seçenekler ve Türkçe adları.

Seçeneklerin tamamı data/team_instructions.json dosyasından gelir. Oyun ekranında görülen ve
kaynaklardan doğrulanan adlar dosyadakinin yerine geçer.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "team_instructions.json"
IN_POSSESSION, OUT_OF_POSSESSION = "Topa Sahipken", "Top Rakipteyken"

# Oyundaki kartlardan okunan adlar. "…" ile biten ad oyunda da kesik görünüyor, devamı bulunamadı.
_SCREEN_CARDS = {
    "creative_freedom": "Maç İçindeki Serbestlik",
    "shots_from_distance": "Uzaktan Şutlar",
    "crossing_style": "Orta Açış Şekli",
    "dribbling": "Dripling",
    "build_up_strategy": "Oyun Kurulumu Stratejisi",
    "goal_kicks": "Aut Atışları",
    "gk_distribution_speed": "Kalecinin Topu Oyuna Sokması (Hız)",
    "gk_distribution": "Kalecinin Topu Oyuna Sokması",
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
    ("play_for_set_pieces", "keep_ball_in_play"): "Top Oyun İçinde Kalsın",
    ("patience", "balanced"): "Standart",
    ("shots_from_distance", "balanced"): "Dengeli",
    ("crossing_style", "balanced"): "Dengeli",
    ("dribbling", "balanced"): "Dengeli",
    ("overlap", "both_flanks"): "İki Kanatta Bekler Desteğe Gelsin",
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
# Ekranda görülmeyen adlar. FM27'nin metin numaralarını kullanan FMMatchLens'in Türkçe dosyasından alındı, ikinci
# kaynaklarla karşılaştırıldı: https://github.com/osnsyc/FMMatchLens ve https://github.com/ardakvanc11/HLM26
_SOURCED_OPTIONS = {
    ("passing_directness", "much_shorter"): "Aşırı Kısa Paslaşma",
    ("passing_directness", "shorter"): "Kısa Paslaşma",
    ("passing_directness", "much_more_direct"): "İleri Şişir",
    ("tempo", "much_lower"): "Çok Düşük",
    ("tempo", "lower"): "Düşük",
    ("tempo", "standard"): "Standart",
    ("tempo", "much_higher"): "Çok Yüksek",
    ("attacking_width", "much_narrower"): "Çok Dar Alan",
    ("attacking_width", "narrower"): "Dar Alan",
    ("attacking_width", "standard"): "Standart",
    ("attacking_width", "wider"): "Geniş Alan",
    ("attacking_transition", "standard"): "Standart",
    ("attacking_transition", "hold_shape"): "Dağılımı Koru",
    ("creative_freedom", "more_disciplined"): "Daha Disiplinli Oyna",
    ("creative_freedom", "more_expressive"): "Daha Yaratıcı Oyna",
    ("time_wasting", "standard"): "Standart",
    ("time_wasting", "more_often"): "Daha Sık",
    ("play_for_set_pieces", "play_for_set_pieces"): "Duran Top Kazanmaya Çalış",
    ("patience", "hit_early_crosses"): "Fazla Bekletmeden Orta Aç",
    ("crossing_style", "floated_crosses"): "Havadan Orta Yap",
    ("crossing_style", "whipped_crosses"): "Sert Orta Yap",
    ("crossing_style", "low_crosses"): "Yerden Orta Yap",
    ("overlap", "balanced"): "Dengeli",
    ("overlap", "left"): "Sol Bek Desteğe Gelsin",
    ("overlap", "right"): "Sağ Bek Desteğe Gelsin",
    ("underlap", "balanced"): "Dengeli",
    ("underlap", "left"): "Soldan İçe Bindirene Pas At",
    ("underlap", "right"): "Sağdan İçe Bindirene Pas At",
    ("underlap", "both_flanks"): "İki Bek İçeri Bindirsin",
    ("pass_reception", "pass_into_space"): "Koşu Yoluna Pas Yap",
    ("build_up_strategy", "play_through_press"): "Presi Paslaşarak Kır",
    ("build_up_strategy", "bypass_press"): "Presi Uzun Topla Kır",
    ("goal_kicks", "short"): "Kısa",
    ("goal_kicks", "long"): "Uzun",
    ("gk_distribution_speed", "slow_pace_down"): "Tempoyu Düşür",
    ("gk_distribution_speed", "distribute_quickly"): "Topu Hızlıca Çıkar",
    ("line_of_engagement", "low_block"): "Derinde Pres",
    ("line_of_engagement", "high_press"): "Önde Pres",
    ("defensive_line", "much_lower"): "Savunmayı Geriye Yasla",
    ("defensive_line", "lower"): "Geride",
    ("defensive_line", "higher"): "Önde",
    ("defensive_line", "much_higher"): "Savunmayı Çok Önde Kur",
    ("defensive_transition", "counter_press"): "Karşı Pres",
    ("defensive_transition", "regroup"): "Kademeye Dön",
    ("tackling", "stay_on_feet"): "Ayakta Savun",
    ("tackling", "get_stuck_in"): "Topa Dal",
    ("pressing_trap", "balanced"): "Dengeli",
    ("pressing_trap", "trap_inside"): "Rakibi Merkezden Oynamaya Zorla",
    ("cross_engagement", "stop_crosses"): "Rakibin Orta Yapmasına İzin Verme",
    ("cross_engagement", "invite_crosses"): "Rakibin Orta Yapmasına İzin Ver",
}
# Kaynakların kesin ad vermediği ya da birbirini tutmadığı seçenekler: dosyadakinden daha güçlü adaylar, doğrulanmadı.
_LIKELY_OPTIONS = {
    ("patience", "work_ball_into_box"): "Paslaşarak Ceza Sahasına Gir",
    ("shots_from_distance", "discourage"): "Vazgeçir",
    ("shots_from_distance", "encourage"): "Destekle",
    ("dribbling", "discourage"): "Daha Az Dripling Yap",
    ("dribbling", "encourage"): "Daha Sık Dripling Yap",
    ("gk_distribution", "over_opposition_defence"): "Rakip Defansın Arkası",
    ("gk_distribution", "target_forward"): "Pivot Santrafor",
    ("defensive_line_behaviour", "drop_off_more"): "Daha Sık Geriye Yaslan",
    ("defensive_line_behaviour", "step_up_more"): "Daha Sık Önde Savun",
    ("trigger_press", "more_often"): "Şiddetli",
    ("trigger_press", "less_often"): "Az Şiddetli",
    ("trigger_press", "much_less_often"): "Çok Az",
}
# Dosyada "ek" olarak duran bu orta seçenek iki kaynakta da yok; oyunda yalnızca iki seçenek var.
_NOT_IN_GAME = {("play_for_set_pieces", "balanced")}
# Ortadaki seçenek yerine başka bir varsayılanla gelen talimatlar.
_DEFAULTS = {"time_wasting": "less_often", "play_for_set_pieces": "keep_ball_in_play"}
# Oyundaki menüde kaleci kartlarının sırası dosyadakinden farklı.
_LAST_CARDS = ("goal_kicks", "gk_distribution_speed", "gk_distribution")


@dataclass(frozen=True)
class Option:
    key: str
    name: str
    english: str
    confirmed: bool  # adı oyundan ya da oyun metnini kullanan bir kaynaktan doğrulandı mı


@dataclass(frozen=True)
class Setting:
    """Tek bir seçim. Destek Koşuları kartında iki tane, diğer kartlarda bir tane var."""

    key: str
    name: str
    english: str
    options: dict[str, Option]

    @property
    def default(self) -> str:
        return _DEFAULTS.get(self.key) or next(k for k in ("standard", "balanced", "mixed", "mid_block", "no") if k in self.options)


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
        key = (raw["id"], option["id"])
        if key in _NOT_IN_GAME:
            continue
        known = _SCREEN_OPTIONS.get(key) or _SOURCED_OPTIONS.get(key)
        label = known or _LIKELY_OPTIONS.get(key) or option["ad"]
        options[option["id"]] = Option(option["id"], label, option["adEn"], known is not None)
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
