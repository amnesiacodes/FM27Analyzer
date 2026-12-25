"""FM27 rolleri, özellik ağırlıkları ve diziliş şablonları.

FM27'de görev (Savunma/Destek/Hücum) yoktur. Her oyuncu iki rol alır: biri takım topa
sahipken (IP), biri top rakipteyken (OOP). Rol adları, mevkileri ve üçer anahtar özelliği
https://wonderkidfinder.com/fm27/roles/ listesinden alınmıştır.

Anahtar özellikler 3x sayılır. 1.5x sayılan destek özellikleri ile fazların mevkilere
göre payı bu projenin varsayımıdır; Sports Interactive resmi katsayı yayımlamaz.
"""
from __future__ import annotations

from dataclasses import dataclass, field

KEY, PREFERABLE = 3.0, 1.5
IP, OOP = "ip", "oop"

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


# Rolleri belirleyen mevki grubu: sağ ve sol aynı rolleri paylaşır.
ROLE_GROUP = {
    "GK": "GK", "DC": "DC", "DR": "FB", "DL": "FB", "WBR": "WB", "WBL": "WB", "DM": "DM", "MC": "MC",
    "MR": "WM", "ML": "WM", "AMC": "AM", "AMR": "W", "AML": "W", "ST": "ST",
}

# grup -> (topa sahipken destek özellikleri, top rakipteyken destek özellikleri, topa sahip fazın puandaki payı)
_SUPPORT: dict[str, tuple[str, str, float]] = {
    "GK": ("kicking throwing passing first_touch composure concentration",
           "aerial_reach command_of_area one_on_ones communication agility concentration anticipation", 0.3),
    "DC": ("passing first_touch composure decisions concentration heading jumping strength",
           "marking tackling positioning heading jumping strength anticipation concentration bravery pace", 0.35),
    "FB": ("passing crossing first_touch technique decisions teamwork stamina pace",
           "marking tackling positioning anticipation concentration work_rate stamina pace", 0.45),
    "WB": ("crossing dribbling technique first_touch off_the_ball teamwork acceleration pace stamina",
           "marking tackling positioning anticipation concentration work_rate stamina acceleration pace", 0.5),
    "DM": ("passing first_touch technique composure decisions teamwork",
           "tackling marking positioning anticipation concentration teamwork work_rate stamina strength", 0.45),
    "MC": ("passing first_touch technique vision composure decisions teamwork off_the_ball",
           "tackling positioning anticipation concentration teamwork work_rate stamina", 0.5),
    "WM": ("crossing dribbling technique first_touch passing off_the_ball acceleration pace",
           "work_rate stamina teamwork positioning concentration tackling marking", 0.6),
    "AM": ("first_touch technique passing composure decisions off_the_ball flair agility",
           "work_rate stamina teamwork anticipation concentration acceleration", 0.7),
    "W": ("dribbling technique first_touch off_the_ball flair agility acceleration pace",
          "work_rate stamina teamwork anticipation acceleration pace", 0.7),
    "ST": ("finishing first_touch technique composure off_the_ball anticipation acceleration",
           "work_rate stamina teamwork anticipation off_the_ball acceleration aggression", 0.75),
}


@dataclass(frozen=True)
class Role:
    name: str
    group: str
    phases: tuple[str, ...]
    key: tuple[str, ...]
    foot: str = ""  # "same": kanadıyla aynı ayak, "opposite": ters ayak

    @property
    def label(self) -> str:
        return TURKISH[self.name]

    def weights(self, phase: str) -> dict[str, float]:
        support = _SUPPORT[self.group][0 if phase == IP else 1].split()
        return {**dict.fromkeys(support, PREFERABLE), **dict.fromkeys(self.key, KEY)}


def ip_share(position: str) -> float:
    """Oyuncu puanında topa sahipkenki rolün payı."""
    return _SUPPORT[ROLE_GROUP[position]][2]


