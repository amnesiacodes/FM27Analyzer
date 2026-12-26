"""FM27 rolleri, özellik ağırlıkları ve diziliş şablonları.

FM27'de görev (Savunma/Destek/Hücum) yoktur. Her oyuncu iki rol alır: biri takım topa
sahipken (IP), biri top rakipteyken (OOP). Rol adları, mevkileri ve üçer anahtar özelliği
https://wonderkidfinder.com/fm27/roles/ listesinden alınmıştır. Oyundaki rol ekranında görülen
"Önemli Özellikler" bu listeden üstün gelir (GAME_KEYS).

Her özelliğin ağırlığı mevkiye göre değişir (POSITION_WEIGHTS). Rakamlar oyunun resmi editöründeki güncel yetenek (CA)
ağırlıklarıdır: https://www.fmscout.com/a-guide-to-current-ability-in-football-manager.html (FM21 tablosu; FM27 için
yayımlanmış tablo yok). Editör bu ağırlıkları yetenek puanı için kullanır, sahadaki etkiyi birebir ölçmez.
Rolün anahtar özelliklerine eklenen pay (KEY), özelliklerin fazlara ayrılması ve fazların mevkilere göre payı bu
projenin varsayımıdır.
"""
from __future__ import annotations

from dataclasses import dataclass, field

KEY = 15.0  # rolün anahtar özelliğine, mevkideki ağırlığının üstüne eklenir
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
    ("AMC", "MR"): 0.75, ("AMC", "ML"): 0.75,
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

# Topa sahip fazın oyuncu puanındaki payı
_IP_SHARE = {
    "GK": 0.3, "DC": 0.35, "FB": 0.45, "WB": 0.5, "DM": 0.45, "MC": 0.5, "WM": 0.6, "AM": 0.7, "W": 0.7, "ST": 0.75,
}

# Özellik -> mevki gruplarına göre ağırlık. Editörde 0 olanlar (agresiflik, kararlılık, özel yetenek, doğal form) ile
# mevkiyi anlatmayan duran top özellikleri ve liderlik yazılmaz; bir rolün anahtarıysa yalnızca KEY alırlar.
_GROUPS = ("GK", "FB", "DC", "WB", "DM", "WM", "MC", "W", "AM", "ST")
_EDITOR_WEIGHTS = {
    "crossing": (0, 2, 1, 3, 1, 5, 1, 5, 1, 2),
    "dribbling": (0, 1, 1, 2, 2, 3, 2, 5, 3, 5),
    "finishing": (0, 1, 1, 1, 2, 2, 2, 2, 3, 8),
    "first_touch": (1, 3, 2, 3, 4, 4, 6, 5, 5, 6),
    "heading": (1, 2, 5, 1, 1, 1, 1, 1, 1, 6),
    "long_shots": (0, 1, 1, 1, 3, 2, 3, 2, 3, 2),
    "marking": (0, 3, 8, 2, 3, 1, 3, 1, 1, 1),
    "passing": (3, 2, 2, 3, 4, 3, 6, 2, 4, 2),
    "tackling": (0, 4, 5, 3, 7, 2, 3, 2, 2, 1),
    "technique": (1, 2, 1, 3, 3, 4, 4, 4, 5, 4),
    "anticipation": (3, 3, 5, 3, 5, 3, 3, 3, 3, 5),
    "bravery": (6, 2, 2, 1, 1, 1, 1, 1, 1, 1),
    "composure": (2, 2, 2, 2, 2, 3, 3, 3, 3, 6),
    "concentration": (6, 4, 4, 3, 3, 2, 2, 2, 2, 2),
    "decisions": (10, 7, 10, 5, 8, 5, 7, 5, 6, 5),
    "off_the_ball": (0, 1, 1, 2, 1, 2, 3, 2, 3, 6),
    "positioning": (5, 4, 8, 3, 5, 1, 3, 1, 2, 2),
    "teamwork": (2, 2, 1, 2, 2, 2, 2, 2, 2, 1),
    "vision": (1, 2, 1, 2, 4, 3, 6, 3, 6, 2),
    "work_rate": (1, 2, 2, 2, 4, 3, 3, 3, 3, 2),
    "acceleration": (6, 7, 6, 8, 6, 8, 6, 10, 9, 10),
    "agility": (8, 6, 6, 5, 6, 6, 6, 6, 6, 6),
    "balance": (2, 2, 2, 2, 2, 2, 2, 2, 2, 2),
    "jumping": (1, 2, 6, 1, 1, 1, 1, 1, 1, 5),
    "pace": (3, 5, 5, 6, 4, 6, 5, 10, 7, 7),
    "stamina": (1, 6, 3, 7, 4, 5, 6, 7, 6, 6),
    "strength": (4, 4, 6, 4, 5, 3, 4, 3, 3, 6),
}
_KEEPER_WEIGHTS = {
    "aerial_reach": 6, "command_of_area": 6, "communication": 5, "handling": 8, "kicking": 5, "one_on_ones": 4,
    "reflexes": 8, "throwing": 3,
}
POSITION_WEIGHTS: dict[str, dict[str, float]] = {
    group: {name: float(row[i]) for name, row in _EDITOR_WEIGHTS.items() if row[i]} for i, group in enumerate(_GROUPS)
}
POSITION_WEIGHTS["GK"] |= {name: float(weight) for name, weight in _KEEPER_WEIGHTS.items()}

