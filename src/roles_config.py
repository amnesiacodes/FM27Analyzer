"""Mevkiler, roller, özellik ağırlıkları ve diziliş şablonları.

Ağırlıklar oyunun resmi katsayıları DEĞİLDİR: Sports Interactive bunları yayımlamaz.
Rolün anahtar özellikleri 3x, tercih edilenleri 1.5x sayılır; göreve özel ekler
`duties` altındadır. İstediğin gibi değiştirebilirsin.

FM26 ile birlikte görevler (Savunma/Destek/Hücum) oyundan kalktı ve her oyuncu
"topa sahipken" ile "top rakipteyken" için ayrı rol almaya başladı. FM27 de böyle.
Bu yüzden her rol/görev ikilisi `fm27` alanında oyundaki karşılığıyla eşlenir.
"""
from __future__ import annotations

from dataclasses import dataclass, field

KEY, PREFERABLE = 3.0, 1.5
DEFEND, SUPPORT, ATTACK = "Savunma", "Destek", "Hücum"

POSITION_LABELS = {
    "GK": "Kaleci", "DR": "Sağ Bek", "DC": "Stoper", "DL": "Sol Bek",
    "WBR": "Sağ Kanat Bek", "WBL": "Sol Kanat Bek", "DM": "Defansif Orta Saha",
    "MR": "Sağ Orta Saha", "MC": "Merkez Orta Saha", "ML": "Sol Orta Saha",
    "AMR": "Sağ Kanat", "AMC": "Ofansif Orta Saha", "AML": "Sol Kanat", "ST": "Santrafor",
}

# Doğal mevkisi olmayan ama yakın mevkide oynayan oyuncuya uygulanan çarpan (çift yönlü).
_NEAR = {
    ("DR", "WBR"): 0.92, ("DL", "WBL"): 0.92, ("DR", "DL"): 0.80, ("WBR", "WBL"): 0.80,
    ("DR", "DC"): 0.78, ("DL", "DC"): 0.78, ("DC", "DM"): 0.78,
    ("WBR", "MR"): 0.85, ("WBL", "ML"): 0.85, ("DM", "MC"): 0.90, ("MC", "AMC"): 0.85,
    ("MR", "AMR"): 0.92, ("ML", "AML"): 0.92, ("MR", "ML"): 0.85, ("AMR", "AML"): 0.88,
    ("AMC", "AMR"): 0.80, ("AMC", "AML"): 0.80, ("AMC", "ST"): 0.82,
    ("AMR", "ST"): 0.78, ("AML", "ST"): 0.78, ("MC", "MR"): 0.75, ("MC", "ML"): 0.75,
}
UNFAMILIAR = 0.50


def familiarity(natural: list[str], target: str) -> float:
    if target in natural:
        return 1.0
    if target == "GK" or natural == ["GK"]:
        return 0.05
    return max((_NEAR.get((p, target), _NEAR.get((target, p), UNFAMILIAR)) for p in natural), default=UNFAMILIAR)


@dataclass(frozen=True)
class Role:
    name: str
    key: tuple[str, ...]
    preferable: tuple[str, ...]
    duties: dict[str, dict[str, float]]  # görev -> ek/ezilen ağırlıklar
    fm27: dict[str, tuple[str, str]]  # görev -> (topa sahipken, top rakipteyken) rol adı
    foot: str = ""  # "same": kanadıyla aynı ayak, "opposite": ters ayak

    def weights(self, duty: str) -> dict[str, float]:
        return {**dict.fromkeys(self.preferable, PREFERABLE), **dict.fromkeys(self.key, KEY), **self.duties[duty]}


def _role(name, key, preferable, duties, fm27, foot="") -> Role:
    return Role(name, tuple(key.split()), tuple(preferable.split()), duties, fm27, foot)