# Türkçe FM'deki yerleşik adlar, sözlük çevirisi değil. Kaynaklar: footballmanager.com/tr yazıları,
# FM'in eski Türkçe sürümleri ve proje sahibinin verdiği karşılıklar.
TURKISH: dict[str, str] = {
    "Goalkeeper": "Kaleci",
    "Ball-Playing Goalkeeper": "Pasör Kaleci",
    "No-Nonsense Goalkeeper": "Çakılı Kaleci",
    "Sweeper Keeper": "Libero Kaleci",
    "Centre-Back": "Stoper",
    "Ball-Playing Centre-Back": "Pasör Stoper",
    "No-Nonsense Centre-Back": "Çakılı Stoper",
    "Overlapping Centre-Back": "İleri Çıkan Stoper",
    "Full-Back": "Bek",
    "Pressing Full-Back": "Çalışkan Bek",
    "Holding Full-Back": "Sabit Bek",
    "Wing-Back": "Kanat Bek",
    "Advanced Wing-Back": "Yaratıcı Kanat Bek",
    "Inside Wing-Back": "İç Kanat Bek",
    "Playmaking Wing-Back": "Oyun Kuran Kanat Bek",
    "Defensive Midfielder": "Defansif Orta Saha",
    "Deep-Lying Playmaker": "Defansif Oyun Kurucu",
    "Half-Back": "Gizli Libero",
    "Screening Defensive Midfielder": "Alan Kapatan Defansif Orta Saha",
    "Pressing Defensive Midfielder": "Pres Yapan Defansif Orta Saha",
    "Central Midfielder": "Merkez Orta Saha",
    "Midfield Playmaker": "Oyun Kurucu Orta Saha",
    "Box-to-Box Midfielder": "İki Yönlü Orta Saha",
    "Channel Midfielder": "Kanada Destek Orta Saha",
    "Wide-Covering Central Midfielder": "Geniş Tutan Merkez Orta Saha",
    "Wide Midfielder": "Çalışkan Kanat Oyuncusu",
    "Wide Central Midfielder": "Geniş Merkez Orta Saha",
    "Attacking Midfielder": "Ofansif Orta Saha",
    "Winger": "Kanat Oyuncusu",
    "Inside Forward": "Kanat Forvet",
    "Wide Forward": "Geniş Forvet",
    "Wide Outlet Winger": "Geniş Yıpratıcı Kanat Oyuncusu",
    "Target Forward": "Pivot Santrafor",
    "Poacher": "Fırsatçı Golcü",
    "Deep-Lying Forward": "Yardımcı Forvet",
    "False Nine": "Sahte Forvet",
    "Channel Forward": "Kanal Forvet",
    "Line-Holding Keeper": "Çizgi Kalecisi",
    "Advanced Centre-Back": "Öne Çıkan Stoper",
    "Wide Centre-Back": "Kenar Stoperi",
    "Stopping Centre-Back": "Kesici Stoper",
    "Covering Centre-Back": "Sigorta Stoper",
    "Inside Full-Back": "İç Bek",
    "Holding Wing-Back": "Tutucu Kanat Bek",
    "Pressing Wing-Back": "Önde Basan Kanat Bek",
    "Dropping Defensive Midfielder": "Derine İnen Ön Libero",
    "Wide-Covering Defensive Midfielder": "Kenar Kapatıcı Ön Libero",
    "Box-to-Box Playmaker": "İki Yönlü Oyun Kurucu",
    "Pressing Central Midfielder": "Baskıcı Merkez Orta Saha",
    "Screening Central Midfielder": "Perdeleyici Merkez Orta Saha",
    "Tracking Wide Midfielder": "Takipçi Kenar Orta Saha",
    "Wide Outlet Midfielder": "Kenar Geçiş Oyuncusu",
    "Advanced Playmaker": "Ofansif Oyun Kurucu",
    "Free Role": "Serbest Rol",
    "Tracking Attacking Midfielder": "Takipçi Ofansif Orta Saha",
    "Central Outlet Attacking Midfielder": "Merkez Geçiş Oyun Kurucusu",
    "Splitting Outlet Attacking Midfielder": "Savunma Arkası Çıkış Oyuncusu",
    "Inside Winger": "Ters Ayaklı Kanat",
    "Half-Space Winger": "İç Koridor Kanadı",
    "Wide Playmaker": "Kenar Oyun Kurucusu",
    "Tracking Winger": "Takipçi Kanat",
    "Inverting Outlet Winger": "İçe Kıvrılan Geçiş Kanadı",
    "Centre Forward": "Santrafor",
    "Second Striker": "İkinci Forvet",
    "Half-Space Forward": "İç Koridor Forveti",
    "Tracking Centre Forward": "Takipçi Santrafor",
    "Central Outlet Centre Forward": "Merkez Geçiş Santraforu",
    "Splitting Outlet Centre Forward": "Savunma Arasını Yaran Santrafor",
}