# Yalnızca tek fazda sayılanlar; fizik ve kalan zihinsel özellikler iki fazda da sayılır.
_PHASE_ONLY = {
    IP: {"crossing", "dribbling", "finishing", "first_touch", "long_shots", "passing", "technique", "composure",
         "off_the_ball", "vision", "kicking", "throwing"},
    OOP: {"marking", "tackling", "positioning", "bravery", "aerial_reach", "command_of_area", "communication", "handling",
          "one_on_ones", "reflexes"},
}


@dataclass(frozen=True)
class Role:
    name: str
    groups: tuple[str, ...]  # rolün seçilebildiği mevki grupları
    phases: tuple[str, ...]
    key: tuple[str, ...]
    foot: str = ""  # "same": kanadıyla aynı ayak, "opposite": ters ayak

    def label(self, phase: str) -> str:
        return TURKISH[phase][self.name]

    def key_attributes(self, phase: str) -> tuple[str, ...]:
        return GAME_KEYS.get((phase, self.name), self.key)

    def weights(self, phase: str, position: str) -> dict[str, float]:
        """Özelliğin mevkideki ağırlığı; rolün anahtar özelliklerinde üstüne KEY eklenir."""
        other = _PHASE_ONLY[OOP if phase == IP else IP]
        weights = {a: w for a, w in POSITION_WEIGHTS[ROLE_GROUP[position]].items() if a not in other}
        for attribute in self.key_attributes(phase):
            weights[attribute] = weights.get(attribute, 0.0) + KEY
        return weights


def ip_share(position: str) -> float:
    """Oyuncu puanında topa sahipkenki rolün payı."""
    return _IP_SHARE[ROLE_GROUP[position]]