ROLES: dict[str, Role] = {
    "goalkeeper": _role(
        "Kaleci",
        "aerial_reach command_of_area communication handling reflexes concentration positioning agility",
        "kicking one_on_ones throwing anticipation decisions",
        {DEFEND: {}},
        {DEFEND: ("Goalkeeper", "Goalkeeper")},
    ),
    "sweeper_keeper": _role(
        "Libero Kaleci",
        "command_of_area kicking one_on_ones reflexes rushing_out anticipation concentration positioning agility",
        "aerial_reach communication first_touch handling passing throwing composure decisions vision acceleration",
        {DEFEND: {}, SUPPORT: {"passing": KEY, "composure": KEY}},
        {DEFEND: ("Goalkeeper", "Sweeper Keeper"), SUPPORT: ("Ball-Playing Goalkeeper", "Sweeper Keeper")},
    ),
    "centre_back": _role(
        "Stoper",
        "heading marking tackling positioning jumping strength",
        "aggression anticipation bravery composure concentration decisions pace",
        {DEFEND: {}},
        {DEFEND: ("Centre-Back", "Centre-Back")},
    ),
    "ball_playing_defender": _role(
        "Pasör Stoper",
        "heading marking passing tackling composure positioning jumping strength",
        "first_touch technique aggression anticipation bravery concentration decisions vision pace",
        {DEFEND: {}},
        {DEFEND: ("Ball-Playing Centre-Back", "Centre-Back")},
    ),
    "full_back": _role(
        "Bek",
        "marking tackling anticipation concentration positioning teamwork",
        "crossing passing decisions work_rate pace stamina acceleration",
        {DEFEND: {}, SUPPORT: {"crossing": 2.0, "work_rate": 2.0}},
        {DEFEND: ("Full-Back", "Holding Full-Back"), SUPPORT: ("Full-Back", "Full-Back")},
    ),
    "wing_back": _role(
        "Kanat Bek",
        "crossing dribbling teamwork work_rate acceleration stamina",
        "first_touch marking passing tackling technique anticipation concentration decisions "
        "off_the_ball positioning agility balance pace",
        {SUPPORT: {"marking": 2.0, "tackling": 2.0}, ATTACK: {"off_the_ball": KEY, "pace": KEY, "technique": 2.0}},
        {SUPPORT: ("Wing-Back", "Wing-Back"), ATTACK: ("Advanced Wing-Back", "Pressing Wing-Back")},
    ),
    "defensive_midfielder": _role(
        "Defansif Orta Saha",
        "tackling anticipation concentration positioning teamwork",
        "first_touch marking passing aggression composure decisions work_rate stamina strength",
        {DEFEND: {}, SUPPORT: {"passing": 2.0, "decisions": 2.0}},
        {DEFEND: ("Defensive Midfielder", "Screening Defensive Midfielder"),
         SUPPORT: ("Defensive Midfielder", "Defensive Midfielder")},
    ),
    "ball_winning_midfielder": _role(
        "Savaşçı Orta Saha",
        "tackling aggression anticipation teamwork work_rate stamina",
        "marking bravery concentration positioning agility pace strength",
        {DEFEND: {}, SUPPORT: {"passing": PREFERABLE}},
        {DEFEND: ("Defensive Midfielder", "Pressing Defensive Midfielder"),
         SUPPORT: ("Central Midfielder", "Pressing Central Midfielder")},
    ),
    "deep_lying_playmaker": _role(
        "Oyun Kurucu",
        "first_touch passing technique composure decisions teamwork vision",
        "anticipation off_the_ball positioning balance",
        {DEFEND: {"positioning": 2.0, "tackling": PREFERABLE}, SUPPORT: {}},
        {DEFEND: ("Deep-Lying Playmaker", "Screening Defensive Midfielder"),
         SUPPORT: ("Deep-Lying Playmaker", "Defensive Midfielder")},
    ),
    "central_midfielder": _role(
        "Orta Saha",
        "passing tackling decisions teamwork",
        "first_touch technique anticipation composure concentration off_the_ball vision work_rate stamina",
        {DEFEND: {"positioning": KEY, "concentration": KEY}, SUPPORT: {"first_touch": 2.0},
         ATTACK: {"off_the_ball": KEY, "long_shots": PREFERABLE, "tackling": PREFERABLE}},
        {DEFEND: ("Central Midfielder", "Screening Central Midfielder"),
         SUPPORT: ("Central Midfielder", "Central Midfielder"),
         ATTACK: ("Channel Midfielder", "Central Midfielder")},
    ),
    "box_to_box": _role(
        "İki Yönlü Orta Saha",
        "passing tackling off_the_ball teamwork work_rate stamina",
        "dribbling finishing first_touch long_shots technique aggression anticipation composure "
        "decisions positioning acceleration balance pace strength",
        {SUPPORT: {}},
        {SUPPORT: ("Box-To-Box Midfielder", "Central Midfielder")},
    ),
    "advanced_playmaker": _role(
        "İleri Oyun Kurucu",
        "first_touch passing technique composure decisions off_the_ball teamwork vision",
        "dribbling anticipation flair agility",
        {SUPPORT: {}, ATTACK: {"dribbling": 2.0, "acceleration": PREFERABLE}},
        {SUPPORT: ("Advanced Playmaker", "Attacking Midfielder"),
         ATTACK: ("Advanced Playmaker", "Central Outlet Attacking Midfielder")},
    ),
    "attacking_midfielder": _role(
        "Ofansif Orta Saha",
        "first_touch long_shots passing technique anticipation decisions flair off_the_ball",
        "dribbling composure vision agility",
        {SUPPORT: {}, ATTACK: {"dribbling": KEY, "finishing": PREFERABLE}},
        {SUPPORT: ("Attacking Midfielder", "Tracking Attacking Midfielder"),
         ATTACK: ("Attacking Midfielder", "Attacking Midfielder")},
    ),
    "winger": _role(
        "Kanat",
        "crossing dribbling technique acceleration agility pace",
        "first_touch passing off_the_ball work_rate balance stamina",
        {SUPPORT: {"work_rate": 2.0}, ATTACK: {"off_the_ball": 2.0, "flair": PREFERABLE}},
        {SUPPORT: ("Winger", "Tracking Winger"), ATTACK: ("Winger", "Winger")},
        "same",
    ),
    "inverted_winger": _role(
        "Ters Ayaklı Kanat",
        "dribbling passing technique acceleration agility",
        "first_touch long_shots composure decisions off_the_ball vision work_rate balance pace",
        {SUPPORT: {"work_rate": 2.0}, ATTACK: {"off_the_ball": KEY, "finishing": PREFERABLE, "pace": 2.0}},
        {SUPPORT: ("Inside Winger", "Tracking Winger"), ATTACK: ("Inside Forward", "Winger")},
        "opposite",
    ),
    "advanced_forward": _role(
        "Forvet",
        "dribbling finishing first_touch technique composure off_the_ball acceleration",
        "passing anticipation decisions work_rate agility balance pace stamina",
        {ATTACK: {}},
        {ATTACK: ("Centre Forward", "Centre Forward")},
    ),
    "creative_forward": _role(
        "Yaratıcı Forvet",
        "first_touch passing technique composure decisions off_the_ball teamwork",
        "finishing anticipation flair vision balance strength",
        {SUPPORT: {}, ATTACK: {"finishing": 2.5, "dribbling": PREFERABLE}},
        {SUPPORT: ("Deep-Lying Forward", "Tracking Centre Forward"),
         ATTACK: ("Deep-Lying Forward", "Centre Forward")},
    ),
    "poacher": _role(
        "Fırsatçı Golcü",
        "finishing anticipation composure off_the_ball",
        "first_touch heading technique decisions acceleration",
        {ATTACK: {}},
        {ATTACK: ("Poacher", "Central Outlet Centre Forward")},
    ),
    "target_forward": _role(
        "Pivot Santrafor",
        "heading bravery jumping strength balance",
        "finishing first_touch aggression anticipation composure decisions off_the_ball teamwork",
        {SUPPORT: {"teamwork": 2.0}, ATTACK: {"finishing": KEY}},
        {SUPPORT: ("Target Forward", "Centre Forward"), ATTACK: ("Target Forward", "Central Outlet Centre Forward")},
    ),
}

