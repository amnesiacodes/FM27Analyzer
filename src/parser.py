"""FM kadro dışa aktarımını (HTML veya FM'in metin/RTF tablosu) DataFrame'e çevirir.

Sütunlar İngilizce ya da Türkçe olabilir. Okunamayan özellikler 0 olur; analiz
motoru 0'ı "bilinmiyor" sayar (FM'de özellikler 1-20 arasındadır).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

# --- Sütun eşleme sözlüğü: kanonik ad -> başlıkta görülebilecek yazımlar -------------
TECHNICAL = {
    "corners": ["Corners", "Cor", "Korner", "Kornerler"],
    "crossing": ["Crossing", "Cro", "Orta Yapma", "Orta Açma"],
    "dribbling": ["Dribbling", "Dri", "Top Sürme", "Dripling"],
    "finishing": ["Finishing", "Fin", "Bitiricilik"],
    "first_touch": ["First Touch", "Fir", "İlk Kontrol"],
    "free_kicks": ["Free Kick Taking", "Free Kicks", "Fre", "Serbest Vuruş", "Frikik", "Serbest Vuruş Kullanma"],
    "heading": ["Heading", "Hea", "Kafa Vuruşu", "Kafa"],
    "long_shots": ["Long Shots", "Lon", "Uzaktan Şut", "Uzaktan Şutlar"],
    "long_throws": ["Long Throws", "L Th", "Uzun Taç", "Uzun Taçlar"],
    "marking": ["Marking", "Mar", "Markaj"],
    "passing": ["Passing", "Pas"],
    "penalties": ["Penalty Taking", "Penalties", "Pen", "Penaltı", "Penaltı Kullanma"],
    "tackling": ["Tackling", "Tck", "Top Kapma"],
    "technique": ["Technique", "Tec", "Teknik"],
}
MENTAL = {
    "aggression": ["Aggression", "Agg", "Agresiflik"],
    "anticipation": ["Anticipation", "Ant", "Önsezi"],
    "bravery": ["Bravery", "Bra", "Cesaret"],
    "composure": ["Composure", "Cmp", "Soğukkanlılık"],
    "concentration": ["Concentration", "Cnt", "Konsantrasyon"],
    "decisions": ["Decisions", "Dec", "Karar Verme", "Karar Alma"],
    "determination": ["Determination", "Det", "Kararlılık"],
    "flair": ["Flair", "Fla", "Özel Yetenek"],
    "leadership": ["Leadership", "Ldr", "Liderlik"],
    "off_the_ball": ["Off The Ball", "OtB", "Topsuz Alan"],
    "positioning": ["Positioning", "Pos", "Pozisyon Alma", "Mevki Alma"],
    "teamwork": ["Teamwork", "Tea", "Takım Oyunu", "İşbirliği"],
    "vision": ["Vision", "Vis", "Vizyon", "Yaratıcılık"],
    "work_rate": ["Work Rate", "Wor", "Çalışkanlık"],
}
PHYSICAL = {
    "acceleration": ["Acceleration", "Acc", "Hızlanma"],
    "agility": ["Agility", "Agi", "Çeviklik"],
    "balance": ["Balance", "Bal", "Denge"],
    "jumping": ["Jumping Reach", "Jumping", "Jum", "Zıplama", "Hava Topu Erişimi"],
    "natural_fitness": ["Natural Fitness", "Nat", "Doğal Form", "Doğal Zindelik", "Vücut Zindeliği"],
    "pace": ["Pace", "Pac", "Hız"],
    "stamina": ["Stamina", "Sta", "Dayanıklılık"],
    "strength": ["Strength", "Str", "Güç"],
}
GOALKEEPING = {
    "aerial_reach": ["Aerial Reach", "Aerial Ability", "Aer", "Hava Hakimiyeti", "Hava Üstünlüğü", "Hava Topları"],
    "command_of_area": ["Command Of Area", "Cmd", "Bölge Hakimiyeti"],
    "communication": ["Communication", "Com", "İletişim"],
    "eccentricity": ["Eccentricity", "Ecc", "Eksantriklik"],
    "handling": ["Handling", "Han", "Elle Kontrol"],
    "kicking": ["Kicking", "Kic", "Ayakla Vuruş", "Degaj"],
    "one_on_ones": ["One On Ones", "1v1", "Bire Bir"],
    "punching": ["Punching (Tendency)", "Punching", "Pun", "Yumruklama"],
    "reflexes": ["Reflexes", "Ref", "Refleks", "Refleksler"],
    "rushing_out": ["Rushing Out (Tendency)", "Rushing Out", "TRO", "Ani Çıkış", "Ani Çıkış Eğilimi"],
    "throwing": ["Throwing", "Thr", "Elle Oyun Kurma", "Elle Atış", "Elle Oyun Başlatma"],
}
META = {
    "name": ["Name", "Player", "İsim", "Ad", "Adı", "Oyuncu"],
    "age": ["Age", "Yaş"],
    "position": ["Position", "Positions", "Pos", "Mevki", "Mevkii", "Mevkiler", "Pozisyon"],
    "main_position": ["Best Pos", "Best Position", "En İyi Mev", "En İyi Mevki"],
    "ability": ["Ability", "Yetenek"],
    "wage": ["Wage", "Wages", "Salary", "Maaş"],
    "value": ["Value", "Transfer Value", "Değer", "Piyasa Değeri", "Transfer Değeri"],
    "status": ["Playing Time", "Agreed Playing Time", "Forma Süresi"],
    "foot": ["Preferred Foot", "Foot", "Tercih Edilen Ayak", "Kullandığı Ayak", "Ayak"],
}
ATTRIBUTE_GROUPS = {"Teknik": TECHNICAL, "Zihinsel": MENTAL, "Fiziksel": PHYSICAL, "Kalecilik": GOALKEEPING}
ATTRIBUTES: list[str] = [a for group in ATTRIBUTE_GROUPS.values() for a in group]
# Oyundaki Türkçe adları: çoğunda yazımların sonuncusu, geri kalanı FM27 oyuncu profilinden.
ATTRIBUTE_LABELS = {key: names[-1] for group in ATTRIBUTE_GROUPS.values() for key, names in group.items()} | {
    "corners": "Korner", "crossing": "Orta Yapma", "heading": "Kafa Vuruşu", "long_shots": "Uzaktan Şut", "long_throws": "Uzun Taç",
    "positioning": "Pozisyon Alma", "teamwork": "Takım Oyunu", "vision": "Vizyon",
}
MIN_ATTRIBUTES = 15

_NUMBER = re.compile(r"^\d{1,2}(?:[.,]\d+)?$")
_RANGE = re.compile(r"^(\d{1,2})\s*[-–]\s*(\d{1,2})$")
_BLANK = {"", "-", "–", "—", "n/a", "nan"}


class SquadParseError(ValueError):
    """Dosya bir FM kadro tablosu olarak okunamadığında fırlatılır."""


@dataclass
class ParsedSquad:
    df: pd.DataFrame
    missing_attributes: list[str] = field(default_factory=list)
    unknown_headers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class MissingAttributesError(SquadParseError):
    """Oyuncular okundu ama puan verecek kadar özellik sütunu yok. `squad` okunanları taşır."""

    def __init__(self, message: str, squad: ParsedSquad):
        super().__init__(message)
        self.squad = squad


def fold(text: str) -> str:
    """Büyük/küçük harf, aksan, boşluk ve noktalama farklarını yok sayan anahtar."""
    text = text.replace("ı", "i").replace("İ", "i").lower()
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if c.isalnum())


_ATTR_ALIASES = {fold(a): key for g in ATTRIBUTE_GROUPS.values() for key, names in g.items() for a in names}
_META_ALIASES = {fold(a): key for key, names in META.items() for a in names}


def to_attribute(value: object) -> int:
    """'14' -> 14, '12-15' -> 14 (gizli özellik aralığının ortası), '-' veya bozuk değer -> 0."""
    text = str(value if value is not None else "").strip()
    if match := _RANGE.match(text):
        number = (int(match[1]) + int(match[2])) / 2
    elif _NUMBER.match(text):
        number = float(text.replace(",", "."))
    else:
        return 0
    result = int(number + 0.5)
    return result if 1 <= result <= 20 else 0


# --- Mevki çözümleme ---------------------------------------------------------------
_LINES = {
    "gk": "GK", "kl": "GK", "k": "GK", "kaleci": "GK",
    "sw": "D", "d": "D", "defans": "D",
    "wb": "WB", "kb": "WB", "dm": "DM", "dos": "DM",
    "m": "M", "os": "M", "am": "AM", "oos": "AM",
    "st": "ST", "s": "ST", "f": "ST", "fw": "ST", "sf": "ST", "snt": "ST", "fv": "ST",
    "santrafor": "ST", "forvet": "ST",
}
_STAR_STATUS = {fold("Yıldız Oyuncu"), fold("Star Player")}
_WHOLE = {
    "stoper": ["DC"], "sagbek": ["DR"], "solbek": ["DL"],
    "sagkanatbek": ["WBR"], "solkanatbek": ["WBL"],
    "defansifortasaha": ["DM"], "ortasaha": ["MC"], "merkezortasaha": ["MC"],
    "ofansifortasaha": ["AMC"], "sagkanat": ["AMR"], "solkanat": ["AML"],
}
_SIDE = re.compile(r"sağ|sag|sğ|sg|sol|sl|mrk|merkez|orta|r|l|c|m", re.I)


def _sides(text: str) -> list[str]:
    out = []
    for token in _SIDE.findall(text.replace("İ", "i")):
        t = fold(token)
        out.append("R" if t in {"sag", "sg", "r"} else "L" if t in {"sol", "sl", "l"} else "C")
    return out


def parse_positions(text: str) -> list[str]:
    """'D/WB (R), DM, M (C)' -> ['DR', 'WBR', 'DM', 'MC']."""
    found: list[str] = []
    for part in re.findall(r"[^,(]+(?:\([^)]*\))?", str(text or "")):
        head, _, side_text = part.partition("(")
        if fold(head) in _WHOLE:
            found += _WHOLE[fold(head)]
            continue
        sides = _sides(side_text) or ["C"]
        for token in head.split("/"):
            line = _LINES.get(fold(token))
            if line in {"GK", "DM", "ST"}:
                found.append(line)
            elif line == "WB":
                found += [f"WB{s}" for s in sides if s != "C"]
            elif line:
                found += [f"{line}{s}" for s in sides]
    return list(dict.fromkeys(found))


def _parse_foot(text: str) -> str:
    key = fold(str(text or ""))
    if key.startswith(("either", "both", "heriki", "cift")):
        return "B"
    if key.startswith(("left", "sol")):
        return "L"
    return "R" if key.startswith(("right", "sag")) else ""


_AMOUNT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mn|m|bin|b|k)?(?![a-zğıöşü])", re.I)
_SCALE = {"m": 1e6, "mn": 1e6, "b": 1e3, "bin": 1e3, "k": 1e3}


def parse_amount(text: str) -> float:
    """'£1,5B aylık' -> 1500, '£20M - £30M' -> 25 milyon, '4.0-5.0' -> 4.5; okunamazsa 0. Türkçe oyunda B bin demektir."""
    text = re.sub(r"(?<=\d)[.,](?=\d{3}(?!\d))", "", str(text or ""))  # binlik ayırıcı
    found = [float(n.replace(",", ".")) * _SCALE.get(unit.lower(), 1) for n, unit in _AMOUNT.findall(text)[:2]]
    return sum(found) / len(found) if found else 0.0


# --- Dosya okuma -------------------------------------------------------------------
def _decode(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _html_tables(text: str) -> list[list[list[str]]]:
    soup = BeautifulSoup(text, "lxml")
    tables = []
    for table in soup.find_all("table"):
        rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])] for tr in table.find_all("tr")]
        tables.append([r for r in rows if r])
    return tables


def _pipe_table(text: str) -> list[list[str]]:
    """FM'in 'Metin Dosyası' (.rtf) çıktısı: '| İsim | Mevki | ... |' satırları."""
    if text.lstrip().startswith("{\\rtf"):
        text = re.sub(r"\\u(-?\d+)\s?\??", lambda m: chr(int(m[1]) % 65536), text)
        text = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1254", "replace"), text)
        text = re.sub(r"\\(?:par|line)\b\s?", "\n", text)
        text = re.sub(r"\\[a-zA-Z]+-?\d*\s?|[{}]", "", text)
    lines = [ln.strip() for ln in text.splitlines()]
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in lines if ln.startswith("|")]
    return [r for r in rows if not all(set(c) <= {"-", " "} for c in r)]


