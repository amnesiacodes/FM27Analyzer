"""Kadroya en uygun iki taktiği, ilk 11'i ve takım talimatlarını üretir."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import cache

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from .analyzer import (
    DEPTH_GROUPS, METRICS, WEAK_ZONE_MARGIN, TeamProfile, find_stars, foot_factor, role_score, star_shares, team_profile,
)
from .instructions_config import SETTINGS, Option, Setting
from .parser import ATTRIBUTE_GROUPS, ATTRIBUTE_LABELS
from .roles_config import (
    BY_KEY, IP, IP_FORMATIONS, OOP, OOP_FORMATIONS, PLAY_STYLES, POSITION_LABELS, ROLES, SHORT_PASSING, SUGGESTED, Formation, PlayStyle, Slot,
    familiarity, ip_share, role_menus,
)

# Toplam uyum = ilk 11 kalitesi + kadronun oyun sistemine uygunluğu + yedek kalitesi
XI_WEIGHT, STYLE_WEIGHT, DEPTH_WEIGHT = 0.70, 0.20, 0.10
# Takımın sisteme uygun yönleri ortalamasının üstündeyse sistem puanı ilk 11 puanının üstüne çıkar.
STYLE_GAIN = 4.0
# Oyunun sistem için önerdiği dizilişlere, aday dizilişler başa başken üstünlük sağlayan küçük pay.
SUGGESTED_BONUS = 0.4
# İki faz arasında bir oyuncunun geçebileceği en uzak mevkinin aşinalık çarpanı.
NEAREST = 0.75
# Top kaybedilince uzağa koşan oyuncu takımı dağınık yakalatır; her yer değişikliği uzaklığına göre puan düşürür.
TRAVEL_COST = 1.0
# Savunma özellikleri takımın gerisinde kalan kadro top rakipteyken arkada daha kalabalık durur, savunması güçlü kadro
# önde daha çok oyuncu bırakır: (oyuncu başına puan, dizilişlerde ortalama, tam etki için gereken metrik farkı).
COVER_GAIN, COVER_TYPICAL, COVER_SCALE = 0.7, 7.8, 5.0
# Plan B için: farklı yaklaşımlı bir taktik en iyi adaya bu kadar yakınsa tercih edilir.
CONTRAST_MARGIN = 2.0
# Kadro derinliği: grup -> (puan kazancı, dizilişlerde ortalama kullanım). İlk 11 seviyesinde fazladan oyuncu varsa
# o mevkiyi ortalamadan çok kullanan diziliş puan alır, az kullanan kaybeder.
DEPTH_RULES = {"forvet": (3.0, 1.5), "kanat": (2.0, 1.0), "10 numara": (2.0, 0.5), "merkez orta saha": (1.5, 2.5)}
DEPTH_LIMIT = 4.0
# İlk 11 seviyesinde en az bu kadar 10 numara (ofansif orta saha) varsa 10 numarasız diziliş elenir.
MANY_TENS = 4
# Yıldızın adı ve değeri: önemi 1 olan oyuncu, ilk 11'e girdiğinde rol puanına bu kadar eklenmiş gibi sayılır (bkz. star_shares).
STAR_GAIN = 8.0
# Kullanıcının kesin oynatmak istediği oyuncu her puan farkına rağmen istenen yere yazılsın diye kullanılan büyük sayı.
_PIN = 1e4


@dataclass(frozen=True)
class Assignment:
    ip_slot: Slot  # topa sahipken yeri
    oop_slot: Slot  # top rakipteyken yeri
    player: str
    ip_role: str
    oop_role: str
    score: float
    natural: bool  # iki yerde de doğal mevkisinde

    def slot(self, phase: str) -> Slot:
        return self.ip_slot if phase == IP else self.oop_slot

    def role(self, phase: str) -> str:
        return self.ip_role if phase == IP else self.oop_role

    @property
    def position_label(self) -> str:
        return POSITION_LABELS[self.ip_slot.position]

    @property
    def oop_label(self) -> str:
        return POSITION_LABELS[self.oop_slot.position]

    @property
    def moves(self) -> bool:
        return self.ip_slot.position != self.oop_slot.position


@dataclass(frozen=True)
class Instruction:
    setting: Setting
    option: Option
    reason: str = ""  # kadro verisi yüzünden şablondan sapıldıysa nedeni

    @property
    def key(self) -> str:
        return self.setting.key

    @property
    def value(self) -> str:
        return self.option.key


@dataclass(frozen=True)
class Mentality:
    value: str
    english: str
    short: str  # tek cümlelik neden
    reason: str


@dataclass(frozen=True)
class WeakSpot:
    position: str
    score: float
    player: str
    reason: str


@dataclass(frozen=True)
class Tactic:
    formation: Formation  # topa sahipken
    formation_short: str  # planda görünen tek cümle; uzun gerekçe Detaylar'da
    formation_reason: str
    oop_formation: Formation  # top rakipteyken
    oop_short: str
    oop_reason: str
    system: PlayStyle
    system_short: str
    system_reason: str
    lineup: list[Assignment]
    bench: list[Assignment]
    score: float
    xi_score: float
    style_score: float
    depth_score: float
    depth_bonus: float  # ilk 11 seviyesindeki oyuncu sayısının dizilişe kattığı puan
    mentality: Mentality
    instructions: list[Instruction]
    rationale: str
    weak_spots: list[WeakSpot]
    star_note: str  # yıldızların bu plandaki yeri; yıldız yoksa boş
    asked: bool = False  # dizilişleri kullanıcı seçti
    agrees: bool = False  # kullanıcının seçtiği dizilişler hesabın kendi önerisiyle aynı
    forced_note: str = ""  # kullanıcının kesin oynattığı oyuncular, yerleri ve uyumları
    warning: str = ""  # kullanıcının seçtiği iki diziliş birbirine uymuyorsa uzağa koşan oyuncular


# --- İlk 11 ------------------------------------------------------------------------
@cache
def pair_slots(ip: Formation, oop: Formation) -> tuple[int, ...]:
    """Topa sahipkenki her yerin top rakipteyken hangi yere geçtiği: en kısa yol, en yakın mevki."""
    def effort(a: Slot, b: Slot) -> float:
        distance = ((a.x - b.x) * 0.68) ** 2 + ((a.y - b.y) * 1.05) ** 2  # metre
        return distance / 100 + 40 * (1 - familiarity([a.position], b.position))

    _, target = linear_sum_assignment([[effort(a, b) for b in oop.slots] for a in ip.slots])
    return tuple(int(j) for j in target)


def workable(ip: Formation, oop: Formation) -> bool:
    """Her oyuncu top kaybedilince kendi mevkisine ya da yakınına mı geçiyor? Örneğin merkez orta saha santrafora
    gönderilmez."""
    return min(_closeness(ip, oop)) >= NEAREST


def _closeness(ip: Formation, oop: Formation) -> list[float]:
    return [familiarity([ip.slots[i].position], oop.slots[j].position) for i, j in enumerate(pair_slots(ip, oop))]


def out_of_possession_options(system: PlayStyle, ip: Formation) -> tuple[str, ...]:
    """Sistemin top rakipteyken dizilişleri, bir de topa sahipkenki dizilişi korumak."""
    same = (ip.key,) if ip.key in OOP_FORMATIONS and ip.key not in system.oop else ()
    return tuple(key for key in system.oop + same if workable(ip, BY_KEY[key]))


class Board:
    """Kadronun rol puanları. Aynı rol çok sayıda taktikte sorulduğu için bir kez hesaplanır."""

    def __init__(self, squad: pd.DataFrame) -> None:
        self.squad = squad
        self.players = squad.to_dict("records")
        self._attributes = {
            a: np.where(squad[a] > 0, squad[a], np.nan).astype(float)
            for group in ATTRIBUTE_GROUPS.values() for a in group
        }
        self.best = cache(self._best)

    def _best(self, position: str, phase: str, menu: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
        """Her oyuncunun menüdeki en yüksek puanı ve o rolün sırası."""
        scores = np.array([[role_score(p, role, phase, position) for role in menu] for p in self.players])
        return scores.max(axis=1), scores.argmax(axis=1)

    def mean(self, rows: Iterable[int], *attributes: str) -> float | None:
        values = np.concatenate([self._attributes[a][list(rows)] for a in attributes])
        known = values[~np.isnan(values)]
        return float(known.mean()) if known.size else None


@dataclass(frozen=True)
class Candidate:
    """Puanlanmış ama ayrıntıları henüz yazılmamış taktik."""

    system: PlayStyle
    ip: Formation
    oop: Formation
    chosen: tuple[int, ...]  # ip.slots sırasıyla oyuncu numaraları
    matrix: np.ndarray  # yer x oyuncu puanları
    xi: float
    style: float
    bench: float
    bonus: float
    score: float
    playable: bool  # ilk 11 sistemin özündeki talimatları kaldırıyor (bkz. _playable)
    asked: bool = False  # dizilişleri kullanıcı seçti


def _job_scores(board: Board, system: PlayStyle, ip: Formation, oop: Formation) -> np.ndarray:
    """Yer x oyuncu puanları. Yer, oyuncunun iki fazdaki yerinin birleşimidir."""
    ip_menus, oop_menus = role_menus(ip, IP, system), role_menus(oop, OOP, system)
    rows = []
    for i, j in enumerate(pair_slots(ip, oop)):
        share = ip_share(ip.slots[i].position)
        attack, _ = board.best(ip.slots[i].position, IP, ip_menus[i])
        defence, _ = board.best(oop.slots[j].position, OOP, oop_menus[j])
        rows.append(share * attack + (1 - share) * defence)
    return np.round(np.array(rows), 1)


def _pick(matrix: np.ndarray, excluded: tuple[int, ...] = ()) -> dict[int, int]:
    """Toplam puanı en yüksek yapan yer -> oyuncu dağılımı. Bir oyuncu yalnızca bir yere yazılır."""
    free = [j for j in range(matrix.shape[1]) if j not in excluded]
    if not free:
        return {}
    slots, players = linear_sum_assignment(matrix[:, free], maximize=True)
    return {int(i): free[j] for i, j in zip(slots, players)}


def _assignments(board: Board, c: Candidate, picked: dict[int, int]) -> list[Assignment]:
    ip_menus, oop_menus, pairs = role_menus(c.ip, IP, c.system), role_menus(c.oop, OOP, c.system), pair_slots(c.ip, c.oop)
    result = []
    for i, player in picked.items():
        a, b = c.ip.slots[i], c.oop.slots[pairs[i]]
        ip_menu, oop_menu = ip_menus[i], oop_menus[pairs[i]]
        positions = board.players[player]["positions"]
        result.append(Assignment(
            a, b, board.players[player]["name"],
            ip_menu[board.best(a.position, IP, ip_menu)[1][player]],
            oop_menu[board.best(b.position, OOP, oop_menu)[1][player]],
            float(c.matrix[i, player]),
            familiarity(positions, a.position) == familiarity(positions, b.position) == 1.0,
        ))
    return result


def _uses(formation: Formation, group: str) -> int:
    """Dizilişin gruptan kaç oyuncu kullandığı. Kanatsız dizilişte tek ofansif orta saha merkezde de sayılır."""
    count = formation.count(*DEPTH_GROUPS[group][0])
    if group == "merkez orta saha" and formation.count("AMC") == 1 and not formation.count(*_WIDE_ATTACK):
        count += 1
    return count


def cuts_tens(formation: Formation, profile: TeamProfile) -> bool:
    """Kadroda 10 numara bolken diziliş onlara yer vermiyor mu?"""
    return len(profile.starters["10 numara"]) >= MANY_TENS and not formation.count("AMC")


def depth_effects(formation: Formation, profile: TeamProfile) -> dict[str, float]:
    """Grup -> puan. Çok iyi forveti olan kadroda çift forvetli diziliş artı, tek forvetli diziliş eksi alır."""
    effects = {}
    for group, (_, normal) in DEPTH_GROUPS.items():
        surplus = min(max((profile.depth[group] - normal) / 2, -1.0), 1.0)
        gain, typical = DEPTH_RULES[group]
        effects[group] = gain * surplus * (_uses(formation, group) - typical)
    return effects


def _preference(options: tuple[str, ...], key: str) -> float:
    """Oyunun varsayılanı 1, önerdiği diğer dizilişler 0.5, "Hepsi" sekmesindekiler 0."""
    place = options.index(key) if key in options else SUGGESTED
    return 1.0 if place == 0 else 0.5 if place < SUGGESTED else 0.0


def _cover(formation: Formation) -> int:
    """Top rakipteyken orta saha çizgisinde ve gerisinde duran saha oyuncusu sayısı."""
    return formation.count("DL", "DC", "DR", "WBL", "WBR", "DM", "MC", "ML", "MR")


def _cover_bonus(formation: Formation, profile: TeamProfile) -> float:
    need = min(max(-profile.relative.get("defending", 0.0) / COVER_SCALE, -1.0), 1.0)
    return COVER_GAIN * need * (_cover(formation) - COVER_TYPICAL)


Pins = tuple[tuple[int, str], ...]  # (oyuncunun sırası, topa sahipkenki mevkisi)


def _fits(formation: Formation, positions: Iterable[str]) -> bool:
    return all(formation.count(position) >= wanted for position, wanted in Counter(positions).items())


def clash(positions: Iterable[str], ip_key: str | None = None) -> str:
    """Kesin oynayacak oyuncuların mevkileri seçilen dizilişe (seçilmediyse dizilişlerden birine) neden sığmıyor? Sığıyorsa boş."""
    positions = list(positions)
    if ip_key is None:
        if any(_fits(BY_KEY[key], positions) for key in IP_FORMATIONS):
            return ""
        return "Kesin oynasın dediğin mevkilerin hepsi birlikte hiçbir dizilişte yok. Birinin mevkisini değiştir."
    formation = BY_KEY[ip_key]
    for position, wanted in Counter(positions).items():
        room = formation.count(position)
        if room < wanted:
            where = f"{formation.name} dizilişinde topa sahipken"
            label = POSITION_LABELS[position]
            return (f"{where} {label} yeri yok." if not room else f"{where} {room} {label} yeri var, sen {wanted} oyuncu seçtin.") + (
                " Mevkiyi ya da dizilişi değiştir.")
    return ""


def _depth_bonus(formation: Formation, profile: TeamProfile) -> float:
    return min(max(sum(depth_effects(formation, profile).values()), -DEPTH_LIMIT), DEPTH_LIMIT)


def _candidate(board: Board, profile: TeamProfile, gain: np.ndarray, system: PlayStyle, ip: Formation, oop: Formation,
               pins: Pins = ()) -> Candidate:
    """Sistemi ve diziliş çiftini kadronun en iyi ilk 11'iyle puanlar. `gain`: oyuncu başına yıldız puanı, `pins`:
    kesin oynayacak oyuncular. Kesin oyuncunun uyumu olduğu gibi kalır, yalnızca yeri sabittir."""
    matrix = _job_scores(board, system, ip, oop)
    # Yalnızca oynayabildiği mevkilerde geçerli: yıldız, adı büyük diye uzak bir mevkiye yazılmaz.
    fame = np.array([[s.position in p["positions"] for p in board.players] for s in ip.slots]) * gain
    pinned = np.zeros_like(matrix)
    for player, position in pins:
        pinned[:, player] = [_PIN if s.position == position else -_PIN for s in ip.slots]
    chosen = tuple(_pick(matrix + fame + pinned).values())
    xi = float(matrix[range(11), chosen].sum()) / 11
    bench = sum(matrix[i, j] for i, j in _pick(matrix, chosen).items()) / 11
    style = min(max(xi + STYLE_GAIN * _lean(system, profile), 0.0), 100.0)
    bonus = _depth_bonus(ip, profile)
    score = XI_WEIGHT * xi + STYLE_WEIGHT * style + DEPTH_WEIGHT * bench + bonus
    score += SUGGESTED_BONUS * (_preference(system.ip, ip.key) + _preference(system.oop, oop.key))
    score += _cover_bonus(oop, profile)
    score -= TRAVEL_COST * sum(1 - c for c in _closeness(ip, oop))
    score += XI_WEIGHT * float(fame[range(11), chosen].sum()) / 11
    return Candidate(system, ip, oop, chosen, matrix, xi, style, bench, bonus, min(max(score, 0.0), 100.0),
                     _playable(system, profile, ip, chosen, board))


def _star_gain(squad: pd.DataFrame, importance: np.ndarray | None) -> np.ndarray:
    return STAR_GAIN * (np.zeros(len(squad)) if importance is None else importance)


def rank_tactics(squad: pd.DataFrame, profile: TeamProfile, importance: np.ndarray | None = None) -> tuple[Board, list[Candidate]]:
    """Oyundaki her sistemi, birlikte kullanılabilen tüm diziliş çiftleriyle dener; iyiden kötüye sıralar."""
    board = Board(squad)
    return board, [c for c in _rank(board, profile, _star_gain(squad, importance)) if c.playable]


def _rank(board: Board, profile: TeamProfile, gain: np.ndarray, pins: Pins = ()) -> list[Candidate]:
    candidates = [
        _candidate(board, profile, gain, system, BY_KEY[ip], BY_KEY[oop], pins)
        for system in PLAY_STYLES for ip in system.ip if _fits(BY_KEY[ip], (position for _, position in pins))
        for oop in out_of_possession_options(system, BY_KEY[ip])
    ]
    return sorted(candidates, key=lambda c: c.score, reverse=True)


def _asked_tactic(board: Board, profile: TeamProfile, gain: np.ndarray, ip: Formation, oop: Formation,
                  pins: Pins = ()) -> Candidate:
    """Kullanıcının seçtiği iki dizilişe en uygun sistem. Oyun her sistemde bütün dizilişleri seçtirir, bu yüzden hiçbir
    çift elenmez; önce kadronun kaldırabildiği, sonra bu dizilişlerle uyuşan sistemlere bakılır."""
    def fit(c: Candidate) -> tuple[bool, bool, bool, float]:
        return c.playable, ip.key in c.system.ip, oop.key in out_of_possession_options(c.system, ip), c.score

    best = max((_candidate(board, profile, gain, system, ip, oop, pins) for system in PLAY_STYLES), key=fit)
    return replace(best, asked=True)


def build_tactic(board: Board, c: Candidate, profile: TeamProfile, stars: Iterable[str] = ()) -> Tactic:
    """Adayın oyuncu, rol, zihniyet, talimat ve gerekçelerini yazar."""
    lineup = _assignments(board, c, dict(enumerate(c.chosen)))
    starters = board.squad.iloc[list(c.chosen)].reset_index(drop=True)
    mentality = choose_mentality(c.system, profile, c.xi)
    return Tactic(
        formation=c.ip,
        formation_short=_formation_short(c, profile),
        formation_reason=_formation_reason(c, profile),
        oop_formation=c.oop,
        oop_short=_oop_short(c, lineup),
        oop_reason=_oop_reason(c, lineup, profile),
        system=c.system,
        system_short=_system_short(c.system, profile),
        system_reason=_system_reason(c.system, profile),
        lineup=lineup,
        bench=_assignments(board, c, _pick(c.matrix, c.chosen)),
        score=round(c.score, 1),
        xi_score=round(c.xi, 1),
        style_score=round(c.style, 1),
        depth_score=round(c.bench, 1),
        depth_bonus=round(c.bonus, 1),
        mentality=mentality,
        instructions=build_instructions(c.system, lineup, starters, mentality),
        rationale=_rationale(c),
        weak_spots=_weak_spots(lineup, {p["name"]: p for p in starters.to_dict("records")}, c.xi),
        star_note=_star_note(lineup, stars),
        asked=c.asked,
        warning=_far_moves(lineup) if c.asked else "",
    )


def _preferred(ranked: list[Candidate], profile: TeamProfile) -> list[Candidate]:
    """10 numara bolluğunu boşta bırakmayanlar; hiç yoksa hepsi."""
    return [c for c in ranked if not cuts_tens(c.ip, profile)] or ranked


def choose_tactics(squad: pd.DataFrame, profile: TeamProfile | None = None,
                   stars: Iterable[str] | None = None, wanted: tuple[str, str] | None = None,
                   forced: Iterable[tuple[str, str]] = ()) -> tuple[Tactic, Tactic]:
    """(Plan A, Plan B) döndürür. Plan B'nin sistemi de topa sahipkenki dizilişi de Plan A'dan farklıdır.

    `wanted` kullanıcının istediği (topa sahipken, top rakipteyken) dizilişlerin anahtarları, `forced` kesin oynatmak
    istediği (oyuncu, topa sahipkenki mevki) çiftleridir. Verilirse Plan A bunlarla kurulur, Plan B ise hesabın kendi
    Plan A'sı olur; seçimler onu değiştirmiyorsa Plan B de değişmez.

    `stars` verilmezse takımın yıldızları dosyadan bulunur. Verilirse listedekiler tam önemli sayılır, dosyadan bulunup
    listede olmayanlar hiç sayılmaz.
    """
    if len(squad) < 11:
        raise ValueError(f"Taktik kurmak için en az 11 oyuncu gerekiyor, dosyada {len(squad)} oyuncu okundu.")
    profile = profile or team_profile(squad)
    found = find_stars(squad)
    stars = found if stars is None else list(stars)
    importance = star_shares(squad).mask(squad["name"].isin(found), 0.0).mask(squad["name"].isin(stars), 1.0)
    board, ranked = rank_tactics(squad, profile, importance.to_numpy())

    plan_a = _preferred(ranked, profile)[0]
    agrees, forced = False, tuple(forced)
    if wanted or forced:
        if problem := clash((position for _, position in forced), wanted[0] if wanted else None):
            raise ValueError(problem)
        names = squad["name"].tolist()
        own, gain = plan_a, _star_gain(squad, importance.to_numpy())
        pins = tuple((names.index(name), position) for name, position in forced)
        if wanted:
            plan_a = _asked_tactic(board, profile, gain, BY_KEY[wanted[0]], BY_KEY[wanted[1]], pins)
        else:
            options = _rank(board, profile, gain, pins)
            plan_a = _preferred([c for c in options if c.playable] or options, profile)[0]
        agrees = (own.system, own.ip, own.oop, own.chosen) == (plan_a.system, plan_a.ip, plan_a.oop, plan_a.chosen)
        if not agrees:
            first = build_tactic(board, plan_a, profile, stars)
            return replace(first, forced_note=_forced_note(first, forced)), build_tactic(board, own, profile, stars)

    def differs(c: Candidate) -> bool:
        return c.system is not plan_a.system and c.ip is not plan_a.ip

    others = _preferred([c for c in ranked if differs(c)], profile)
    contrast = [
        c for c in others
        if c.system.approach != plan_a.system.approach and others[0].score - c.score <= CONTRAST_MARGIN
    ]
    first = build_tactic(board, plan_a, profile, stars)
    return replace(first, agrees=agrees, forced_note=_forced_note(first, forced)), build_tactic(board, (contrast or others)[0], profile, stars)


# --- Oyun sistemi ------------------------------------------------------------------
def _lean(system: PlayStyle, profile: TeamProfile) -> float:
    """Sistemin dayandığı metriklerde takım kendi seviyesinin ne kadar üstünde ya da altında.

    Bölen, tek metriğe yüklenen sistemin uç değer yüzünden kendiliğinden öne geçmesini önler.
    """
    known = {k: w for k, w in system.needs.items() if k in profile.relative}
    if not known:
        return 0.0
    spread = sum(w * w for w in known.values()) ** 0.5
    return sum(profile.relative[k] * w for k, w in known.items()) / (LEAN_SCALE * spread)


LEAN_SCALE = 1.6  # üç metriğe 3-2-1 ağırlık veren sistemde sonuç ağırlıklı ortalamaya eşittir


def _playable(system: PlayStyle, profile: TeamProfile, formation: Formation, chosen: tuple[int, ...], board: Board) -> bool:
    """İlk 11 sistemin özündeki talimatları kaldırıyor mu? Eksik veri engel sayılmaz."""
    def players(wanted: Callable[[str], bool]) -> list[int]:
        return [j for slot, j in zip(formation.slots, chosen) if wanted(slot.position)]

    def at_least(limit: float, rows: list[int], *attributes: str) -> bool:
        mean = board.mean(rows, *attributes)
        return mean is None or mean >= limit

    outfield = players(lambda p: p != "GK")
    level = board.mean(outfield, *_OUTFIELD_ATTRIBUTES) or 0.0
    forwards, wide = players(lambda p: p == "ST"), players(lambda p: p in _LEFT + _RIGHT)
    rel = profile.relative
    solid = (rel.get("defending", 0) + rel.get("goalkeeping", 0) - rel.get("finishing", 0) - rel.get("creativity", 0)) / 2
    match system.english:
        case "Control Possession":
            return at_least(11.5, outfield, "passing", "first_touch")
        case "Tiki-Taka" | "Vertical Tiki-Taka":
            return at_least(12.5, outfield, "passing", "first_touch", "technique")
        case "Gegenpress":
            return at_least(12.5, outfield, "work_rate", "stamina")
        case "Wing Play":
            return at_least(level, wide, "crossing") and at_least(level + 0.5, forwards, "heading", "jumping")
        case "Route One":
            return at_least(level + 0.5, forwards, "heading", "jumping", "strength")
        case "Catenaccio":
            return solid >= 0
        case "Park the Bus":
            return solid >= BALANCE_MARGIN
    return True


def _system_impact(system: PlayStyle, profile: TeamProfile) -> tuple[dict[str, float], list[str]]:
    """(metrik -> sisteme katkısı, en çok katkı veren en fazla iki metrik)"""
    impact = {k: w * profile.relative[k] for k, w in system.needs.items() if k in profile.relative}
    return impact, [k for k in sorted(impact, key=impact.__getitem__, reverse=True) if impact[k] > 0][:2]


def _system_short(system: PlayStyle, profile: TeamProfile) -> str:
    _, helps = _system_impact(system, profile)
    return f"Kadronun öne çıkan yanı buna uygun: {METRICS[helps[0]].label}." if helps else "Kadrona en yakın sistem bu."


def _system_reason(system: PlayStyle, profile: TeamProfile) -> str:
    impact, helps = _system_impact(system, profile)
    hurts = min(impact, key=impact.__getitem__, default=None)

    def show(key: str) -> str:
        return f"{METRICS[key].label} ({profile.metrics[key]:.0f}/100)"

    if helps:
        text = f"Kadronda bu sisteme en çok katkı veren yön {' ve '.join(map(show, helps))}."
    else:
        text = "Kadronun belirgin güçlü yönü bu sistemde değil; bu dizilişle oynanabilen sistemler içinde en yakını bu."
    return text + (f" Dikkat isteyen yön {show(hurts)}." if hurts and impact[hurts] < 0 else "")


# --- Zihniyet ----------------------------------------------------------------------
_MENTALITIES = (
    ("Çok Savunmacı", "Very Defensive"),
    ("Savunmacı", "Defensive"),
    ("Temkinli", "Cautious"),
    ("Dengeli", "Balanced"),
    ("Pozitif Futbol", "Positive"),
    ("Hücum Ağırlıklı", "Attacking"),
    ("Yüklen", "Very Attacking"),
)
_BALANCED = 3
STRONG_XI, WEAK_XI = 72.0, 58.0  # ilk 11 rol uyumu
BALANCE_MARGIN = 4.0  # hücum ve savunma metriklerinin farkı


def choose_mentality(system: PlayStyle, profile: TeamProfile, xi: float) -> Mentality:
    """Oyun sisteminin varsayılanından başlar; ilk 11'in kalitesi ve hücum/savunma dengesi birer basamak oynatır."""
    step = system.mentality
    reasons = [f"{system.name} sisteminin varsayılanı {_MENTALITIES[step][0]}"]
    changes: list[str] = []

    def mean(*keys: str) -> float:
        values = [profile.relative[k] for k in keys if k in profile.relative]
        return sum(values) / len(values) if values else 0.0

    if xi >= STRONG_XI:
        step += 1
        reasons.append(f"ilk 11 kalitesi yüksek (%{xi:.0f})")
        changes.append("ilk 11 kaliteli")
    elif xi < WEAK_XI:
        step -= 1
        reasons.append(f"ilk 11 kalitesi düşük (%{xi:.0f})")
        changes.append("ilk 11 zayıf")
    lean = mean("finishing", "creativity") - mean("defending", "goalkeeping")
    if lean >= BALANCE_MARGIN:
        step += 1
        reasons.append("hücum savunmadan belirgin güçlü")
        changes.append("hücum savunmadan güçlü")
    elif lean <= -BALANCE_MARGIN:
        step -= 1
        reasons.append("savunma hücumdan belirgin güçlü")
        changes.append("savunma hücumdan güçlü")
    step = min(max(step, 0), len(_MENTALITIES) - 1)
    if step == system.mentality:
        short = f"{system.name} için oyunun varsayılanı."
    else:
        short = f"Varsayılandan daha {'atak' if step > system.mentality else 'temkinli'}, çünkü {', '.join(changes)}."
    return Mentality(*_MENTALITIES[step], short, "; ".join(reasons) + ".")