# Oyundaki Türkçe adlar; aynı rolün adı iki fazda farklı olabilir. Kaynak proje sahibinin oyundan çıkardığı liste ve
# ekran görüntüleri. İngilizce karşılıklar anlam ve sıraya göre eşlendi, kenar stoperler ile kanat rollerinin
# mevkilere ayrımını proje sahibi oyundan doğruladı.
TURKISH: dict[str, dict[str, str]] = {
    IP: {
        "Goalkeeper": "Kaleci",
        "Ball-Playing Goalkeeper": "Ayağı İyi Kaleci",
        "No-Nonsense Goalkeeper": "Risksiz Oynayan Kaleci",
        "Centre-Back": "Stoper",
        "Advanced Centre-Back": "Topla Çıkan Stoper",
        "Ball-Playing Centre-Back": "Ayağı İyi Stoper",
        "No-Nonsense Centre-Back": "Çakılı Stoper",
        "Wide Centre-Back": "Kenar Stoper",
        "Overlapping Centre-Back": "Çizgiden Bindiren Stoper",
        "Full-Back": "Standart Bek",
        "Wing-Back": "Kanat Bek",
        "Advanced Wing-Back": "Ofansif Bek",
        "Inside Wing-Back": "İç Koridorda Oynayan Kanat Bek",
        "Inside Full-Back": "Stoperleşen Bek",
        "Playmaking Wing-Back": "Oyun Kurucu Kanat Bek",
        "Defensive Midfielder": "Defansif Orta Saha",
        "Deep-Lying Playmaker": "Derin Oyun Kurucu",
        "Box-to-Box Midfielder": "İki Yönlü Orta Saha",
        "Half-Back": "Gizli Libero",
        "Box-to-Box Playmaker": "İki Yönlü Oyun Kurucu",
        "Central Midfielder": "Merkez Orta Saha",
        "Wide Central Midfielder": "Geniş Alanda Oynayan Merkez Orta Saha",
        "Channel Midfielder": "İç Merkez Orta Saha",
        "Midfield Playmaker": "Oyun Kurucu Orta Saha",
        "Wide Midfielder": "Kanat Orta Saha",
        "Winger": "Kanat Oyuncusu",
        "Inside Forward": "Kanat Forvet",
        "Wide Playmaker": "Oyun Kurucu Kanat",
        "Wide Forward": "Dış Kanat Forvet",
        "Inside Winger": "İç Kanat Oyuncusu",
        "Attacking Midfielder": "Ofansif Orta Saha",
        "Advanced Playmaker": "Ofansif Oyun Kurucu",
        "Free Role": "Serbest Oyuncu",
        "Second Striker": "İkinci Forvet",
        "Deep-Lying Forward": "Yardımcı Forvet",
        "Centre Forward": "Merkez Forvet",
        "Target Forward": "Pivot Santrafor",
        "Poacher": "Fırsatçı Golcü",
        "Channel Forward": "İç Forvet",
        "False Nine": "Sahte 9",
    },
    OOP: {
        "Goalkeeper": "Kaleci",
        "Sweeper Keeper": "Libero Kaleci",
        "Line-Holding Keeper": "Çizgi Kalecisi",
        "Centre-Back": "Stoper",
        "Stopping Centre-Back": "Kesici Stoper",
        "Covering Centre-Back": "Alan Savunan Stoper",
        "Wide Centre-Back": "Kenar Stoper",
        "Stopping Wide Centre-Back": "Dar Alanda Oynayan Stoper",
        "Covering Wide Centre-Back": "Geniş Alanda Oynayan Stoper",
        "Full-Back": "Standart Bek",
        "Pressing Full-Back": "Presçi Bek",
        "Holding Full-Back": "Alan Savunan Bek",
        "Wing-Back": "Kanat Bek",
        "Pressing Wing-Back": "Presçi Kanat Bek",
        "Holding Wing-Back": "Alan Savunan Kanat Bek",
        "Defensive Midfielder": "Defansif Orta Saha",
        "Dropping Defensive Midfielder": "İçeri Sarkan Defansif Orta Saha",
        "Pressing Defensive Midfielder": "Presçi Defansif Orta Saha",
        "Screening Defensive Midfielder": "Karşılayıcı Defansif Orta Saha",
        "Wide-Covering Defensive Midfielder": "Geniş Alanda Oynayan Defansif Orta Saha",
        "Central Midfielder": "Merkez Orta Saha",
        "Pressing Central Midfielder": "Presçi Merkez Orta Saha",
        "Screening Central Midfielder": "Markajcı Merkez Orta Saha",
        "Wide-Covering Central Midfielder": "Geniş Bölgede Oynayan Merkez Orta Saha",
        "Wide Midfielder": "Çalışkan Kanat Oyuncusu",
        "Tracking Wide Midfielder": "Çalışkan Dış Orta Saha",
        "Wide Outlet Midfielder": "Pres Kırıcı Dış Orta Saha",
        "Winger": "Kanat Oyuncusu",
        "Tracking Winger": "Takipçi Kanat",
        "Inverting Outlet Winger": "İç Koridorda Bekleyen Kanat",
        "Wide Outlet Winger": "Hareketli Kanat Oyuncusu",
        "Attacking Midfielder": "Ofansif Orta Saha",
        "Tracking Attacking Midfielder": "Takipçi Ofansif Orta Saha",
        "Central Outlet Attacking Midfielder": "Pres Kırıcı Merkez Ofansif Orta Saha",
        "Splitting Outlet Attacking Midfielder": "Hareketli Ofansif Orta Saha",
        "Centre Forward": "Merkez Forvet",
        "Tracking Centre Forward": "Takipçi Forvet",
        "Central Outlet Centre Forward": "Bağlantı Oyuncusu",
        "Splitting Outlet Centre Forward": "Hareketli Forvet",
    },
}