def _looks_numeric(values: list[str]) -> bool:
    filled = [v for v in values if v.strip().lower() not in _BLANK]
    hits = sum(bool(_NUMBER.match(v) or _RANGE.match(v)) for v in filled)
    return hits >= 0.6 * len(filled)


def _map_columns(header: list[str], rows: list[list[str]]) -> tuple[dict[str, int], list[str]]:
    """Başlıkları eşler. 'Pos' ve 'Nat' iki anlama geldiği için sütun içeriğine de bakar."""
    mapping: dict[str, int] = {}
    unknown = []
    for i, title in enumerate(header):
        key = fold(title)
        attr, meta = _ATTR_ALIASES.get(key), _META_ALIASES.get(key)
        if attr and not _looks_numeric([r[i] for r in rows if i < len(r)]):
            attr = None
        target = attr or meta
        if target:
            mapping.setdefault(target, i)
        elif key:
            unknown.append(title)
    return mapping, unknown


def parse_squad(source: bytes | str | Path) -> ParsedSquad:
    """Dosya yolu, ham bayt ya da metin kabul eder."""
    if isinstance(source, Path):
        source = source.read_bytes()
    text = _decode(source) if isinstance(source, bytes) else source

    tables = _html_tables(text) if "<table" in text.lower() else [_pipe_table(text)]
    best: tuple[dict[str, int], list[str], list[list[str]]] | None = None
    for table in tables:
        if len(table) < 2:
            continue
        mapping, unknown = _map_columns(table[0], table[1:])
        if best is None or len(mapping) > len(best[0]):
            best = (mapping, unknown, table[1:])
    if best is None:
        raise SquadParseError("Dosyada kadro tablosu bulunamadı. FM'den HTML olarak dışa aktardığın dosyayı yükle.")

    mapping, unknown, rows = best
    for column, label in (("name", "İsim"), ("position", "Mevki")):
        if column not in mapping:
            raise SquadParseError(f"'{label}' sütunu bulunamadı. Dışa aktardığın görünüme bu sütunu ekle.")
    missing = [a for a in ATTRIBUTES if a not in mapping]

    def cell(row: list[str], key: str) -> str:
        i = mapping.get(key, -1)
        return row[i] if 0 <= i < len(row) else ""

    records, warnings = [], []
    for row in rows:
        name = cell(row, "name").strip()
        if name.lower() in _BLANK or fold(name) in _META_ALIASES:
            continue
        positions = parse_positions(cell(row, "position"))
        if not positions:
            warnings.append(f"{name}: mevki okunamadı ('{cell(row, 'position')}'), analiz dışı kaldı.")
            continue
        age = re.search(r"\d+", cell(row, "age"))
        records.append(
            {
                "name": name,
                "age": int(age[0]) if age else 0,
                "position": cell(row, "position"),
                "positions": positions,
                "main": [p for p in parse_positions(cell(row, "main_position")) if p in positions],  # sütun yoksa boş
                "foot": _parse_foot(cell(row, "foot")),
                **{key: parse_amount(cell(row, key)) for key in ("ability", "wage", "value")},
                "star_status": fold(cell(row, "status")) in _STAR_STATUS,
                **{a: to_attribute(cell(row, a)) for a in ATTRIBUTES},
            }
        )
    if not records:
        raise SquadParseError("Tabloda okunabilir oyuncu satırı yok.")
    df = pd.DataFrame(records)
    df[["age", *ATTRIBUTES]] = df[["age", *ATTRIBUTES]].astype(int)
    parsed = ParsedSquad(df, missing, unknown, warnings)
    found = len(ATTRIBUTES) - len(missing)
    if found < MIN_ATTRIBUTES:
        raise MissingAttributesError(
            f"{len(df)} oyuncu okundu ama dosyada oyuncu özellikleri yok ya da tanınamadı "
            f"({found} özellik sütunu bulundu, en az {MIN_ATTRIBUTES} gerekiyor). Yanıltıcı olmasın diye taktik üretilmedi.",
            parsed,
        )
    return parsed