BOTH = (IP, OOP)
_ROLE_ROWS: dict[str, list[tuple]] = {
    # ad, faz(lar), anahtar özellikler[, ayak]
    "GK": [
        ("Goalkeeper", BOTH, "handling reflexes positioning"),
        ("Ball-Playing Goalkeeper", (IP,), "passing kicking decisions"),
        ("No-Nonsense Goalkeeper", (IP,), "kicking handling reflexes"),
        ("Sweeper Keeper", (OOP,), "rushing_out one_on_ones decisions"),
        ("Line-Holding Keeper", (OOP,), "reflexes positioning handling"),
    ],
    "DC": [
        ("Centre-Back", BOTH, "marking tackling positioning"),
        ("Ball-Playing Centre-Back", (IP,), "passing vision decisions"),
        ("No-Nonsense Centre-Back", (IP,), "heading strength tackling"),
        ("Advanced Centre-Back", (IP,), "passing dribbling decisions"),
        ("Wide Centre-Back", (IP,), "pace passing positioning"),
        ("Overlapping Centre-Back", (IP,), "pace stamina crossing"),
        ("Stopping Centre-Back", (OOP,), "tackling strength decisions"),
        ("Covering Centre-Back", (OOP,), "pace positioning decisions"),
    ],
    "FB": [
        ("Full-Back", BOTH, "tackling marking positioning"),
        ("Inside Full-Back", (IP,), "passing positioning decisions"),
        ("Pressing Full-Back", (OOP,), "work_rate stamina tackling"),
        ("Holding Full-Back", (OOP,), "positioning marking decisions"),
    ],
    "WB": [
        ("Wing-Back", BOTH, "stamina work_rate crossing"),
        ("Advanced Wing-Back", (IP,), "crossing pace stamina"),
        ("Inside Wing-Back", (IP,), "passing decisions stamina"),
        ("Playmaking Wing-Back", (IP,), "passing vision first_touch"),
        ("Holding Wing-Back", (OOP,), "positioning marking tackling"),
        ("Pressing Wing-Back", (OOP,), "work_rate stamina pace"),
    ],
    "DM": [
        ("Defensive Midfielder", BOTH, "tackling positioning decisions"),
        ("Deep-Lying Playmaker", (IP,), "passing vision decisions"),
        ("Half-Back", (IP,), "positioning passing decisions"),
        ("Dropping Defensive Midfielder", (OOP,), "positioning marking tackling"),
        ("Screening Defensive Midfielder", (OOP,), "positioning decisions marking"),
        ("Pressing Defensive Midfielder", (OOP,), "work_rate tackling stamina"),
        ("Wide-Covering Defensive Midfielder", (OOP,), "stamina work_rate positioning"),
    ],
    "MC": [
        ("Central Midfielder", BOTH, "passing decisions work_rate"),
        ("Midfield Playmaker", (IP,), "passing vision first_touch"),
        ("Box-to-Box Midfielder", (IP,), "stamina work_rate off_the_ball"),
        ("Box-to-Box Playmaker", (IP,), "passing stamina vision"),
        ("Channel Midfielder", (IP,), "off_the_ball dribbling pace"),
        ("Pressing Central Midfielder", (OOP,), "work_rate stamina tackling"),
        ("Screening Central Midfielder", (OOP,), "positioning decisions marking"),
        ("Wide-Covering Central Midfielder", (OOP,), "stamina work_rate positioning"),
    ],
    "WM": [
        ("Wide Midfielder", BOTH, "work_rate crossing stamina"),
        ("Wide Central Midfielder", (IP,), "passing decisions first_touch"),
        ("Tracking Wide Midfielder", (OOP,), "work_rate stamina marking"),
        ("Wide Outlet Midfielder", (OOP,), "pace off_the_ball first_touch"),
    ],
    "AM": [
        ("Attacking Midfielder", BOTH, "passing off_the_ball first_touch"),
        ("Advanced Playmaker", (IP,), "vision passing first_touch"),
        ("Free Role", (IP,), "vision dribbling off_the_ball"),
        ("Tracking Attacking Midfielder", (OOP,), "work_rate stamina marking"),
        ("Central Outlet Attacking Midfielder", (OOP,), "off_the_ball first_touch pace"),
        ("Splitting Outlet Attacking Midfielder", (OOP,), "off_the_ball pace first_touch"),
    ],
    "W": [
        ("Winger", BOTH, "crossing dribbling pace", "same"),
        ("Inside Winger", (IP,), "dribbling passing off_the_ball", "opposite"),
        ("Half-Space Winger", (IP,), "passing off_the_ball first_touch", "opposite"),
        ("Wide Playmaker", (IP,), "passing vision first_touch"),
        ("Wide Forward", (IP,), "finishing off_the_ball pace"),
        ("Inside Forward", (IP,), "finishing dribbling off_the_ball", "opposite"),
        ("Tracking Winger", (OOP,), "work_rate stamina marking"),
        ("Wide Outlet Winger", (OOP,), "pace off_the_ball first_touch"),
        ("Inverting Outlet Winger", (OOP,), "pace off_the_ball finishing"),
    ],
    "ST": [
        ("Centre Forward", BOTH, "finishing off_the_ball first_touch"),
        ("Target Forward", (IP,), "heading strength first_touch"),
        ("Poacher", (IP,), "finishing off_the_ball pace"),
        ("Deep-Lying Forward", (IP,), "first_touch passing strength"),
        ("False Nine", (IP,), "passing vision first_touch"),
        ("Channel Forward", (IP,), "pace off_the_ball work_rate"),
        ("Second Striker", (IP,), "off_the_ball finishing first_touch"),
        ("Half-Space Forward", (IP,), "off_the_ball passing dribbling"),
        ("Tracking Centre Forward", (OOP,), "work_rate stamina marking"),
        ("Central Outlet Centre Forward", (OOP,), "off_the_ball strength first_touch"),
        ("Splitting Outlet Centre Forward", (OOP,), "pace off_the_ball finishing"),
    ],
}
ROLES: dict[str, Role] = {
    name: Role(name, group, phases, tuple(key.split()), *extra)
    for group, rows in _ROLE_ROWS.items()
    for name, phases, key, *extra in rows
}


