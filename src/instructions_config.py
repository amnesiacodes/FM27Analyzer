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

# Aşağıdaki adların hepsi FM27'den. Ekranlar: Kaan'ın görüntüleri ve theFMU'daki FM27 taktikleri
# (thefmu.net/files/file/ altında 299, 319, 332 ve 342 numaralı sayfalar).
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
    "overlap": "Kanattan Bindirme",
    "underlap": "İçeriden Bindirme",
}
_SCREEN_OPTIONS = {
    ("passing_directness", "much_shorter"): "Aşırı Kısa Pas",
    ("passing_directness", "shorter"): "Kısa Pas",
    ("passing_directness", "balanced"): "Standart",
    ("passing_directness", "more_direct"): "Dikine Uzun Paslı",
    ("passing_directness", "much_more_direct"): "İleri Şişir",
    ("tempo", "much_lower"): "Çok Düşük",
    ("tempo", "higher"): "Yüksek",
    ("tempo", "much_higher"): "Daha Yüksek",
    ("attacking_width", "much_narrower"): "Çok Dar Alan",
    ("attacking_width", "narrower"): "Dar Alan",
    ("attacking_width", "standard"): "Standart",
    ("attacking_width", "wider"): "Geniş Alan",
    ("attacking_width", "much_wider"): "Çok Geniş Alan",
    ("attacking_transition", "hold_shape"): "Dağılımı Koru",
    ("attacking_transition", "standard"): "Standart",
    ("attacking_transition", "counter_attack"): "Kontratak",
    ("creative_freedom", "more_disciplined"): "Daha Disiplinli",
    ("creative_freedom", "balanced"): "Dengeli",
    ("creative_freedom", "more_expressive"): "Daha Yaratıcı",
    ("time_wasting", "less_often"): "Daha Seyrek",
    ("time_wasting", "standard"): "Standart",
    ("time_wasting", "more_often"): "Daha Sık",
    ("play_for_set_pieces", "keep_ball_in_play"): "Top Oyun İçinde Kalsın",
    ("play_for_set_pieces", "play_for_set_pieces"): "Duran Top Kazanmaya Çalış",
    ("patience", "work_ball_into_box"): "Rakip Ceza Alanına Paslaşarak Gir",
    ("patience", "balanced"): "Standart",
    ("patience", "hit_early_crosses"): "Fazla Bekletmeden Orta Aç",
    ("shots_from_distance", "discourage"): "Vazgeçir",
    ("shots_from_distance", "balanced"): "Dengeli",
    ("shots_from_distance", "encourage"): "Cesaretlendir",
    ("crossing_style", "balanced"): "Dengeli",
    ("crossing_style", "floated_crosses"): "Havadan Orta Yap",
    ("crossing_style", "whipped_crosses"): "Sert Orta Yap",
    ("crossing_style", "low_crosses"): "Yerden Orta Yap",
    ("dribbling", "discourage"): "Vazgeçir",
    ("dribbling", "balanced"): "Dengeli",
    ("dribbling", "encourage"): "Teşvik et",
    ("overlap", "balanced"): "Dengeli",
    ("overlap", "both_flanks"): "İki Kanatta Bekler Desteğe Gelsin",
    ("underlap", "balanced"): "Dengeli",
    ("underlap", "both_flanks"): "İki Bek İçeri Bindirsin",
    ("progress_through", "balanced"): "Dengeli",
    ("progress_through", "middle"): "Orta",
    ("progress_through", "left"): "Sol",
    ("progress_through", "right"): "Sağ",
    ("progress_through", "both_flanks"): "Her İki Kanat",
    ("pass_reception", "pass_to_feet"): "Ayağa Pas Ver",
    ("pass_reception", "balanced"): "Dengeli",
    ("pass_reception", "pass_into_space"): "Koşu Yoluna Pas Yap",
    ("build_up_strategy", "play_through_press"): "Presi Paslaşarak Kır",
    ("build_up_strategy", "balanced"): "Dengeli",
    ("goal_kicks", "short"): "Kısa",
    ("goal_kicks", "mixed"): "Karışık",
    ("goal_kicks", "long"): "Uzun",
    ("gk_distribution_speed", "slow_pace_down"): "Tempoyu Düşür",
    ("gk_distribution_speed", "balanced"): "Dengeli",
    ("gk_distribution_speed", "distribute_quickly"): "Topu Hızlıca Çıkar",
    ("gk_distribution", "balanced"): "Dengeli",
    ("gk_distribution", "centre_backs"): "Stoperler",
    ("gk_distribution", "full_backs"): "Bekler",
    ("gk_distribution", "flanks"): "Kanatlar",
    ("gk_distribution", "playmaker"): "Oyun Kurucu",
    ("gk_distribution", "target_forward"): "Pivot Santrafor",
    ("gk_distribution", "over_opposition_defence"): "Rakip Defansa Doğru",
    ("line_of_engagement", "low_block"): "Derinde Pres",
    ("line_of_engagement", "mid_block"): "Orta Bölgede Pres",
    ("line_of_engagement", "high_press"): "Önde Pres",
    ("defensive_line", "much_lower"): "Çok Geride",
    ("defensive_line", "standard"): "Standart",
    ("defensive_line", "higher"): "Önde",
    ("defensive_line_behaviour", "balanced"): "Dengeli",
    ("trigger_press", "balanced"): "Standart",
    ("trigger_press", "more_often"): "Çok Şiddetli",
    ("trigger_press", "much_more_often"): "Yüksek Şiddetli",
    ("defensive_transition", "regroup"): "Kademeye Dön",
    ("defensive_transition", "standard"): "Standart",
    ("tackling", "standard"): "Standart",
    ("tackling", "get_stuck_in"): "Topa Dal",
    ("short_goalkeeper_distribution", "no"): "Hayır",
    ("short_goalkeeper_distribution", "yes"): "Evet",
    ("pressing_trap", "balanced"): "Dengeli",
    ("pressing_trap", "trap_outside"): "Rakibi Kanatlardan Oynamaya Zorla",
    ("cross_engagement", "balanced"): "Dengeli",
    ("cross_engagement", "invite_crosses"): "Rakibin Orta Yapmasına İzin Ver",
}
# FM27 ekranında görülmeyen adlar. FM27'nin metin numaralarını kullanan FMMatchLens'in Türkçe dosyasından:
# https://github.com/osnsyc/FMMatchLens
_SOURCED_OPTIONS = {
    ("tempo", "lower"): "Düşük",
    ("tempo", "standard"): "Standart",
    ("overlap", "left"): "Sol Bek Desteğe Gelsin",
    ("overlap", "right"): "Sağ Bek Desteğe Gelsin",
    ("underlap", "left"): "Soldan İçe Bindirene Pas At",
    ("underlap", "right"): "Sağdan İçe Bindirene Pas At",
    ("build_up_strategy", "bypass_press"): "Presi Uzun Topla Kır",
    ("defensive_line", "lower"): "Geride",
    ("defensive_transition", "counter_press"): "Karşı Pres",
    ("tackling", "stay_on_feet"): "Ayakta Savun",
    ("pressing_trap", "trap_inside"): "Rakibi Merkezden Oynamaya Zorla",
    ("cross_engagement", "stop_crosses"): "Rakibin Orta Yapmasına İzin Verme",
}
# FM27'den kanıtı bulunamayan adlar. "Çok Önde", ekranda görülen "Çok Geride"nin karşılığı; "Daha Sık Önde Savun" FM26
# ekranından; ötekiler https://github.com/ardakvanc11/HLM26 listesine göre seçildi.
_LIKELY_OPTIONS = {
    ("defensive_line", "much_higher"): "Çok Önde",
    ("defensive_line_behaviour", "drop_off_more"): "Daha Sık Geriye Yaslan",
    ("defensive_line_behaviour", "step_up_more"): "Daha Sık Önde Savun",
    ("trigger_press", "less_often"): "Az Şiddetli",
    ("trigger_press", "much_less_often"): "Çok Az Şiddetli",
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
            settings = tuple(_setting(p, _SCREEN_CARDS.get(p["id"], p["ad"])) for p in parts) if parts else (_setting(item, name),)
            cards.append(Card(item["id"], phase, name, item["adEn"], item["aciklama"], settings))
    return tuple(cards)


CARDS = _load()
SETTINGS = {setting.key: setting for card in CARDS for setting in card.settings}