# Oyundaki rol ekranının "Önemli Özellikler" listesi: (faz, rol) -> özellikler. Yalnızca ekranı görülen roller yazılır.
GAME_KEYS: dict[tuple[str, str], tuple[str, ...]] = {
    (OOP, "Wide Midfielder"): ("decisions", "teamwork", "work_rate", "acceleration"),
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
        ("Wide Centre-Back", BOTH, "pace passing positioning"),
        ("Overlapping Centre-Back", (IP,), "pace stamina crossing"),
        ("Stopping Centre-Back", (OOP,), "tackling strength decisions"),
        ("Covering Centre-Back", (OOP,), "pace positioning decisions"),
        # Listede bu ikisinin özellikleri yok; merkezdeki eşlerine hız eklendi, bu projenin varsayımıdır.
        ("Stopping Wide Centre-Back", (OOP,), "tackling pace strength"),
        ("Covering Wide Centre-Back", (OOP,), "pace positioning marking"),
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
        ("Box-to-Box Midfielder", (IP,), "stamina work_rate off_the_ball"),
        ("Box-to-Box Playmaker", (IP,), "passing stamina vision"),
        ("Half-Back", (IP,), "positioning passing decisions"),
        ("Dropping Defensive Midfielder", (OOP,), "positioning marking tackling"),
        ("Screening Defensive Midfielder", (OOP,), "positioning decisions marking"),
        ("Pressing Defensive Midfielder", (OOP,), "work_rate tackling stamina"),
        ("Wide-Covering Defensive Midfielder", (OOP,), "stamina work_rate positioning"),
    ],
    "MC": [
        ("Central Midfielder", BOTH, "passing decisions work_rate"),
        ("Midfield Playmaker", (IP,), "passing vision first_touch"),
        ("Wide Central Midfielder", (IP,), "passing decisions first_touch"),
        ("Channel Midfielder", (IP,), "off_the_ball dribbling pace"),
        ("Pressing Central Midfielder", (OOP,), "work_rate stamina tackling"),
        ("Screening Central Midfielder", (OOP,), "positioning decisions marking"),
        ("Wide-Covering Central Midfielder", (OOP,), "stamina work_rate positioning"),
    ],
    "WM": [
        ("Wide Midfielder", BOTH, "work_rate crossing stamina"),
        ("Tracking Wide Midfielder", (OOP,), "work_rate stamina marking"),
        ("Wide Outlet Midfielder", (OOP,), "pace off_the_ball first_touch"),
    ],
    "AM": [
        ("Attacking Midfielder", BOTH, "passing off_the_ball first_touch"),
        ("Advanced Playmaker", (IP,), "vision passing first_touch"),
        ("Free Role", (IP,), "vision dribbling off_the_ball"),
        ("Second Striker", (IP,), "off_the_ball finishing first_touch"),
        ("Tracking Attacking Midfielder", (OOP,), "work_rate stamina marking"),
        ("Central Outlet Attacking Midfielder", (OOP,), "off_the_ball first_touch pace"),
        ("Splitting Outlet Attacking Midfielder", (OOP,), "off_the_ball pace first_touch"),
    ],
    "W": [
        ("Winger", BOTH, "crossing dribbling pace", "same"),
        ("Inside Winger", (IP,), "dribbling passing off_the_ball", "opposite"),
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
        ("Tracking Centre Forward", (OOP,), "work_rate stamina marking"),
        ("Central Outlet Centre Forward", (OOP,), "off_the_ball strength first_touch"),
        ("Splitting Outlet Centre Forward", (OOP,), "pace off_the_ball finishing"),
    ],
}
# Topa sahipken birden çok mevkide seçilebilen roller: grup -> kendi listesine eklenenler. Kaynak oyun ekranı; oyun
# listesinde birlikte verilen bek / kanat bek ve OS / OOS kanat rollerini mevkilere ayırmak için https://assman.ai/guides/fm-roles-explained.
_SHARED: dict[str, tuple[str, ...]] = {
    "FB": ("Wing-Back", "Inside Wing-Back", "Playmaking Wing-Back"),
    "MC": ("Attacking Midfielder", "Advanced Playmaker"),
    "AM": ("Channel Midfielder",),
    "WM": ("Winger", "Inside Winger", "Wide Playmaker"),
}
ROLES: dict[str, Role] = {
    name: Role(name, (group, *(g for g, names in _SHARED.items() if name in names)), phases, tuple(key.split()), *extra)
    for group, rows in _ROLE_ROWS.items()
    for name, phases, key, *extra in rows
}


def roles_for(position: str, phase: str) -> list[str]:
    """Bir mevkide o fazda seçilebilen roller."""
    group = ROLE_GROUP[position]
    return [
        r.name for r in ROLES.values()
        if phase in r.phases and group in (r.groups if phase == IP else r.groups[:1])
    ]


@dataclass(frozen=True)
class Slot:
    position: str
    x: float  # 0 sol çizgi, 100 sağ çizgi (hücum yönü yukarı)
    y: float  # 0 kendi kalemiz, 100 rakip kale


@dataclass(frozen=True)
class Formation:
    """Oyunun "Dizilişi Seç" ekranındaki hazır dizilişlerden biri. Topa sahipken ve top rakipteyken ayrı seçilir."""

    key: str
    name: str
    english: str
    summary: str
    slots: tuple[Slot, ...] = field(repr=False)

    def count(self, *positions: str) -> int:
        return sum(s.position in positions for s in self.slots)


# Mevki hattı -> sahadaki yükseklik; aynı mevkiden birden çok oyuncu varsa soldan sağa x değerleri.
_HEIGHT = {"GK": 6, "DC": 22, "DL": 29, "DR": 29, "WBL": 36, "WBR": 36, "DM": 41, "MC": 54, "ML": 63, "MR": 63,
           "AMC": 69, "AML": 71, "AMR": 71, "ST": 87}
_SPREAD = {1: (50,), 2: (35, 65), 3: (25, 50, 75)}


def _formation(key: str, name: str, english: str, summary: str, positions: str, wide_pair: bool = False) -> Formation:
    order = positions.split()
    slots = []
    for i, position in enumerate(order):
        if position[-1] in "LR":
            x = 11 if position[-1] == "L" else 89
        else:
            spread = _SPREAD[order.count(position)]
            if position == "AMC" and len(spread) == 2:
                spread = (23, 77) if wide_pair else (31, 69)
            x = spread[order[:i].count(position)]
        crowded = position == "AMC" and order.count("AMC") == 2 and "AML" in order  # dört kişilik hatta etiketler sığsın
        slots.append(Slot(position, x, _HEIGHT[position] - 10 * crowded))
    return Formation(key, name, english, summary, tuple(slots))