def roles_for(position: str, phase: str) -> list[str]:
    """Bir mevkide o fazda seçilebilen roller."""
    return [r.name for r in ROLES.values() if r.group == ROLE_GROUP[position] and phase in r.phases]


@dataclass(frozen=True)
class Slot:
    position: str
    x: float  # 0 sol çizgi, 100 sağ çizgi (hücum yönü yukarı)
    y: float  # 0 kendi kalemiz, 100 rakip kale
    ip: tuple[str, ...]  # topa sahipken denenecek roller
    oop: tuple[str, ...]  # top rakipteyken denenecek roller


@dataclass(frozen=True)
class Formation:
    key: str
    shape: str
    title: str
    approach: str  # "Baskı", "Hücum", "Denge", "Kontra", "Savunma"
    summary: str
    style: dict[str, float]  # tarzın dayandığı takım metrikleri ve önem katsayıları
    slots: tuple[Slot, ...] = field(repr=False)


def _s(position: str, x: float, y: float, ip: str, oop: str) -> Slot:
    return Slot(position, x, y, tuple(ip.split(", ")), tuple(oop.split(", ")))


# Yan yana oynayan ikililerden biri tutar, diğeri çıkar; pres rolleri yalnızca pres yapan düzenlerde var.
_CB_PASS = "Centre-Back, Ball-Playing Centre-Back"
_CB_DIRECT = "Centre-Back, No-Nonsense Centre-Back"
_STOP, _COVER = "Centre-Back, Stopping Centre-Back", "Centre-Back, Covering Centre-Back"
_GOAL = "Centre Forward, Poacher, Channel Forward"