# FM27'de rol listesi mevkiye bağlıdır; aynı rol başka mevkide başka adla seçilir.
_FM27_BY_POSITION: dict[tuple[str, str, str], tuple[str, str]] = {
    ("DM", "ball_winning_midfielder", SUPPORT): ("Defensive Midfielder", "Pressing Defensive Midfielder"),
    ("MC", "ball_winning_midfielder", DEFEND): ("Central Midfielder", "Pressing Central Midfielder"),
    ("MC", "deep_lying_playmaker", DEFEND): ("Midfield Playmaker", "Screening Central Midfielder"),
    ("MC", "deep_lying_playmaker", SUPPORT): ("Midfield Playmaker", "Central Midfielder"),
    ("MC", "advanced_playmaker", SUPPORT): ("Midfield Playmaker", "Central Midfielder"),
    ("MC", "advanced_playmaker", ATTACK): ("Midfield Playmaker", "Central Midfielder"),
    **{
        (side, role, duty): ("Wide Midfielder", oop)
        for side in ("ML", "MR")
        for role in ("winger", "inverted_winger")
        for duty, oop in ((SUPPORT, "Tracking Wide Midfielder"), (ATTACK, "Wide Midfielder"))
    },
}


def fm27_roles(role_key: str, duty: str, position: str) -> tuple[str, str]:
    """Oyunda o mevkide seçilecek (topa sahipken, top rakipteyken) rol adları."""
    return _FM27_BY_POSITION.get((position, role_key, duty), ROLES[role_key].fm27[duty])