# FM27'nin hazır dizilişleri: adlar ve mevkiler oyunun Türkçe "Hepsi" sekmelerinden.
_FOUR, _FIVE = "GK DL DC DC DR", "GK WBL DC DC DC WBR"
FORMATIONS: tuple[Formation, ...] = (
    _formation("424", "4-2-4 DOS Geniş", "4-2-4 DM Wide",
               "iki defansif orta sahanın önünde iki kanat ve iki forvet", f"{_FOUR} DM DM AML AMR ST ST"),
    _formation("433", "4-3-3 DOS Geniş", "4-3-3 DM Wide",
               "bir defansif ve iki merkez orta sahanın önünde iki kanat ve tek forvet", f"{_FOUR} DM MC MC AML AMR ST"),
    _formation("4231", "4-2-3-1 DOS Geniş", "4-2-3-1 DM Wide",
               "iki defansif orta sahanın önünde üç ofansif oyuncu ve tek forvet", f"{_FOUR} DM DM AML AMC AMR ST"),
    _formation("4222", "4-2-2-2 DOS Geniş", "4-2-2-2 DM Wide",
               "iki defansif orta saha, iki kenar orta saha ve çift forvet", f"{_FOUR} DM DM ML MR ST ST"),
    _formation("4411", "4-4-1-1 2 DOS", "4-4-1-1 2 DM",
               "iki defansif ve iki kenar orta sahanın önünde bir ofansif orta saha ve tek forvet",
               f"{_FOUR} DM DM ML MR AMC ST"),
    _formation("5122", "5-1-2-2 DOS KB", "5-1-2-2 DM WB",
               "üç stoper, iki kanat bek, üçlü merkez ve çift forvet", f"{_FIVE} DM MC MC ST ST"),
    _formation("4141", "4-1-4-1 DOS", "4-1-4-1 DM",
               "bir defansif orta sahanın önünde dörtlü orta saha ve tek forvet", f"{_FOUR} DM ML MC MC MR ST"),
    _formation("343", "3-4-3 DOS Geniş", "3-4-3 DM Wide",
               "üç stoper, iki kanat bek, iki defansif orta saha, iki kanat ve tek forvet", f"{_FIVE} DM DM AML AMR ST"),
    _formation("343n", "3-4-3 DOS Dar", "3-4-3 DM Narrow",
               "üç stoper, iki kanat bek, iki defansif orta saha, iki ofansif orta saha ve tek forvet",
               f"{_FIVE} DM DM AMC AMC ST"),
    _formation("5212", "5-2-1-2 DOS KB", "5-2-1-2 DM WB",
               "üç stoper, iki kanat bek, iki defansif orta saha, bir ofansif orta saha ve çift forvet",
               f"{_FIVE} DM DM AMC ST ST"),
    _formation("442d", "4-4-2 Baklava Dar", "4-4-2 Diamond Narrow",
               "merkezde baklava biçiminde dört oyuncu ve çift forvet", f"{_FOUR} DM MC MC AMC ST ST"),
    _formation("4321", "4-3-2-1 DOS Dar", "4-3-2-1 DM Narrow",
               "üçlü merkezin önünde iki ofansif orta saha ve tek forvet", f"{_FOUR} DM MC MC AMC AMC ST", wide_pair=True),
    _formation("4222n", "4-2-2-2 OOS Dar", "4-2-2-2 AM Narrow",
               "iki defansif orta saha, içeride oynayan iki ofansif orta saha ve çift forvet",
               f"{_FOUR} DM DM AMC AMC ST ST", wide_pair=True),
    _formation("3241", "3-2-4-1", "3-2-4-1",
               "üç stoper, iki defansif orta saha, dört ofansif oyuncu ve tek forvet",
               "GK DC DC DC DM DM AML AMC AMC AMR ST"),
)
BY_KEY: dict[str, Formation] = {f.key: f for f in FORMATIONS}
IP_FORMATIONS = ("3241", "4222n", "4231", "433", "442d", "424", "4222", "4321", "5212", "343n", "343", "5122")
OOP_FORMATIONS = ("4222", "4411", "4141", "442d", "4321", "433", "5212", "343n", "343", "5122")


@dataclass(frozen=True)
class PlayStyle:
    """Oyunun "Bir Oyun Sistemi Seç" ekranındaki sistemlerden biri."""

    name: str
    english: str
    summary: str
    approach: str  # Plan B'nin farklı bir yaklaşım getirmesi için
    mentality: int  # oyundaki varsayılan zihniyet: 0 Çok Savunmacı ... 6 Yüklen
    needs: dict[str, float]  # sistemin dayandığı takım metrikleri ve önem katsayıları
    ip: tuple[str, ...]  # topa sahipken dizilişleri, ilki oyunun varsayılanı
    oop: tuple[str, ...]  # top rakipteyken dizilişleri, ilki oyunun varsayılanı
    base: dict[str, str]  # talimat şablonu; anahtarlar data/team_instructions.json içindeki kimlikler
    core: frozenset[str]  # sistemi o sistem yapan talimatlar; kadro verisi bunları değiştirmez