FORMATIONS: tuple[Formation, ...] = (
    Formation(
        "4231", "4-2-3-1", "Gegenpress", "Baskı",
        "Topu kaybettiği yerde geri kazanan, yüksek tempolu önde baskı düzeni.",
        {"work": 3, "pace": 2, "mentality": 1, "technique": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, Ball-Playing Goalkeeper", "Sweeper Keeper"),
            _s("DL", 11, 30, "Full-Back, Inside Full-Back", "Pressing Full-Back"),
            _s("DC", 36, 23, _CB_PASS, _STOP), _s("DC", 64, 23, _CB_PASS, _COVER),
            _s("DR", 89, 30, "Full-Back", "Pressing Full-Back, Full-Back"),
            _s("DM", 36, 43, "Defensive Midfielder, Half-Back",
               "Defensive Midfielder, Screening Defensive Midfielder"),
            _s("DM", 64, 43, "Deep-Lying Playmaker, Defensive Midfielder", "Pressing Defensive Midfielder"),
            _s("AML", 13, 66, "Winger, Inside Forward, Wide Forward", "Winger, Tracking Winger"),
            _s("AMC", 50, 66, "Attacking Midfielder, Advanced Playmaker, Free Role",
               "Attacking Midfielder, Tracking Attacking Midfielder"),
            _s("AMR", 87, 66, "Winger, Inside Winger, Half-Space Winger", "Tracking Winger, Winger"),
            _s("ST", 50, 87, _GOAL + ", Second Striker", "Centre Forward, Tracking Centre Forward"),
        ),
    ),
    Formation(
        "433", "4-3-3", "Geniş Kanat", "Hücum",
        "Sahayı enine açıp kanat oyuncularını bire birde bırakan, topa sahip olan düzen.",
        {"technique": 3, "pace": 2, "creativity": 2, "work": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, Ball-Playing Goalkeeper", "Goalkeeper, Sweeper Keeper"),
            _s("DL", 11, 30, "Full-Back, Inside Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DC", 36, 23, _CB_PASS, _STOP), _s("DC", 64, 23, _CB_PASS, _COVER),
            _s("DR", 89, 30, "Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DM", 50, 40, "Defensive Midfielder, Deep-Lying Playmaker, Half-Back",
               "Defensive Midfielder, Screening Defensive Midfielder"),
            _s("MC", 30, 55, "Central Midfielder, Box-to-Box Midfielder, Box-to-Box Playmaker",
               "Central Midfielder, Pressing Central Midfielder"),
            _s("MC", 70, 55, "Midfield Playmaker, Channel Midfielder",
               "Central Midfielder, Wide-Covering Central Midfielder"),
            _s("AML", 13, 74, "Winger, Wide Forward, Inside Forward", "Winger, Wide Outlet Winger"),
            _s("AMR", 87, 74, "Winger, Inside Winger, Wide Playmaker", "Winger, Tracking Winger"),
            _s("ST", 50, 87, _GOAL + ", False Nine, Deep-Lying Forward, Target Forward", "Centre Forward, Tracking Centre Forward"),
        ),
    ),
    Formation(
        "442", "4-4-2", "Direkt Kontra", "Kontra",
        "İki kompakt dörtlü hatla karşılayıp topu hızla çift forvete taşıyan düzen.",
        {"pace": 3, "aerial": 2, "finishing": 2, "work": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, No-Nonsense Goalkeeper", "Goalkeeper, Line-Holding Keeper"),
            _s("DL", 11, 30, "Full-Back", "Full-Back, Holding Full-Back"),
            _s("DC", 36, 23, _CB_DIRECT, _STOP), _s("DC", 64, 23, _CB_DIRECT, _COVER),
            _s("DR", 89, 30, "Full-Back", "Full-Back, Holding Full-Back"),
            _s("ML", 12, 58, "Wide Midfielder", "Wide Midfielder, Wide Outlet Midfielder"),
            _s("MC", 37, 50, "Central Midfielder", "Screening Central Midfielder, Central Midfielder"),
            _s("MC", 63, 50, "Box-to-Box Midfielder, Midfield Playmaker, Box-to-Box Playmaker",
               "Central Midfielder, Pressing Central Midfielder"),
            _s("MR", 88, 58, "Wide Midfielder, Wide Central Midfielder", "Wide Midfielder, Tracking Wide Midfielder"),
            _s("ST", 34, 84, "Target Forward, Deep-Lying Forward", "Centre Forward, Tracking Centre Forward"),
            _s("ST", 66, 84, _GOAL, "Central Outlet Centre Forward, Splitting Outlet Centre Forward"),
        ),
    ),
    Formation(
        "352", "3-5-2", "Kanat Bek", "Denge",
        "Genişliği kanat beklerle sağlayıp merkezde sayı üstünlüğü kuran dengeli düzen.",
        {"work": 2, "technique": 2, "defending": 2, "finishing": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, Ball-Playing Goalkeeper", "Goalkeeper, Sweeper Keeper"),
            _s("DC", 22, 24, "Centre-Back, Wide Centre-Back", _STOP),
            _s("DC", 50, 21, _CB_PASS, _COVER),
            _s("DC", 78, 24, "Centre-Back, Wide Centre-Back, Overlapping Centre-Back", _STOP),
            _s("WBL", 11, 52, "Wing-Back, Inside Wing-Back, Playmaking Wing-Back", "Wing-Back, Holding Wing-Back"),
            _s("WBR", 89, 52, "Wing-Back, Advanced Wing-Back", "Wing-Back, Pressing Wing-Back"),
            _s("DM", 50, 40, "Defensive Midfielder, Deep-Lying Playmaker, Half-Back",
               "Defensive Midfielder, Screening Defensive Midfielder"),
            _s("MC", 32, 63, "Central Midfielder, Box-to-Box Midfielder",
               "Central Midfielder, Pressing Central Midfielder"),
            _s("MC", 68, 63, "Midfield Playmaker, Channel Midfielder, Box-to-Box Playmaker",
               "Central Midfielder, Wide-Covering Central Midfielder"),
            _s("ST", 34, 86, "Target Forward, Deep-Lying Forward, False Nine", "Centre Forward, Tracking Centre Forward"),
            _s("ST", 66, 86, _GOAL, "Centre Forward, Splitting Outlet Centre Forward"),
        ),
    ),
    Formation(
        "5212", "5-2-1-2", "Savunma", "Savunma",
        "Beşli savunmayla ceza sahasını kapatıp ofansif orta saha ve çift forvetle çıkan düzen.",
        {"defending": 3, "aerial": 2, "mentality": 2, "pace": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, No-Nonsense Goalkeeper", "Goalkeeper, Line-Holding Keeper"),
            _s("DL", 9, 37, "Full-Back", "Holding Full-Back, Full-Back"),
            _s("DC", 27, 22, _CB_DIRECT, _STOP), _s("DC", 50, 22, _CB_DIRECT, _COVER),
            _s("DC", 73, 22, _CB_DIRECT, _STOP),
            _s("DR", 91, 37, "Full-Back", "Holding Full-Back, Full-Back"),
            _s("MC", 35, 48, "Central Midfielder", "Screening Central Midfielder, Central Midfielder"),
            _s("MC", 65, 48, "Midfield Playmaker, Box-to-Box Midfielder",
               "Central Midfielder, Wide-Covering Central Midfielder"),
            _s("AMC", 50, 67, "Attacking Midfielder, Advanced Playmaker, Free Role",
               "Central Outlet Attacking Midfielder, Attacking Midfielder"),
            _s("ST", 32, 85, "Target Forward, Deep-Lying Forward", "Centre Forward, Central Outlet Centre Forward"),
            _s("ST", 68, 85, _GOAL, "Splitting Outlet Centre Forward, Centre Forward"),
        ),
    ),
    Formation(
        "442d", "4-4-2 Dar Baklava", "Merkez Hakimiyeti", "Denge",
        "Orta sahada dört oyuncuyla merkezi kalabalık tutan, genişliği beklerden alan çift forvetli düzen.",
        {"technique": 3, "creativity": 2, "finishing": 2, "mentality": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, Ball-Playing Goalkeeper", "Goalkeeper, Sweeper Keeper"),
            _s("DL", 11, 32, "Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DC", 36, 23, _CB_PASS, _STOP), _s("DC", 64, 23, _CB_PASS, _COVER),
            _s("DR", 89, 32, "Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DM", 50, 38, "Defensive Midfielder, Deep-Lying Playmaker, Half-Back",
               "Defensive Midfielder, Screening Defensive Midfielder"),
            _s("MC", 25, 52, "Central Midfielder, Box-to-Box Midfielder, Box-to-Box Playmaker",
               "Wide-Covering Central Midfielder, Central Midfielder"),
            _s("MC", 75, 52, "Midfield Playmaker, Channel Midfielder, Central Midfielder",
               "Wide-Covering Central Midfielder, Central Midfielder"),
            _s("AMC", 50, 66, "Attacking Midfielder, Advanced Playmaker, Free Role",
               "Attacking Midfielder, Tracking Attacking Midfielder"),
            _s("ST", 32, 85, "Target Forward, Deep-Lying Forward, False Nine",
               "Centre Forward, Tracking Centre Forward"),
            _s("ST", 68, 85, _GOAL, "Centre Forward, Splitting Outlet Centre Forward"),
        ),
    ),
    Formation(
        "424", "4-2-4", "Dörtlü Hücum", "Hücum",
        "İki kanat ve iki forvetle rakip savunmayı bire birde bırakan, en ofansif düzen.",
        {"pace": 3, "finishing": 3, "creativity": 2, "work": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, Ball-Playing Goalkeeper", "Goalkeeper, Sweeper Keeper"),
            _s("DL", 11, 30, "Full-Back, Inside Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DC", 36, 23, _CB_PASS, _STOP), _s("DC", 64, 23, _CB_PASS, _COVER),
            _s("DR", 89, 30, "Full-Back", "Full-Back, Pressing Full-Back"),
            _s("DM", 36, 43, "Defensive Midfielder, Half-Back",
               "Defensive Midfielder, Screening Defensive Midfielder"),
            _s("DM", 64, 43, "Deep-Lying Playmaker, Defensive Midfielder",
               "Defensive Midfielder, Pressing Defensive Midfielder"),
            _s("AML", 12, 66, "Winger, Wide Forward, Inside Forward", "Winger, Tracking Winger"),
            _s("AMR", 88, 66, "Winger, Inside Winger, Wide Forward", "Winger, Tracking Winger"),
            _s("ST", 34, 85, "Target Forward, Deep-Lying Forward, Second Striker",
               "Centre Forward, Tracking Centre Forward"),
            _s("ST", 66, 85, _GOAL, "Centre Forward, Splitting Outlet Centre Forward"),
        ),
    ),
    Formation(
        "532", "5-3-2", "Derin Blok", "Kontra",
        "Beşli savunmanın önüne üçlü merkez koyup topu kazanınca çift forvete çıkan düzen.",
        {"defending": 3, "work": 2, "finishing": 2, "pace": 1},
        (
            _s("GK", 50, 6, "Goalkeeper, No-Nonsense Goalkeeper", "Goalkeeper, Line-Holding Keeper"),
            _s("DL", 9, 37, "Full-Back", "Full-Back, Holding Full-Back"),
            _s("DC", 27, 22, _CB_DIRECT, _STOP), _s("DC", 50, 22, _CB_PASS, _COVER),
            _s("DC", 73, 22, _CB_DIRECT, _STOP),
            _s("DR", 91, 37, "Full-Back", "Full-Back, Holding Full-Back"),
            _s("MC", 26, 55, "Box-to-Box Midfielder, Central Midfielder",
               "Wide-Covering Central Midfielder, Central Midfielder"),
            _s("MC", 50, 48, "Central Midfielder, Midfield Playmaker",
               "Screening Central Midfielder, Central Midfielder"),
            _s("MC", 74, 55, "Channel Midfielder, Box-to-Box Playmaker, Central Midfielder",
               "Wide-Covering Central Midfielder, Central Midfielder"),
            _s("ST", 32, 85, "Target Forward, Deep-Lying Forward", "Centre Forward, Central Outlet Centre Forward"),
            _s("ST", 68, 85, _GOAL, "Splitting Outlet Centre Forward, Centre Forward"),
        ),
    ),
)