# Bir mevkide oynanabilecek roller ("en iyi rol" hesabında kullanılır).
_WIDE = ["winger", "inverted_winger"]
POSITION_ROLES: dict[str, list[str]] = {
    "GK": ["goalkeeper", "sweeper_keeper"],
    "DC": ["centre_back", "ball_playing_defender"],
    **{p: ["full_back", "wing_back"] for p in ("DR", "DL")},
    **{p: ["wing_back"] for p in ("WBR", "WBL")},
    "DM": ["defensive_midfielder", "ball_winning_midfielder", "deep_lying_playmaker"],
    "MC": ["central_midfielder", "box_to_box", "ball_winning_midfielder", "deep_lying_playmaker", "advanced_playmaker"],
    **{p: _WIDE for p in ("MR", "ML", "AMR", "AML")},
    "AMC": ["attacking_midfielder", "advanced_playmaker"],
    "ST": ["advanced_forward", "creative_forward", "poacher", "target_forward"],
}


@dataclass(frozen=True)
class Slot:
    position: str
    x: float  # 0 sol çizgi, 100 sağ çizgi (hücum yönü yukarı)
    y: float  # 0 kendi kalemiz, 100 rakip kale
    options: tuple[tuple[str, str], ...]  # denenecek (rol, görev) ikilileri


@dataclass(frozen=True)
class Formation:
    key: str
    shape: str
    title: str
    approach: str  # "Baskı", "Hücum", "Denge", "Kontra", "Savunma"
    summary: str
    style: dict[str, float]  # tarzın dayandığı takım metrikleri ve önem katsayıları
    slots: tuple[Slot, ...] = field(repr=False)


def _s(position: str, x: float, y: float, *options: tuple[str, str]) -> Slot:
    return Slot(position, x, y, options)


_GK = _s("GK", 50, 6, ("goalkeeper", DEFEND), ("sweeper_keeper", DEFEND), ("sweeper_keeper", SUPPORT))
_CB = (("centre_back", DEFEND), ("ball_playing_defender", DEFEND))
_DM_D = (("defensive_midfielder", DEFEND), ("ball_winning_midfielder", DEFEND), ("deep_lying_playmaker", DEFEND))
_MC_S = (("box_to_box", SUPPORT), ("central_midfielder", SUPPORT), ("deep_lying_playmaker", SUPPORT),
         ("ball_winning_midfielder", SUPPORT))
_MC_D = (("central_midfielder", DEFEND), ("ball_winning_midfielder", DEFEND), ("deep_lying_playmaker", DEFEND))
_AMC = (("attacking_midfielder", SUPPORT), ("attacking_midfielder", ATTACK), ("advanced_playmaker", SUPPORT))
_WIDE_A = (("winger", ATTACK), ("inverted_winger", ATTACK))
_WIDE_S = (("winger", SUPPORT), ("inverted_winger", SUPPORT))
_ST_A = (("advanced_forward", ATTACK), ("poacher", ATTACK))
_ST_S = (("creative_forward", SUPPORT), ("target_forward", SUPPORT))