def _style(name: str, english: str, summary: str, approach: str, mentality: int, needs: dict[str, float],
           ip: str, oop: str, base: str, core: str) -> PlayStyle:
    return PlayStyle(name, english, summary, approach, mentality, needs, tuple(ip.split()), tuple(oop.split()),
                     dict(item.split("=") for item in base.split()), frozenset(core.split()))


# Adlar ve açıklamalar oyundaki ekrandan. Varsayılan zihniyet ve talimatlar https://allthings.how/fm27-how-tactics-work/
# sayfasındaki FM27 değerleridir; orada geçmeyenler ve `needs` bu projenin varsayımıdır. Dizilişlerde ilk üçü oyunun
# o sistem için "Önerilen" sekmesidir; sonrakiler "Hepsi" sekmesinde olup sistemle uyuşanlardır.
SUGGESTED = 3
SHORT_PASSING = ("much_shorter", "shorter")
PLAY_STYLES: tuple[PlayStyle, ...] = (
    _style("Topa Sahip Ol", "Control Possession", "Maçın kontrolünü eline alan, sabırlı hücum anlayışı.", "Pas", 4,
           {"technique": 3, "mentality": 2, "defending": 1}, "433 4231 343 3241 4321", "433 4222 4141 343n",
           "passing_directness=shorter tempo=lower build_up_strategy=play_through_press "
           "patience=work_ball_into_box attacking_transition=hold_shape defensive_transition=counter_press "
           "gk_distribution=centre_backs goal_kicks=short line_of_engagement=mid_block defensive_line=higher",
           "passing_directness tempo build_up_strategy"),
    _style("Gegenpress", "Gegenpress", "Yoğun ve agresif presle topu geri kazanıp hızlı ve baskın hücuma çıkan sistem.",
           "Baskı", 3, {"work": 3, "pace": 2, "mentality": 1}, "433 4231 424 4222n 442d", "433 4222 4141 4411 442d",
           "tempo=much_higher attacking_width=narrower build_up_strategy=play_through_press "
           "defensive_transition=counter_press attacking_transition=counter_attack gk_distribution=centre_backs "
           "goal_kicks=short line_of_engagement=high_press defensive_line=higher trigger_press=more_often "
           "defensive_line_behaviour=step_up_more",
           "tempo defensive_transition attacking_transition line_of_engagement trigger_press"),
    _style("Tiki-Taka", "Tiki-Taka", "Rakibe top göstermeyen, karmaşık pas bağlantılarına dayanan sistem.", "Pas", 4,
           {"technique": 3, "creativity": 2, "mentality": 1}, "433 4231 343 3241 4321", "433 4222 4141 343n",
           "passing_directness=much_shorter build_up_strategy=play_through_press patience=work_ball_into_box "
           "crossing_style=low_crosses pass_reception=pass_to_feet gk_distribution=centre_backs goal_kicks=short "
           "gk_distribution_speed=distribute_quickly defensive_transition=counter_press "
           "line_of_engagement=high_press defensive_line=higher",
           "passing_directness build_up_strategy patience crossing_style pass_reception"),
    _style("Dikey Tiki-Taka", "Vertical Tiki-Taka", "Topa sahip olmayı hedefleyen, dar alanda hücum eden sistem.", "Pas",
           3, {"technique": 3, "creativity": 1, "work": 1, "finishing": 1}, "433 442d 4231 4321 4222n", "433 4222 4141 442d",
           "passing_directness=shorter attacking_width=narrower build_up_strategy=play_through_press "
           "patience=work_ball_into_box progress_through=middle pass_reception=pass_to_feet "
           "defensive_transition=counter_press gk_distribution=centre_backs goal_kicks=short "
           "line_of_engagement=mid_block defensive_line=standard",
           "passing_directness attacking_width build_up_strategy patience progress_through pass_reception"),
    _style("Kanat Oyunu", "Wing Play", "Oyuncuları geniş alana yayıp ceza sahasına bol orta açan sistem.", "Kanat", 3,
           {"creativity": 3, "aerial": 2, "pace": 2}, "424 433 4231", "4222 4411 5122 4141",
           "passing_directness=more_direct tempo=higher attacking_width=much_wider patience=hit_early_crosses "
           "progress_through=both_flanks gk_distribution=full_backs goal_kicks=mixed "
           "line_of_engagement=mid_block",
           "passing_directness attacking_width patience progress_through"),
    _style("Uzun Top", "Route One", "Topu bir an önce hücum bölgesine gönderip rakibin presiyle uğraşmayan sistem.",
           "Direkt", 3, {"aerial": 3, "finishing": 2, "defending": 1},
           "424 433 5122 4222", "4222 4411 5122",
           "passing_directness=much_more_direct build_up_strategy=bypass_press patience=hit_early_crosses "
           "play_for_set_pieces=play_for_set_pieces creative_freedom=more_disciplined "
           "gk_distribution=target_forward goal_kicks=long defensive_transition=regroup "
           "line_of_engagement=mid_block",
           "passing_directness build_up_strategy patience play_for_set_pieces creative_freedom gk_distribution "
           "goal_kicks"),
    _style("Akıcı Kontra Atak", "Fluid Counter-Attack", "Rakibin baskısına direnip akıcı ve yaratıcı kontrataklara çıkan "
           "sistem.", "Kontra", 2, {"pace": 3, "creativity": 2, "technique": 1},
           "433 4231 343n 4321", "433 4222 4141 343n 4411",
           "passing_directness=shorter tempo=higher pass_reception=pass_into_space "
           "attacking_transition=counter_attack gk_distribution=centre_backs goal_kicks=short "
           "gk_distribution_speed=distribute_quickly creative_freedom=more_expressive "
           "line_of_engagement=mid_block defensive_line=lower",
           "tempo pass_reception attacking_transition defensive_line"),
    _style("Hızlı Kontra Atak", "Direct Counter-Attack", "Rakibin baskısına direnip direkt, dikine ve organize "
           "kontrataklara çıkan sistem.", "Kontra", 2, {"pace": 3, "finishing": 2, "work": 1},
           "4222 433 343 5122", "4222 4411 5122 5212",
           "passing_directness=more_direct tempo=higher pass_reception=pass_into_space "
           "build_up_strategy=bypass_press attacking_transition=counter_attack gk_distribution=full_backs "
           "goal_kicks=mixed gk_distribution_speed=distribute_quickly defensive_transition=regroup "
           "line_of_engagement=mid_block",
           "passing_directness tempo pass_reception build_up_strategy attacking_transition"),
    _style("Catenaccio", "Catenaccio", "Rakibin hücumdaki etkinliğini kısıtlayan, merkezde 3 savunmacıyla oynanan sistem.",
           "Savunma", 1, {"defending": 3, "mentality": 2, "aerial": 1}, "343 5212 343n 5122", "343 343n 433 5212 5122",
           "passing_directness=more_direct tempo=lower build_up_strategy=bypass_press "
           "play_for_set_pieces=play_for_set_pieces creative_freedom=more_disciplined gk_distribution=full_backs "
           "goal_kicks=mixed gk_distribution_speed=slow_pace_down defensive_transition=regroup "
           "line_of_engagement=low_block defensive_line=lower trigger_press=less_often "
           "defensive_line_behaviour=drop_off_more",
           "passing_directness tempo build_up_strategy play_for_set_pieces creative_freedom line_of_engagement "
           "defensive_line trigger_press"),
    _style("Kaleye Otobüs Çek", "Park the Bus", "Rakibin hücumdaki etkinliğini derinde ve organize savunmayla kısıtlayan "
           "sistem.", "Savunma", 1, {"defending": 3, "goalkeeping": 2, "aerial": 1}, "4222 343 433", "4222 4411 5122",
           "passing_directness=more_direct pass_reception=pass_into_space build_up_strategy=bypass_press "
           "patience=hit_early_crosses play_for_set_pieces=play_for_set_pieces gk_distribution=target_forward "
           "goal_kicks=long defensive_transition=regroup line_of_engagement=low_block defensive_line=lower "
           "trigger_press=less_often defensive_line_behaviour=drop_off_more",
           "passing_directness pass_reception build_up_strategy play_for_set_pieces line_of_engagement "
           "defensive_line trigger_press"),
)