def _mentality_step(mentality: Mentality) -> int:
    return [value for value, _ in _MENTALITIES].index(mentality.value)


# --- Takım talimatları -------------------------------------------------------------
_LEFT, _RIGHT = ("DL", "WBL", "ML", "AML"), ("DR", "WBR", "MR", "AMR")
_CENTRE = ("DM", "MC", "AMC")
_WIDE_ATTACK = ("ML", "MR", "AML", "AMR")
_ATTACK = (*_WIDE_ATTACK, "AMC", "ST")
_OUTFIELD_ATTRIBUTES = [a for group in ("Teknik", "Zihinsel", "Fiziksel") for a in ATTRIBUTE_GROUPS[group]]
SIDE_MARGIN = 4.0  # kanatlar ya da merkez arasında bu kadar puan fark varsa oyun oraya yönelir


def _attr_mean(rows: pd.DataFrame, *attributes: str) -> float | None:
    values = rows[list(attributes)]
    mean = values.where(values > 0).stack().mean()
    return None if pd.isna(mean) else float(mean)


_INVERTED = {"Inside Full-Back", "Inside Wing-Back", "Playmaking Wing-Back"}  # kanatta bindirme yapmayan bek rolleri


def build_instructions(system: PlayStyle, lineup: list[Assignment], starters: pd.DataFrame,
                       mentality: Mentality) -> list[Instruction]:
    """Oyun sisteminin şablonundan başlar, özü dışındakileri ilk 11'e göre düzeltir, sonunda çelişenleri uyumlu yapar.

    `starters` lineup ile aynı sıradadır. "Takım seviyesi" ilk 11'in saha oyuncularının tüm özellik ortalamasıdır;
    yeni talimatlar ona göre kıyaslanır, böylece alt lig kadrosu her konuda "zayıf" sayılmaz.
    """
    chosen = {key: setting.default for key, setting in SETTINGS.items()} | system.base
    reasons: dict[str, str] = {}
    positions = [a.ip_slot.position for a in lineup]
    defending = [a.oop_slot.position for a in lineup]

    def group(*wanted: str, phase: str = IP) -> pd.DataFrame:
        return starters[[p in wanted for p in (positions if phase == IP else defending)]]

    def change(key: str, value: str, reason: str) -> None:
        if chosen[key] != value and key not in system.core:
            chosen[key] = value
            reasons[key] = reason

    def push(key: str, value: str, reason: str) -> None:
        """Aynı yönde bir kademe daha ileri gider; yönü değiştirmediği için sistemin özünde de kullanılabilir."""
        chosen[key] = value
        reasons[key] = reason

    def rate(rows: pd.DataFrame, *attributes: str) -> tuple[float, float] | None:
        """(ortalama, takım seviyesinden farkı)"""
        mean = _attr_mean(rows, *attributes)
        return None if mean is None or level is None else (mean, mean - level)

    outfield = starters[[p != "GK" for p in positions]]
    keeper, forwards, attackers = group("GK"), group("ST"), group(*_ATTACK)
    level = _attr_mean(outfield, *_OUTFIELD_ATTRIBUTES)
    step = _mentality_step(mentality)

    # Topa sahipken: pas ve oyun kurma
    passing = _attr_mean(outfield, "passing", "first_touch")
    if passing is not None and passing < 11.5 and chosen["passing_directness"] in SHORT_PASSING:
        why = f"İlk 11'in pas/ilk kontrol ortalaması {passing:.1f}."
        change("passing_directness", "balanced", why)
        change("build_up_strategy", "balanced", why)
        change("gk_distribution", "balanced", why)
        change("goal_kicks", "mixed", why)
        change("patience", "balanced", why)
    kicking = _attr_mean(keeper, "passing", "first_touch", "kicking")
    if kicking is not None and kicking < 9.5 and chosen["goal_kicks"] == "short":
        why = f"Kalecinin ayak/pas ortalaması {kicking:.1f}."
        change("gk_distribution", "full_backs", why)
        change("goal_kicks", "mixed", why)

    # Topa sahipken: şut, dripling, serbestlik, pas karşılama
    if shooting := rate(group("MC", *_ATTACK), "long_shots"):
        why = f"Orta saha ve hücumun uzaktan şut ortalaması {shooting[0]:.1f}, takım seviyesi {level:.1f}."
        if shooting[1] >= 0.8 and not (chosen["patience"] == "work_ball_into_box" and "patience" in system.core):
            change("shots_from_distance", "encourage", why)
            change("patience", "balanced", "Uzaktan şut teşvik edildiği için her atakta ceza sahasına girmek beklenmez.")
        elif shooting[1] <= -1.2:
            change("shots_from_distance", "discourage", why)
    if carrying := rate(attackers, "dribbling", "agility", "pace"):
        why = f"Hücumcuların dripling/çeviklik/hız ortalaması {carrying[0]:.1f}, takım seviyesi {level:.1f}."
        if carrying[1] >= 2.0:
            change("dribbling", "encourage", why)
        elif carrying[1] <= 0.3:
            change("dribbling", "discourage", why)
    if ideas := rate(group("MC", *_ATTACK), "flair", "vision", "decisions"):
        why = f"Orta saha ve hücumun özel yetenek/vizyon/karar ortalaması {ideas[0]:.1f}, takım seviyesi {level:.1f}."
        if ideas[1] >= 1.0 and step >= _BALANCED:
            change("creative_freedom", "more_expressive", why)
        elif ideas[1] <= -0.3 or (step < _BALANCED and ideas[1] < 1.0 and chosen["attacking_transition"] != "counter_attack"):
            change("creative_freedom", "more_disciplined", why if ideas[1] <= -0.3 else f"{mentality.value} zihniyet yerleşimi korumayı ister.")
    if speed := rate(attackers, "pace", "acceleration"):
        why = f"Hücumcuların hız ortalaması {speed[0]:.1f}, takım seviyesi {level:.1f}."
        if speed[1] >= 2.0 and chosen["passing_directness"] not in SHORT_PASSING:
            change("pass_reception", "pass_into_space", why)
        elif chosen["passing_directness"] in SHORT_PASSING or speed[1] <= 0.3:
            change("pass_reception", "pass_to_feet", why if speed[1] <= 0.3 else "Kısa pas oyununa uyuyor.")

    # Topa sahipken: oyunun yönü ve destek koşuları
    def quality(*wanted: str) -> float | None:
        scores = [a.score for a in lineup if a.ip_slot.position in wanted]
        return sum(scores) / len(scores) if scores else None

    has_wings = any(p in _WIDE_ATTACK or p in ("WBL", "WBR") for p in positions)
    left, right, centre = quality(*_LEFT), quality(*_RIGHT), quality(*_CENTRE)
    why = f"Rol uyumu: sol kanat %{left:.0f}, merkez %{centre:.0f}, sağ kanat %{right:.0f}."
    if chosen["patience"] == "hit_early_crosses" and "patience" in system.core:
        pass  # ortayla oynayan sistem oyunu merkeze daraltmaz
    elif not has_wings or centre - max(left, right) >= SIDE_MARGIN:
        change("progress_through", "middle", why if has_wings else "Dizilişte kanat oyuncusu yok, sayı üstünlüğü merkezde.")
    elif min(left, right) - centre >= SIDE_MARGIN:
        change("progress_through", "both_flanks", why)
    elif abs(left - right) >= SIDE_MARGIN:
        change("progress_through", "left" if left > right else "right", why)

    if chosen["line_of_engagement"] != "low_block" and step >= _BALANCED:
        runs: dict[str, dict[str, float]] = {"overlap": {}, "underlap": {}}
        for side, full_back, wings in (("left", "DL", ("ML", "AML")), ("right", "DR", ("MR", "AMR"))):
            engine_rate = rate(group(full_back), "pace", "stamina", "crossing")
            passing_rate = rate(group(full_back), "passing", "first_touch", "off_the_ball")
            inside = any(a.ip_slot.position == full_back and a.ip_role in _INVERTED for a in lineup)
            hugging = any(a.ip_slot.position in wings and a.ip_role in ("Winger", "Wide Forward", "Wide Midfielder") for a in lineup)
            if hugging and passing_rate and (inside or passing_rate[1] >= 0.5):
                runs["underlap"][side] = passing_rate[0]
            elif engine_rate and engine_rate[1] >= 0.5 and not inside:
                runs["overlap"][side] = engine_rate[0]
        for key, why in (("overlap", "Bindirecek bekin hız/dayanıklılık/orta ortalaması"),
                         ("underlap", "Kanat çizgide kalıyor, bekin pas/top kontrolü ortalaması")):
            if sides := runs[key]:
                change(key, "both_flanks" if len(sides) == 2 else next(iter(sides)),
                       f"{why} {sum(sides.values()) / len(sides):.1f}, takım seviyesi {level:.1f}.")

    # Topa sahipken: ortalar ve duran top
    aerial = _attr_mean(forwards, "heading", "jumping")
    if aerial is not None and aerial >= 14:
        change("crossing_style", "floated_crosses", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")
    elif aerial is not None and aerial < 11.5:
        change("crossing_style", "low_crosses", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")
    elif (darting := rate(forwards, "off_the_ball", "anticipation", "acceleration")) and darting[1] >= 3.5:
        change("crossing_style", "whipped_crosses",
               f"Santrafor(lar)ın topsuz alan/önsezi/hızlanma ortalaması {darting[0]:.1f}, ortaya hamle yapabilir.")
    crossing = rate(group(*_LEFT, *_RIGHT), "crossing")
    if chosen["crossing_style"] in ("floated_crosses", "whipped_crosses") and chosen["patience"] == "balanced" and chosen["progress_through"] != "middle" \
            and crossing and crossing[1] >= 0.5:
        change("patience", "hit_early_crosses", f"Kanatların orta yapma ortalaması {crossing[0]:.1f}, forvetler ortaya uygun.")
    taker = max(outfield["corners"].max(), outfield["free_kicks"].max())
    jumpers = rate(group("DC", "ST"), "heading", "jumping")
    if level is not None and jumpers and taker - level >= 2.5 and jumpers[1] >= 2.5:
        change("play_for_set_pieces", "play_for_set_pieces", f"En iyi duran topçu {taker}, stoper ve forvetlerin kafa/zıplama ortalaması {jumpers[0]:.1f}.")

    # Topa sahipken: kalecinin hedefi
    centre_backs = _attr_mean(group("DC"), "passing", "first_touch", "decisions")
    makers = [a.player for a in lineup if a.ip_slot.position in ("DM", "MC") and "Playmaker" in a.ip_role]
    maker = _attr_mean(starters[starters["name"].isin(makers)], "passing", "first_touch", "decisions")
    if chosen["gk_distribution"] == "centre_backs" and maker and centre_backs and maker - centre_backs >= 3:
        change("gk_distribution", "playmaker",
               f"Oyun kurucunun pas/ilk kontrol/karar ortalaması {maker:.1f}, stoperlerin {centre_backs:.1f}.")
    quick = speed is not None and speed[1] >= 2.0
    if chosen["gk_distribution"] == "full_backs":
        wide_air = rate(group(*_WIDE_ATTACK), "heading", "jumping", "strength")
        if quick and chosen["attacking_transition"] == "counter_attack":
            change("gk_distribution", "over_opposition_defence", f"Hücumcuların hız ortalaması {speed[0]:.1f}, kontrada arkaya koşabilir.")
        elif wide_air and wide_air[1] >= 0.5:
            change("gk_distribution", "flanks", f"Kanatların kafa/zıplama/güç ortalaması {wide_air[0]:.1f}, uzun topu indirebilir.")

    # Zihniyetin belirledikleri
    if step < _BALANCED and chosen["attacking_transition"] == "counter_attack":
        change("time_wasting", "standard", f"{mentality.value} zihniyet oyunu ağırdan alır, kontra atak fazla beklemez.")
    elif step < _BALANCED:
        change("time_wasting", "more_often", f"{mentality.value} zihniyet skoru korumaya öncelik verir.")
        if chosen["tempo"] == "higher":
            change("tempo", "standard", f"{mentality.value} zihniyet yüksek tempoyla çelişir.")

    # Top rakipteyken: ikinci dizilişteki yerlere göre
    backs = group("DC", phase=OOP)
    back_pace = _attr_mean(backs, "pace", "acceleration")
    if back_pace is not None and back_pace < 11:
        why = f"Stoperlerin hız ortalaması {back_pace:.1f}, arkada boşluk bırakmak riskli."
        if chosen["defensive_line"] == "higher":
            change("defensive_line", "standard", why)
        if chosen["defensive_line_behaviour"] == "step_up_more":
            change("defensive_line_behaviour", "balanced", why)
        elif chosen["defensive_line"] == "standard" and back_pace < 9:
            change("defensive_line_behaviour", "drop_off_more", why)
        if chosen["defensive_line"] == "lower" and back_pace < 10:
            push("defensive_line", "much_lower", why)
    elif back_pace is not None and back_pace >= 14.5 and chosen["defensive_line"] == "higher" and step >= _BALANCED:
        push("defensive_line", "much_higher", f"Stoperlerin hız ortalaması {back_pace:.1f}, arkadaki boşluğu kapatabilir.")
    engine = _attr_mean(outfield, "work_rate", "stamina")
    if engine is not None and engine < 12.5:
        why = f"İlk 11'in çalışkanlık/dayanıklılık ortalaması {engine:.1f}."
        if chosen["trigger_press"] == "more_often":
            change("trigger_press", "balanced", why)
        if chosen["defensive_transition"] == "counter_press":
            change("defensive_transition", "standard", why)
        if chosen["line_of_engagement"] == "high_press":
            change("line_of_engagement", "mid_block", why)
        if chosen["trigger_press"] == "less_often" and engine < 11:
            push("trigger_press", "much_less_often", why)
        if chosen["tempo"] == "lower":
            push("tempo", "much_lower", why)
    elif engine is not None and engine >= 14.5:
        why = f"İlk 11'in çalışkanlık/dayanıklılık ortalaması {engine:.1f}, sık prese dayanır."
        if chosen["trigger_press"] == "more_often" and engine >= 15.5:
            push("trigger_press", "much_more_often", why)
        elif chosen["trigger_press"] == "balanced" and chosen["defensive_transition"] == "counter_press":
            change("trigger_press", "more_often", why)
    fighters = group("DC", "DR", "DL", "WBR", "WBL", "DM", "MC", phase=OOP)
    tackling, calm = _attr_mean(fighters, "tackling", "aggression"), rate(fighters, "tackling", "decisions")
    if chosen["tackling"] == "standard":
        if tackling is not None and tackling >= 14 and chosen["trigger_press"] not in ("less_often", "much_less_often"):
            change("tackling", "get_stuck_in", f"Savunma ve orta sahanın top kapma/agresiflik ortalaması {tackling:.1f}.")
        elif calm and calm[1] <= 0.3:
            change("tackling", "stay_on_feet", f"Savunma ve orta sahanın top kapma/karar ortalaması {calm[0]:.1f}, faul riski yüksek.")
    if chosen["line_of_engagement"] != "low_block":
        centre_wins = rate(group("DM", "MC", phase=OOP), "tackling", "work_rate")
        side_wins = rate(group("DL", "DR", "WBL", "WBR", phase=OOP), "tackling", "work_rate")
        if centre_wins and side_wins:
            why = f"Top kapma/çalışkanlık: merkez {centre_wins[0]:.1f}, kenarlar {side_wins[0]:.1f}."
            if sum(p in _CENTRE for p in defending) >= 4:
                change("pressing_trap", "trap_inside", "Dizilişte merkezde dört oyuncu var, rakip kalabalığa çekilir.")
            elif centre_wins[0] - side_wins[0] >= 2:
                change("pressing_trap", "trap_inside", why)
            elif side_wins[0] - centre_wins[0] >= 0.5 or chosen["line_of_engagement"] == "high_press":
                change("pressing_trap", "trap_outside", why)
    if in_air := rate(backs, "heading", "jumping"):
        why = f"Stoperlerin kafa/zıplama ortalaması {in_air[0]:.1f}, takım seviyesi {level:.1f}."
        if in_air[1] <= 2.0:
            change("cross_engagement", "stop_crosses", why)
        elif in_air[1] >= 3.5 and len(backs) == 3:
            change("cross_engagement", "invite_crosses", why)
    if chosen["line_of_engagement"] == "high_press":
        change("short_goalkeeper_distribution", "yes", "Önde pres, rakip kaleciyi uzun oynamaya zorlar.")

    # Son uyum: birbiriyle çelişen talimat kalmasın
    if chosen["progress_through"] == "middle" and not has_wings:
        why = "Oyun merkezden kuruluyor ve dizilişte kanat oyuncusu yok."
        if chosen["attacking_width"] == "narrower":
            push("attacking_width", "much_narrower", why)
        else:
            change("attacking_width", "narrower", why)
    elif chosen["progress_through"] == "both_flanks" and chosen["attacking_width"] == "standard":
        change("attacking_width", "wider", "Oyun iki kanattan kurulduğu için saha genişletildi.")
    if chosen["progress_through"] == "middle" and chosen["patience"] == "hit_early_crosses":
        change("patience", "balanced", "Oyun merkeze yöneldiği için erken orta aranmaz.")
    if chosen["shots_from_distance"] == "discourage" and chosen["patience"] == "balanced" and chosen["passing_directness"] in SHORT_PASSING:
        change("patience", "work_ball_into_box", "Uzaktan şut azaldığı için ceza sahasına pasla girilir.")
    if chosen["goal_kicks"] == "long":
        if not (rate(forwards, "heading", "jumping", "strength") or (0, 0))[1] >= 0.5:
            why = "Forvetler uzun topta güçlü değil" + (", ama arkaya koşacak kadar hızlı." if quick else ".")
            change("gk_distribution", "over_opposition_defence" if quick else "full_backs", why)
            change("goal_kicks", "mixed", why)
    if chosen["time_wasting"] == "more_often" or chosen["attacking_transition"] == "hold_shape":
        change("gk_distribution_speed", "slow_pace_down", "Zaman geçirme tercihiyle uyumlu." if chosen["time_wasting"] == "more_often" else "Dağılım korunurken acele edilmez.")
    elif chosen["attacking_transition"] == "counter_attack":
        change("gk_distribution_speed", "distribute_quickly", "Kontra atak için top hızla oyuna girer.")

    return [Instruction(setting, setting.options[chosen[key]], reasons.get(key, "")) for key, setting in SETTINGS.items()]


# --- Gerekçe -----------------------------------------------------------------------
_SHAPE_WORDS = {
    "forvet": {1: "tek forvetli", 2: "çift forvetli"},
    "kanat": {0: "kanatsız", 2: "kanatlı"},
    "10 numara": {0: "10 numarasız", 1: "10 numaralı", 2: "iki 10 numaralı"},
    "merkez orta saha": {2: "ikili merkezli", 3: "üçlü merkezli", 4: "dört merkez oyunculu"},
}


def _have(group: str, profile: TeamProfile) -> str:
    count = len(profile.starters[group])
    return f"{'yalnızca ' if count < DEPTH_GROUPS[group][1] else ''}{count} kaliteli {group}"


def _depth_gains(formation: Formation, profile: TeamProfile) -> tuple[str, str]:
    """Dizilişi öne çıkaran en önemli iki mevki: ("5 kaliteli 10 numara olduğu", "10 numaralı"). Yoksa boş."""
    effects = depth_effects(formation, profile)
    top = [g for g in sorted(effects, key=effects.__getitem__, reverse=True) if effects[g] >= 0.5][:2]
    if any(len(profile.starters[g]) < DEPTH_GROUPS[g][1] for g in top):
        top = top[:1]  # cümle kısa kalsın
    present = [g for g in top if profile.starters[g]]
    missing = [g for g in top if not profile.starters[g]]
    have = [" ve ".join(_have(g, profile) for g in present) + " olduğu"] if present else []
    have += [f"kaliteli {' ve '.join(missing)} olmadığı"] if missing else []
    return ", ".join(have), " ve ".join(_SHAPE_WORDS[g][_uses(formation, g)] for g in present + missing)


def _depth_reason(formation: Formation, profile: TeamProfile) -> str:
    """Kadro derinliğinin bu dizilişi nasıl etkilediği."""
    effects = depth_effects(formation, profile)
    have, shape = _depth_gains(formation, profile)
    if have:
        return f"Kadroda ilk 11 seviyesinde {have} için {shape} {formation.name} öne çıktı."
    group = min(effects, key=effects.__getitem__)
    if effects[group] > -0.5:
        listed = ", ".join(f"{len(names)} {g}" for g, names in profile.starters.items())
        return f"Kadro derinliği dengeli (ilk 11 seviyesinde {listed}); seçimi ilk 11 uyumu ve oyun sistemi belirledi."
    have = f"{_have(group, profile)} var" if profile.starters[group] else f"kaliteli {group} yok"
    return (f"Kadroda ilk 11 seviyesinde {have}; {_SHAPE_WORDS[group][_uses(formation, group)]} {formation.name} bu yüzden "
            f"{-effects[group]:.1f} puan kaybetti ama ilk 11 uyumu ve oyun sistemiyle yine öne çıktı.")


def _short_of(formation: Formation, profile: TeamProfile) -> str:
    """Kullanıcının seçtiği dizilişe kadronun yetmediği mevki: "yalnızca 1 kaliteli forvet var". Yoksa boş."""
    effects = depth_effects(formation, profile)
    lacking = [g for g in effects if effects[g] <= -0.5 and _uses(formation, g) > len(profile.starters[g])]
    if not lacking:
        return ""
    group = min(lacking, key=effects.__getitem__)
    return f"{_have(group, profile)} var" if profile.starters[group] else f"kaliteli {group} yok"


def _formation_short(c: Candidate, profile: TeamProfile) -> str:
    if c.asked:
        short = _short_of(c.ip, profile)
        return f"Senin seçimin, ama kadroda {short}." if short else "Senin seçimin."
    have, shape = _depth_gains(c.ip, profile)
    return f"Kadroda {have} için {shape} diziliş." if have else "İlk 11'ine ve oyun sistemine uyuyor."


def _source(options: tuple[str, ...], key: str, system: PlayStyle) -> str:
    if key in options[:SUGGESTED]:
        return f"Oyunun {system.name} için önerdiği dizilişlerden."
    if key in options:
        return f"{system.name} ile uyuşan dizilişlerden; oyunda Hepsi sekmesinde."
    return "Oyunda Hepsi sekmesinde."


def _formation_reason(c: Candidate, profile: TeamProfile) -> str:
    text = f"Yerleşim: {c.ip.summary}. {_source(c.system.ip, c.ip.key, c.system)} "
    if not c.asked:
        return text + _depth_reason(c.ip, profile)
    listed = ", ".join(f"{len(names)} {g}" for g, names in profile.starters.items())
    return text + f"Bu dizilişi sen seçtin. Kadronda ilk 11 seviyesinde {listed} var."


def _oop_short(c: Candidate, lineup: list[Assignment]) -> str:
    moves = sum(a.moves for a in lineup)
    if c.ip is c.oop:
        return "Aynı diziliş korunuyor, kimse yer değiştirmiyor."
    return f"{_cover(c.oop)} oyuncu topun arkasında kalıyor" + (f", {moves} oyuncu yer değiştiriyor." if moves else ".")


def _oop_reason(c: Candidate, lineup: list[Assignment], profile: TeamProfile) -> str:
    text = f"Yerleşim: {c.oop.summary}. {_source(c.system.oop, c.oop.key, c.system)} "
    if c.asked:
        text += "Bu dizilişi sen seçtin. "
    elif _cover_bonus(c.oop, profile) >= 0.1:
        if profile.relative["defending"] < 0:
            text += f"Savunma özelliklerin takımın gerisinde olduğu için {_cover(c.oop)} oyuncu topun arkasında kalıyor. "
        else:
            text += "Savunma özelliklerin güçlü olduğu için önde daha çok oyuncu bırakılıyor. "
    if c.ip is c.oop:
        return text + "İki fazda aynı diziliş kullanıldığı için kimse yer değiştirmiyor."
    moves = [f"{a.player} ({a.position_label} yerine {a.oop_label})" for a in lineup if a.moves]
    return text + f"Aynı 11 oyuncudan {len(moves)} tanesi yer değiştiriyor: {', '.join(moves)}."


def _rationale(c: Candidate) -> str:
    if c.asked:
        return f"Dizilişleri sen seçtin, sistem onlara ve kadrona göre belirlendi; ilk 11'in rollerine uyumu %{c.xi:.0f}."
    return f"Oyundaki 10 sistem içinde kadrona en uygun seçeneklerden biri; ilk 11'in rollerine uyumu %{c.xi:.0f}."


def _forced_note(tactic: Tactic, forced: Iterable[tuple[str, str]]) -> str:
    """Kesin oynayanların yeri ve uyumu; düşük uyum gizlenmez."""
    places = {a.player: a for a in tactic.lineup}
    placed = [f"{name} ({places[name].position_label}, %{places[name].score:.0f})" for name, _ in forced]
    if not placed:
        return ""
    low = [name for name, _ in forced if places[name].score < tactic.xi_score - WEAK_ZONE_MARGIN]
    text = f"{', '.join(placed)}."
    return text + (f" İlk 11 ortalamasının (%{tactic.xi_score:.0f}) belirgin gerisinde: {', '.join(low)}." if low else "")


def _far_moves(lineup: list[Assignment]) -> str:
    far = [f"{a.player} ({a.position_label} yerine {a.oop_label})" for a in lineup
           if familiarity([a.ip_slot.position], a.oop_slot.position) < NEAREST]
    if not far:
        return ""
    return f"Seçtiğin iki diziliş birbirine uzak. Top kaybedilince mevkisinden uzağa koşanlar: {', '.join(far)}."


def _star_note(lineup: list[Assignment], stars: Iterable[str]) -> str:
    """Yıldızların bu plandaki yeri; ilk 11'e giremeyen de yazılır."""
    places = {a.player: a.position_label for a in lineup}
    placed = [f"{name} ({places[name]})" for name in stars if name in places]
    out = [name for name in stars if name not in places]
    note = f"Hesapta ağırlığı yüksek oyuncular: {', '.join(placed)}." if placed else ""
    return f"{note} {', '.join(out)} ek puana rağmen ilk 11'e giremedi.".strip() if out else note


def _weak_reason(a: Assignment, player: dict, xi: float) -> str:
    """Oyuncunun puanını ilk 11 ortalamasının altına çeken şeyler: mevki, ayak ve rollerinin istediği düşük özellikler."""
    slots = ((IP, a.ip_role, a.ip_slot.position), (OOP, a.oop_role, a.oop_slot.position))
    away = [phase for phase, _, position in slots if familiarity(player["positions"], position) < 1]
    reasons = []
    if len(away) == 2:
        reasons.append("Asıl mevkisinde oynamıyor.")
    elif away:
        reasons.append(f"{'Topa sahipken' if away[0] == IP else 'Top rakipteyken'} asıl mevkisinin dışına çıkıyor.")
    elif player.get("main") and not {a.ip_slot.position, a.oop_slot.position}.intersection(player["main"]):
        reasons.append(f"Ana mevkisi {POSITION_LABELS[player['main'][0]]}.")
    if any(foot_factor(player.get("foot", ""), ROLES[role].foot, position) < 1 for _, role, position in slots):
        reasons.append("Kullandığı ayak rolüne ters.")
    share, loss = ip_share(a.ip_slot.position), {}
    for (phase, role, position), part in zip(slots, (share, 1 - share)):
        weights = ROLES[role].weights(phase, position)
        for attribute, weight in weights.items():
            if player[attribute] > 0:
                gap = xi / 5 - player[attribute]
                loss[attribute] = loss.get(attribute, 0.0) + part * weight * gap / sum(weights.values())
    worst = [k for k in sorted(loss, key=loss.__getitem__, reverse=True) if loss[k] > 0][:2]
    if worst:
        reasons.append(f"Puanını en çok {' ve '.join(f'{ATTRIBUTE_LABELS[k]} ({player[k]})' for k in worst)} düşürüyor.")
    return " ".join(reasons) or "Özelliklerinin bir kısmı dosyada yok."


def _weak_spots(lineup: list[Assignment], players: dict[str, dict], xi: float) -> list[WeakSpot]:
    """Bu planda uyumu ilk 11 ortalamasının belirgin gerisinde kalan mevkiler, en zayıfı başta. Mevkide birden çok
    oyuncu varsa en düşük uyumlusu yazılır."""
    spots: dict[str, WeakSpot] = {}
    for a in sorted(lineup, key=lambda a: a.score):
        if a.score < xi - WEAK_ZONE_MARGIN and a.position_label not in spots:
            spots[a.position_label] = WeakSpot(a.position_label, a.score, a.player, _weak_reason(a, players[a.player], xi))
    return list(spots.values())