FORMATIONS: tuple[Formation, ...] = (
    Formation(
        "4231", "4-2-3-1", "Gegenpress", "Baskı",
        "Topu kaybettiği yerde geri kazanan, yüksek tempolu önde baskı düzeni.",
        {"work": 3, "pace": 2, "mentality": 1, "technique": 1},
        (
            _GK,
            _s("DL", 11, 30, ("wing_back", SUPPORT), ("wing_back", ATTACK)), _s("DC", 36, 23, *_CB),
            _s("DC", 64, 23, *_CB), _s("DR", 89, 30, ("full_back", SUPPORT), ("wing_back", SUPPORT)),
            _s("DM", 36, 43, *_DM_D),
            _s("DM", 64, 43, ("deep_lying_playmaker", SUPPORT), ("defensive_midfielder", SUPPORT),
               ("ball_winning_midfielder", SUPPORT)),
            _s("AML", 13, 66, *_WIDE_A), _s("AMC", 50, 66, *_AMC), _s("AMR", 87, 66, *_WIDE_S),
            _s("ST", 50, 87, *_ST_A, ("creative_forward", ATTACK)),
        ),
    ),
    Formation(
        "433", "4-3-3", "Geniş Kanat", "Hücum",
        "Sahayı enine açıp kanat oyuncularını bire birde bırakan, topa sahip olan düzen.",
        {"technique": 3, "pace": 2, "creativity": 2, "work": 1},
        (
            _GK,
            _s("DL", 11, 30, ("full_back", SUPPORT), ("wing_back", SUPPORT)), _s("DC", 36, 23, *_CB),
            _s("DC", 64, 23, *_CB), _s("DR", 89, 30, ("wing_back", ATTACK), ("wing_back", SUPPORT)),
            _s("DM", 50, 40, *_DM_D),
            _s("MC", 30, 55, *_MC_S),
            _s("MC", 70, 55, ("advanced_playmaker", SUPPORT), ("central_midfielder", ATTACK),
               ("box_to_box", SUPPORT)),
            _s("AML", 13, 74, *_WIDE_A), _s("AMR", 87, 74, *_WIDE_S, *_WIDE_A),
            _s("ST", 50, 87, *_ST_A, *_ST_S),
        ),
    ),
    Formation(
        "442", "4-4-2", "Direkt Kontra", "Kontra",
        "İki kompakt dörtlü hatla karşılayıp topu hızla çift forvete taşıyan düzen.",
        {"pace": 3, "aerial": 2, "finishing": 2, "work": 1},
        (
            _GK,
            _s("DL", 11, 30, ("full_back", SUPPORT), ("full_back", DEFEND)), _s("DC", 36, 23, *_CB),
            _s("DC", 64, 23, *_CB), _s("DR", 89, 30, ("full_back", SUPPORT), ("full_back", DEFEND)),
            _s("ML", 12, 58, *_WIDE_S, *_WIDE_A), _s("MC", 37, 50, *_MC_D), _s("MC", 63, 50, *_MC_S),
            _s("MR", 88, 58, *_WIDE_S, *_WIDE_A),
            _s("ST", 34, 84, *_ST_S), _s("ST", 66, 84, *_ST_A),
        ),
    ),
    Formation(
        "352", "3-5-2", "Kanat Bek", "Denge",
        "Genişliği kanat beklerle sağlayıp merkezde sayı üstünlüğü kuran dengeli düzen.",
        {"work": 2, "technique": 2, "defending": 2, "finishing": 1},
        (
            _GK,
            _s("DC", 22, 24, *_CB), _s("DC", 50, 21, *_CB), _s("DC", 78, 24, *_CB),
            _s("WBL", 11, 52, ("wing_back", SUPPORT), ("wing_back", ATTACK)),
            _s("WBR", 89, 52, ("wing_back", ATTACK), ("wing_back", SUPPORT)),
            _s("DM", 50, 40, *_DM_D), _s("MC", 32, 63, *_MC_S),
            _s("MC", 68, 63, ("advanced_playmaker", SUPPORT), ("central_midfielder", ATTACK),
               ("box_to_box", SUPPORT)),
            _s("ST", 34, 86, *_ST_S), _s("ST", 66, 86, *_ST_A),
        ),
    ),
    Formation(
        "5212", "5-2-1-2", "Savunma", "Savunma",
        "Beşli savunmayla ceza sahasını kapatıp on numara ve çift forvetle çıkan düzen.",
        {"defending": 3, "aerial": 2, "mentality": 2, "pace": 1},
        (
            _GK,
            _s("DL", 9, 37, ("full_back", SUPPORT), ("wing_back", SUPPORT)),
            _s("DC", 27, 22, *_CB), _s("DC", 50, 22, *_CB), _s("DC", 73, 22, *_CB),
            _s("DR", 91, 37, ("full_back", SUPPORT), ("wing_back", SUPPORT)),
            _s("MC", 35, 48, *_MC_D), _s("MC", 65, 48, *_MC_S), _s("AMC", 50, 67, *_AMC),
            _s("ST", 32, 85, *_ST_S), _s("ST", 68, 85, *_ST_A),
        ),
    ),
)