# --- Rol seçenekleri ----------------------------------------------------------------
def role_menus(formation: Formation, phase: str, system: PlayStyle) -> tuple[tuple[str, ...], ...]:
    """Dizilişin her yerinde denenecek roller. Yan yana oynayan ikililerden biri tutar, diğeri çıkar; pres, derin
    savunma ve kontra rolleri yalnızca sistemin talimatları bunu istiyorsa listeye girer."""
    base = system.base
    menus = (_ip_menus if phase == IP else _oop_menus)(formation, base)
    seen: dict[str, int] = {}
    result = []
    for slot in formation.slots:
        options = menus[slot.position]
        result.append(tuple(options[seen.get(slot.position, 0) % len(options)].split(", ")))
        seen[slot.position] = seen.get(slot.position, 0) + 1
    return tuple(result)


def _ip_menus(formation: Formation, base: dict[str, str]) -> dict[str, tuple[str, ...]]:
    direct, short = base.get("build_up_strategy") == "bypass_press", base.get("passing_directness") in SHORT_PASSING
    full_back = "Full-Back" if base.get("defensive_line") == "lower" else "Full-Back, Wing-Back"
    centre_back = "Centre-Back, " + ("No-Nonsense Centre-Back" if direct else "Ball-Playing Centre-Back")
    wide_back = "Centre-Back, Wide Centre-Back"
    hugging = base.get("attacking_width") == "much_wider"
    wing = "Winger, Wide Forward" + ("" if hugging else ", Inside Forward, Inside Winger, Wide Playmaker")
    side_midfield = "Wide Midfielder, Winger" + ("" if hugging else ", Inside Winger, Wide Playmaker")
    half_back = ", Half-Back" if formation.count("DC") == 2 else ""
    reference = "Deep-Lying Forward" + (", False Nine" if short else ", Target Forward")
    runner = "Centre Forward, Poacher, Channel Forward"
    return {
        "GK": ("Goalkeeper, " + ("No-Nonsense Goalkeeper" if direct else "Ball-Playing Goalkeeper"),),
        "DC": (centre_back, centre_back + (", Advanced Centre-Back" if short else "")) if formation.count("DC") == 2 else (wide_back, centre_back, f"{wide_back}, Overlapping Centre-Back"),
        "DL": (full_back + (", Inside Full-Back, Inside Wing-Back, Playmaking Wing-Back" if short else ""),), "DR": (full_back,),
        "WBL": ("Wing-Back, Inside Wing-Back, Playmaking Wing-Back" if short else "Wing-Back, Advanced Wing-Back",),
        "WBR": ("Wing-Back, Advanced Wing-Back",),
        "DM": (f"Defensive Midfielder, Deep-Lying Playmaker{half_back}",) if formation.count("DM") == 1
              else (f"Defensive Midfielder{half_back}",
                    "Deep-Lying Playmaker, Defensive Midfielder, Box-to-Box Midfielder, Box-to-Box Playmaker"),
        "MC": ("Central Midfielder, Channel Midfielder" + ("" if formation.count("AML", "ML") else ", Wide Central Midfielder"),
               "Midfield Playmaker, Advanced Playmaker, Attacking Midfielder, Central Midfielder"),
        "ML": (side_midfield,), "MR": (side_midfield,),
        "AML": (wing,), "AMR": (wing,),
        "AMC": ("Attacking Midfielder, Advanced Playmaker, Free Role, Second Striker",) if formation.count("AMC") == 1
               else ("Attacking Midfielder, Second Striker, Channel Midfielder", "Advanced Playmaker, Free Role"),
        "ST": (f"{runner}, {reference}",) if formation.count("ST") == 1
              else (reference, runner),
    }


def _oop_menus(formation: Formation, base: dict[str, str]) -> dict[str, tuple[str, ...]]:
    press, deep = base.get("defensive_transition") == "counter_press", base.get("defensive_line") == "lower"
    counter = base.get("attacking_transition") == "counter_attack" or deep
    stop, cover = "Centre-Back, Stopping Centre-Back", "Centre-Back, Covering Centre-Back"
    outer = "Centre-Back, Wide Centre-Back, " + ("Covering" if deep else "Stopping") + " Wide Centre-Back"
    side = "Pressing" if press else "Holding"
    lone_striker = "Centre Forward, " + ("Tracking Centre Forward" if press or not counter else "Central Outlet Centre Forward")
    return {
        "GK": ("Goalkeeper, " + ("Line-Holding Keeper" if deep else "Sweeper Keeper"),),
        "DC": (stop, cover) if formation.count("DC") == 2 else (outer, cover, outer),
        "DL": (f"Full-Back, {side} Full-Back",), "DR": (f"Full-Back, {side} Full-Back",),
        "WBL": (f"Wing-Back, {side} Wing-Back",), "WBR": (f"Wing-Back, {side} Wing-Back",),
        "DM": ("Defensive Midfielder, Screening Defensive Midfielder" + (", Dropping Defensive Midfielder" if deep else ""),
               "Defensive Midfielder, " + ("Pressing" if press else "Wide-Covering") + " Defensive Midfielder"),
        "MC": ("Central Midfielder, " + ("Pressing" if press else "Screening") + " Central Midfielder",
               "Central Midfielder, Wide-Covering Central Midfielder"),
        "ML": ("Wide Midfielder, " + ("Wide Outlet Midfielder" if counter else "Tracking Wide Midfielder"),),
        "MR": ("Wide Midfielder, Tracking Wide Midfielder",),
        "AML": ("Winger, " + ("Wide Outlet Winger, Inverting Outlet Winger" if counter else "Tracking Winger"),),
        "AMR": ("Winger, Tracking Winger",),
        "AMC": ("Attacking Midfielder, " + ("Central Outlet Attacking Midfielder" if counter and not press
                                            else "Tracking Attacking Midfielder"),
                "Attacking Midfielder, Splitting Outlet Attacking Midfielder"),
        "ST": (lone_striker,) if formation.count("ST") == 1
              else ("Centre Forward, Tracking Centre Forward",
                    "Centre Forward, Splitting Outlet Centre Forward, Central Outlet Centre Forward"),
    }
