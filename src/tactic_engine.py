"""Kadroya en uygun iki taktiği, ilk 11'i ve takım talimatlarını üretir."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from .analyzer import DEPTH_GROUPS, METRICS, TeamProfile, best_pair, team_profile
from .parser import ATTRIBUTE_GROUPS
from .roles_config import (
    FORMATIONS, PLAY_STYLES, POSITION_LABELS, ROLES, Formation, PlayStyle, Slot, familiarity,
)

# Toplam uyum = ilk 11 kalitesi + kadronun oyun sistemine uygunluğu + yedek kalitesi
XI_WEIGHT, STYLE_WEIGHT, DEPTH_WEIGHT = 0.70, 0.20, 0.10
# Takımın sisteme uygun yönleri ortalamasının üstündeyse sistem puanı ilk 11 puanının üstüne çıkar.
STYLE_GAIN = 2.0
# Plan B için: farklı yaklaşımlı bir taktik en iyi adaya bu kadar yakınsa tercih edilir.
CONTRAST_MARGIN = 2.0
# Kadro derinliği: grup -> (puan kazancı, dizilişlerde ortalama kullanım). İlk 11 seviyesinde fazladan oyuncu varsa
# o mevkiyi ortalamadan çok kullanan diziliş puan alır, az kullanan kaybeder.
DEPTH_RULES = {"forvet": (3.0, 1.5), "kanat/ofansif orta saha": (1.5, 1.5), "merkez orta saha": (1.5, 2.5)}
DEPTH_LIMIT = 4.0

IN_POSSESSION, TRANSITION, OUT_OF_POSSESSION = "Topa Sahipken", "Geçiş Oyununda", "Top Rakipteyken"


@dataclass(frozen=True)
class Assignment:
    slot: Slot
    player: str
    ip_role: str  # topa sahipken
    oop_role: str  # top rakipteyken
    score: float
    natural: bool

    @property
    def position_label(self) -> str:
        return POSITION_LABELS[self.slot.position]


@dataclass(frozen=True)
class Instruction:
    phase: str
    name: str
    value: str
    english: str  # oyundaki İngilizce karşılığı
    reason: str = ""  # kadro verisi yüzünden şablondan sapıldıysa nedeni


@dataclass(frozen=True)
class Mentality:
    value: str
    english: str
    reason: str


@dataclass(frozen=True)
class Tactic:
    formation: Formation
    system: PlayStyle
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


# --- İlk 11 ------------------------------------------------------------------------
def pick_lineup(players: list[dict], slots: tuple[Slot, ...]) -> list[Assignment]:
    """Toplam puanı en yüksek yapan dağılım. Bir oyuncu yalnızca bir mevkiye yazılır."""
    options = [[best_pair(p, s.position, s.ip, s.oop) for p in players] for s in slots]
    matrix = np.array([[pair.score for pair in row] for row in options])
    slot_idx, player_idx = linear_sum_assignment(matrix, maximize=True)
    result = []
    for i, j in zip(slot_idx, player_idx):
        pair, player, slot = options[i][j], players[j], slots[i]
        natural = familiarity(player["positions"], slot.position) == 1.0
        result.append(Assignment(slot, player["name"], pair.ip, pair.oop, pair.score, natural))
    return result


def _average(assignments: list[Assignment]) -> float:
    return sum(a.score for a in assignments) / 11


def _uses(formation: Formation, group: str) -> int:
    """Dizilişin gruptan kaç oyuncu kullandığı. Kanatsız dizilişte ofansif orta saha merkez oyuncusu sayılır."""
    positions = [slot.position for slot in formation.slots]
    if not any(p in _WIDE_ATTACK for p in positions):
        positions = ["MC" if p == "AMC" else p for p in positions]
    return sum(p in DEPTH_GROUPS[group][0] for p in positions)


def depth_effects(formation: Formation, profile: TeamProfile) -> dict[str, float]:
    """Grup -> puan. Çok iyi forveti olan kadroda çift forvetli diziliş artı, tek forvetli diziliş eksi alır."""
    effects = {}
    for group, (_, normal) in DEPTH_GROUPS.items():
        surplus = min(max((len(profile.starters[group]) - normal) / 2, -1.0), 1.0)
        gain, typical = DEPTH_RULES[group]
        effects[group] = gain * surplus * (_uses(formation, group) - typical)
    return effects


def evaluate(formation: Formation, squad: pd.DataFrame, profile: TeamProfile) -> Tactic:
    players = squad.to_dict("records")
    # Aynı isimli iki oyuncu karışmasın diye seçilenler sıra numarasıyla izlenir.
    indexed = [{**p, "name": i} for i, p in enumerate(players)]
    lineup = pick_lineup(indexed, formation.slots)
    used = {a.player for a in lineup}
    rest = [p for p in indexed if p["name"] not in used]
    bench = pick_lineup(rest, formation.slots) if rest else []

    def named(assignments: list[Assignment]) -> list[Assignment]:
        return [Assignment(**{**a.__dict__, "player": players[a.player]["name"]}) for a in assignments]

    xi, depth = _average(lineup), _average(bench)
    starters = squad.iloc[[a.player for a in lineup]].reset_index(drop=True)
    system = choose_system(formation, profile, lineup, starters)
    lean = _lean(system, profile)
    style = min(max(xi + STYLE_GAIN * lean, 0.0), 100.0)
    score = XI_WEIGHT * xi + STYLE_WEIGHT * style + DEPTH_WEIGHT * depth
    effects = depth_effects(formation, profile)
    bonus = min(max(sum(effects.values()), -DEPTH_LIMIT), DEPTH_LIMIT)
    lineup = named(lineup)
    mentality = choose_mentality(system, profile, xi)
    return Tactic(
        formation=formation,
        system=system,
        system_reason=_system_reason(system, profile),
        lineup=lineup,
        bench=named(bench),
        score=round(min(score + bonus, 100.0), 1),
        xi_score=round(xi, 1),
        style_score=round(style, 1),
        depth_score=round(depth, 1),
        depth_bonus=round(bonus, 1),
        mentality=mentality,
        instructions=build_instructions(system, lineup, starters, mentality),
        rationale=_rationale(formation, lineup, profile, effects, xi),
    )


def choose_tactics(squad: pd.DataFrame, profile: TeamProfile | None = None) -> tuple[Tactic, Tactic]:
    """(Plan A, Plan B) döndürür."""
    if len(squad) < 11:
        raise ValueError(f"Taktik kurmak için en az 11 oyuncu gerekiyor, dosyada {len(squad)} oyuncu okundu.")
    profile = profile or team_profile(squad)
    ranked = sorted((evaluate(f, squad, profile) for f in FORMATIONS), key=lambda t: t.score, reverse=True)
    plan_a, runner_up = ranked[0], ranked[1]
    contrast = [
        t for t in ranked[1:]
        if t.system.approach != plan_a.system.approach and runner_up.score - t.score <= CONTRAST_MARGIN
    ]
    return plan_a, (contrast[0] if contrast else runner_up)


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


def _playable(system: PlayStyle, profile: TeamProfile, lineup: list[Assignment], starters: pd.DataFrame) -> bool:
    """İlk 11 sistemin özündeki talimatları kaldırıyor mu? Eksik veri engel sayılmaz."""
    positions = [a.slot.position for a in lineup]
    outfield = starters[[p != "GK" for p in positions]]

    def at_least(limit: float, rows: pd.DataFrame, *attributes: str) -> bool:
        mean = _attr_mean(rows, *attributes)
        return mean is None or mean >= limit

    level = _attr_mean(outfield, *_OUTFIELD_ATTRIBUTES) or 0.0
    forwards = starters[[p == "ST" for p in positions]]
    wide = starters[[p in _LEFT + _RIGHT for p in positions]]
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


def choose_system(formation: Formation, profile: TeamProfile, lineup: list[Assignment],
                  starters: pd.DataFrame) -> PlayStyle:
    """Dizilişle oynanabilen ve ilk 11'in kaldırdığı sistemlerden kadronun güçlü yönlerine en uygunu."""
    options = [s for s in PLAY_STYLES if formation.key in s.shapes and _playable(s, profile, lineup, starters)]
    return max(options, key=lambda s: _lean(s, profile) + s.shapes[formation.key])


def _system_reason(system: PlayStyle, profile: TeamProfile) -> str:
    impact = {k: w * profile.relative[k] for k, w in system.needs.items() if k in profile.relative}
    helps = [k for k in sorted(impact, key=impact.__getitem__, reverse=True) if impact[k] > 0][:2]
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

    def mean(*keys: str) -> float:
        values = [profile.relative[k] for k in keys if k in profile.relative]
        return sum(values) / len(values) if values else 0.0

    if xi >= STRONG_XI:
        step += 1
        reasons.append(f"ilk 11 kalitesi yüksek (%{xi:.0f})")
    elif xi < WEAK_XI:
        step -= 1
        reasons.append(f"ilk 11 kalitesi düşük (%{xi:.0f})")
    lean = mean("finishing", "creativity") - mean("defending", "goalkeeping")
    if lean >= BALANCE_MARGIN:
        step += 1
        reasons.append("hücum savunmadan belirgin güçlü")
    elif lean <= -BALANCE_MARGIN:
        step -= 1
        reasons.append("savunma hücumdan belirgin güçlü")
    step = min(max(step, 0), len(_MENTALITIES) - 1)
    return Mentality(*_MENTALITIES[step], "; ".join(reasons) + ".")


def _mentality_step(mentality: Mentality) -> int:
    return [value for value, _ in _MENTALITIES].index(mentality.value)


# --- Takım talimatları -------------------------------------------------------------
# anahtar -> (faz, talimat adı, oyundaki İngilizce adı, {seçenek: (Türkçe, oyundaki İngilizce karşılığı)})
_FIELDS: dict[str, tuple[str, str, str, dict[str, tuple[str, str]]]] = {
    "passing": (IN_POSSESSION, "Pas Şekli", "Passing Directness", {
        "short": ("Daha Kısa", "Shorter"),
        "balanced": ("Dengeli", "Balanced"),
        "direct": ("Daha Direkt", "More Direct"),
    }),
    "tempo": (IN_POSSESSION, "Tempo", "Tempo", {
        "low": ("Daha Düşük", "Lower"),
        "standard": ("Standart", "Standard"),
        "high": ("Daha Yüksek", "Higher"),
    }),
    "width": (IN_POSSESSION, "Hücum Genişliği", "Attacking Width", {
        "narrow": ("Daha Dar", "Narrower"),
        "standard": ("Standart", "Standard"),
        "wide": ("Daha Geniş", "Wider"),
    }),
    "build_up": (IN_POSSESSION, "Oyun Kurma", "Build-Up Strategy", {
        "short": ("Presi Pasla Aş", "Play Through Press"),
        "mixed": ("Karışık", "Balanced"),
        "direct": ("Presin Üstünden Oyna", "Bypass Press"),
    }),
    "patience": (IN_POSSESSION, "Pas Sabrı", "Patience", {
        "box": ("Ceza Sahasına Paslaşarak Gir", "Work Ball Into Box"),
        "standard": ("Sabırlı Oyna / Standart", "Standard"),
        "early": ("Erken Orta Yap", "Hit Early Crosses"),
    }),
    "cross": (IN_POSSESSION, "Orta Şekli", "Crossing Style", {
        "low": ("Yerden Orta", "Low Crosses"),
        "balanced": ("Dengeli", "Balanced"),
        "high": ("Yüksek Orta", "High Crosses"),
    }),
    "shots": (IN_POSSESSION, "Uzaktan Şutlar", "Shots From Distance", {
        "more": ("Gördüğün Yerden Vur", "Encourage"),
        "standard": ("Standart", "Standard"),
        "less": ("Daha Az Şut Çek", "Discourage"),
    }),
    "dribble": (IN_POSSESSION, "Dripling", "Dribbling", {
        "more": ("Daha Fazla Dripling Yap", "Encourage"),
        "standard": ("Standart", "Standard"),
        "less": ("Daha Az Dripling Yap", "Discourage"),
    }),
    "support": (IN_POSSESSION, "Destek Koşuları", "Supporting Runs", {
        "left": ("Sol Kanattan Bindirme Yap", "Overlap Left"),
        "right": ("Sağ Kanattan Bindirme Yap", "Overlap Right"),
        "both": ("Sol ve Sağ Kanattan Bindirme Yap", "Overlap Both Flanks"),
        "inside": ("İç Koridordan Koşular (Underlap)", "Underlap Both Flanks"),
        "standard": ("Standart", "Balanced"),
    }),
    "focus": (IN_POSSESSION, "Oynanacak Bölge", "Progress Through", {
        "left": ("Sol Kanattan Oyna", "Left"),
        "right": ("Sağ Kanattan Oyna", "Right"),
        "middle": ("Merkezden Oyna", "Middle"),
        "flanks": ("Kanatları Kullan", "Both Flanks"),
        "standard": ("Standart", "Balanced"),
    }),
    "reception": (IN_POSSESSION, "Pas Karşılama", "Pass Reception", {
        "space": ("Boş Alanlara Pas At", "Pass Into Space"),
        "feet": ("Ayağa Pas İste", "Pass To Feet"),
        "standard": ("Standart", "Balanced"),
    }),
    "freedom": (IN_POSSESSION, "Maç İçi Serbestlik", "Creative Freedom", {
        "less": ("Daha Disiplinli Ol", "More Disciplined"),
        "standard": ("Standart", "Standard"),
        "more": ("Daha Yaratıcı Oyna", "More Expressive"),
    }),
    "time": (IN_POSSESSION, "Zaman Geçirme", "Time Wasting", {
        "less": ("Daha Az", "Less Often"),
        "standard": ("Bazen", "Standard"),
        "more": ("Daha Sık", "More Often"),
    }),
    "set_piece": (IN_POSSESSION, "Duran Top Kazanmaya Çalışmak", "Play For Set Pieces", {
        "yes": ("Evet (Duran Top Kazanmaya Çalış)", "Play For Set Pieces"),
        "no": ("Hayır (Standart)", "Standard"),
    }),
    "won": (TRANSITION, "Hücum Geçişi", "Attacking Transition", {
        "counter": ("Kontra Atağa Kalk", "Counter-Attack"),
        "standard": ("Standart", "Standard"),
        "hold": ("Dağılımı Koru", "Hold Shape"),
    }),
    "lost": (TRANSITION, "Savunma Geçişi", "Defensive Transition", {
        "press": ("Karşı Pres", "Counter-Press"),
        "standard": ("Standart", "Standard"),
        "regroup": ("Yerleş", "Regroup"),
    }),
    "gk_target": (TRANSITION, "Top Kalecideyken: Dağıtım Hedefi", "GK Distribution", {
        "short": ("Defans Oyuncularına Kısa Oyna", "Centre-Backs"),
        "mixed": ("Beklere Yuvarla", "Full-Backs"),
        "long": ("Hedef Forvete Uzun Oyna", "Target Forward"),
    }),
    "goal_kicks": (TRANSITION, "Top Kalecideyken: Aut Atışları", "Goal Kicks", {
        "short": ("Kısa Pasla Başla", "Short"),
        "mixed": ("Karışık", "Mixed"),
        "long": ("Uzun Oyna", "Long"),
    }),
    "gk_speed": (TRANSITION, "Top Kalecideyken: Oyuna Sokma Hızı", "GK Distribution (Speed)", {
        "slow": ("Tempoyu Düşür", "Slow Pace Down"),
        "standard": ("Standart", "Balanced"),
        "fast": ("Hızlı Başlat (Oyunu Hemen Kur)", "Distribute Quickly"),
    }),
    "engage": (OUT_OF_POSSESSION, "Pres Hattı", "Line of Engagement", {
        "high": ("Önde Pres", "High Press"),
        "mid": ("Orta Blok", "Mid Block"),
        "low": ("Alçak Blok", "Low Block"),
    }),
    "line": (OUT_OF_POSSESSION, "Savunma Hattı", "Defensive Line", {
        "low": ("Daha Geride", "Lower"),
        "standard": ("Standart", "Standard"),
        "high": ("Daha Önde", "Higher"),
    }),
    "offside": (OUT_OF_POSSESSION, "Savunma Hattı Hareketliliği", "Defensive Line Behaviour", {
        "trap": ("Ofsayt Taktiği / Öne Çık", "Step Up More"),
        "balanced": ("Standart", "Balanced"),
        "drop": ("Derine İnip Kademe Yap", "Drop Off More"),
    }),
    "press": (OUT_OF_POSSESSION, "Pres Şiddeti", "Trigger Press", {
        "less": ("Daha Az", "Less Often"),
        "balanced": ("Dengeli", "Balanced"),
        "more": ("Daha Sık", "More Often"),
    }),
    "trap": (OUT_OF_POSSESSION, "Pres Odağı", "Pressing Trap", {
        "outside": ("Dışarıya Yönlendir (Kenarlara Sıkıştır)", "Trap Outside"),
        "inside": ("İçeriye Yönlendir (Merkezde Sıkıştır)", "Trap Inside"),
        "standard": ("Standart", "Balanced"),
    }),
    "tackle": (OUT_OF_POSSESSION, "Topa Müdahale Ederken", "Tackling", {
        "ease": ("Topa Müdahale Etme / Ayakta Kal", "Stay On Feet"),
        "standard": ("Standart", "Standard"),
        "hard": ("Daha Sert Müdahale Et", "Get Stuck In"),
    }),
    "cross_def": (OUT_OF_POSSESSION, "Rakibe Orta Fırsatı", "Cross Engagement", {
        "stop": ("Ortaları Engelle", "Stop Crosses"),
        "standard": ("Standart", "Balanced"),
        "invite": ("Rakibe Orta Şansı Tanı", "Invite Crosses"),
    }),
    "gk_press": (OUT_OF_POSSESSION, "Rakip Kaleci Top Dağıtımı", "Short Goalkeeper Distribution", {
        "yes": ("Evet (Rakip Kalecinin Kısa Oynamasını Engelle)", "Yes"),
        "no": ("Hayır (Standart)", "No"),
    }),
}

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


def build_instructions(system: PlayStyle, lineup: list[Assignment], starters: pd.DataFrame,
                       mentality: Mentality) -> list[Instruction]:
    """Oyun sisteminin şablonundan başlar, özü dışındakileri ilk 11'e göre düzeltir, sonunda çelişenleri uyumlu yapar.

    `starters` lineup ile aynı sıradadır. "Takım seviyesi" ilk 11'in saha oyuncularının tüm özellik ortalamasıdır;
    yeni talimatlar ona göre kıyaslanır, böylece alt lig kadrosu her konuda "zayıf" sayılmaz.
    """
    chosen = {
        key: next(v for v in ("standard", "balanced", "mixed", "mid", "no") if v in values)
        for key, (*_, values) in _FIELDS.items()
    } | system.base
    reasons: dict[str, str] = {}
    positions = [a.slot.position for a in lineup]

    def group(*wanted: str) -> pd.DataFrame:
        return starters[[p in wanted for p in positions]]

    def change(key: str, value: str, reason: str) -> None:
        if chosen[key] != value and key not in system.core:
            chosen[key] = value
            reasons[key] = reason

    def rate(rows: pd.DataFrame, *attributes: str) -> tuple[float, float] | None:
        """(ortalama, takım seviyesinden farkı)"""
        mean = _attr_mean(rows, *attributes)
        return None if mean is None or level is None else (mean, mean - level)

    outfield = starters[[p != "GK" for p in positions]]
    keeper, backs, forwards, attackers = group("GK"), group("DC"), group("ST"), group(*_ATTACK)
    level = _attr_mean(outfield, *_OUTFIELD_ATTRIBUTES)
    step = _mentality_step(mentality)

    # Topa sahipken: pas ve oyun kurma
    passing = _attr_mean(outfield, "passing", "first_touch")
    if passing is not None and passing < 11.5 and chosen["passing"] == "short":
        why = f"İlk 11'in pas/ilk kontrol ortalaması {passing:.1f}."
        change("passing", "balanced", why)
        change("build_up", "mixed", why)
        change("gk_target", "mixed", why)
        change("goal_kicks", "mixed", why)
        change("patience", "standard", why)
    kicking = _attr_mean(keeper, "passing", "first_touch", "kicking")
    if kicking is not None and kicking < 9.5 and chosen["goal_kicks"] == "short":
        why = f"Kalecinin ayak/pas ortalaması {kicking:.1f}."
        change("gk_target", "mixed", why)
        change("goal_kicks", "mixed", why)

    # Topa sahipken: şut, dripling, serbestlik, pas karşılama
    if shooting := rate(group("MC", *_ATTACK), "long_shots"):
        why = f"Orta saha ve hücumun uzaktan şut ortalaması {shooting[0]:.1f}, takım seviyesi {level:.1f}."
        if shooting[1] >= 0.8 and not (chosen["patience"] == "box" and "patience" in system.core):
            change("shots", "more", why)
            change("patience", "standard", "Uzaktan şut teşvik edildiği için her atakta ceza sahasına girmek beklenmez.")
        elif shooting[1] <= -1.2:
            change("shots", "less", why)
    if carrying := rate(attackers, "dribbling", "agility", "pace"):
        why = f"Hücumcuların dripling/çeviklik/hız ortalaması {carrying[0]:.1f}, takım seviyesi {level:.1f}."
        if carrying[1] >= 2.0:
            change("dribble", "more", why)
        elif carrying[1] <= 0.3:
            change("dribble", "less", why)
    if ideas := rate(group("MC", *_ATTACK), "flair", "vision", "decisions"):
        why = f"Orta saha ve hücumun özel yetenek/vizyon/karar ortalaması {ideas[0]:.1f}, takım seviyesi {level:.1f}."
        if ideas[1] >= 1.0 and step >= _BALANCED:
            change("freedom", "more", why)
        elif ideas[1] <= -0.3 or (step < _BALANCED and ideas[1] < 1.0 and chosen["won"] != "counter"):
            change("freedom", "less", why if ideas[1] <= -0.3 else f"{mentality.value} zihniyet yerleşimi korumayı ister.")
    if speed := rate(attackers, "pace", "acceleration"):
        why = f"Hücumcuların hız ortalaması {speed[0]:.1f}, takım seviyesi {level:.1f}."
        if speed[1] >= 2.0 and chosen["passing"] != "short":
            change("reception", "space", why)
        elif chosen["passing"] == "short" or speed[1] <= 0.3:
            change("reception", "feet", why if speed[1] <= 0.3 else "Kısa pas oyununa uyuyor.")

    # Topa sahipken: oyunun yönü ve destek koşuları
    def quality(*wanted: str) -> float | None:
        scores = [a.score for a in lineup if a.slot.position in wanted]
        return sum(scores) / len(scores) if scores else None

    has_wings = any(p in _WIDE_ATTACK or p in ("WBL", "WBR") for p in positions)
    left, right, centre = quality(*_LEFT), quality(*_RIGHT), quality(*_CENTRE)
    why = f"Rol uyumu: sol kanat %{left:.0f}, merkez %{centre:.0f}, sağ kanat %{right:.0f}."
    if chosen["patience"] == "early" and "patience" in system.core:
        pass  # ortayla oynayan sistem oyunu merkeze daraltmaz
    elif not has_wings or centre - max(left, right) >= SIDE_MARGIN:
        change("focus", "middle", why if has_wings else "Dizilişte kanat oyuncusu yok, sayı üstünlüğü merkezde.")
    elif min(left, right) - centre >= SIDE_MARGIN:
        change("focus", "flanks", why)
    elif abs(left - right) >= SIDE_MARGIN:
        change("focus", "left" if left > right else "right", why)

    runners = {}
    for side, full_back, winger in (("left", "DL", ("ML", "AML")), ("right", "DR", ("MR", "AMR"))):
        engine_rate = rate(group(full_back), "pace", "stamina", "crossing")
        inside = any(a.slot.position == full_back and a.ip_role == "Inside Full-Back" for a in lineup)
        if engine_rate and engine_rate[1] >= 0.5 and not inside:
            runners[side] = engine_rate[0]
    if chosen["engage"] != "low" and step >= _BALANCED:
        hugging = [a for a in lineup if a.slot.position in _WIDE_ATTACK and a.ip_role in ("Winger", "Wide Midfielder")]
        backs_pass = rate(group("DL", "DR"), "passing", "first_touch", "off_the_ball")
        if len(hugging) == 2 and backs_pass and backs_pass[1] >= 0.5:
            change("support", "inside", f"Kanatlar çizgide kalıyor, beklerin pas/top kontrolü {backs_pass[0]:.1f}.")
        elif runners:
            side = "both" if len(runners) == 2 else next(iter(runners))
            change("support", side, f"Beklerin hız/dayanıklılık/orta ortalaması {sum(runners.values()) / len(runners):.1f}, "
                                    f"takım seviyesi {level:.1f}.")

    # Topa sahipken: ortalar ve duran top
    aerial = _attr_mean(forwards, "heading", "jumping")
    if aerial is not None and aerial >= 14:
        change("cross", "high", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")
    elif aerial is not None and aerial < 11.5:
        change("cross", "low", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")
    crossing = rate(group(*_LEFT, *_RIGHT), "crossing")
    if chosen["cross"] == "high" and chosen["patience"] == "standard" and chosen["focus"] != "middle" \
            and crossing and crossing[1] >= 0.5:
        change("patience", "early", f"Kanatların orta yapma ortalaması {crossing[0]:.1f}, forvetler havada güçlü.")
    taker = max(outfield["corners"].max(), outfield["free_kicks"].max())
    jumpers = rate(group("DC", "ST"), "heading", "jumping")
    if level is not None and jumpers and taker - level >= 2.5 and jumpers[1] >= 2.5:
        change("set_piece", "yes", f"En iyi duran topçu {taker}, stoper ve forvetlerin kafa/zıplama ortalaması {jumpers[0]:.1f}.")

    # Zihniyetin belirledikleri
    if step > _BALANCED:
        change("time", "less", f"{mentality.value} zihniyet skoru korumaya oynamaz.")
    elif step < _BALANCED and chosen["won"] != "counter":
        change("time", "more", f"{mentality.value} zihniyet skoru korumaya öncelik verir.")
        if chosen["tempo"] == "high":
            change("tempo", "standard", f"{mentality.value} zihniyet yüksek tempoyla çelişir.")

    # Top rakipteyken
    back_pace = _attr_mean(backs, "pace", "acceleration")
    if back_pace is not None and back_pace < 11:
        why = f"Stoperlerin hız ortalaması {back_pace:.1f}, arkada boşluk bırakmak riskli."
        if chosen["line"] == "high":
            change("line", "standard", why)
        if chosen["offside"] == "trap":
            change("offside", "balanced", why)
        elif chosen["line"] == "standard" and back_pace < 9:
            change("offside", "drop", why)
    engine = _attr_mean(outfield, "work_rate", "stamina")
    if engine is not None and engine < 12.5:
        why = f"İlk 11'in çalışkanlık/dayanıklılık ortalaması {engine:.1f}."
        if chosen["press"] == "more":
            change("press", "balanced", why)
        if chosen["lost"] == "press":
            change("lost", "standard", why)
        if chosen["engage"] == "high":
            change("engage", "mid", why)
    fighters = group("DC", "DR", "DL", "WBR", "WBL", "DM", "MC")
    tackling, calm = _attr_mean(fighters, "tackling", "aggression"), rate(fighters, "tackling", "decisions")
    if chosen["tackle"] == "standard":
        if tackling is not None and tackling >= 14 and chosen["press"] != "less":
            change("tackle", "hard", f"Savunma ve orta sahanın top kapma/agresiflik ortalaması {tackling:.1f}.")
        elif calm and calm[1] <= 0.3:
            change("tackle", "ease", f"Savunma ve orta sahanın top kapma/karar ortalaması {calm[0]:.1f}, faul riski yüksek.")
    if chosen["engage"] != "low":
        centre_wins = rate(group("DM", "MC"), "tackling", "work_rate")
        side_wins = rate(group("DL", "DR", "WBL", "WBR"), "tackling", "work_rate")
        if centre_wins and side_wins:
            why = f"Top kapma/çalışkanlık: merkez {centre_wins[0]:.1f}, kenarlar {side_wins[0]:.1f}."
            if sum(p in _CENTRE for p in positions) >= 4:
                change("trap", "inside", "Dizilişte merkezde dört oyuncu var, rakip kalabalığa çekilir.")
            elif centre_wins[0] - side_wins[0] >= 2:
                change("trap", "inside", why)
            elif side_wins[0] - centre_wins[0] >= 0.5 or chosen["engage"] == "high":
                change("trap", "outside", why)
    if in_air := rate(backs, "heading", "jumping"):
        why = f"Stoperlerin kafa/zıplama ortalaması {in_air[0]:.1f}, takım seviyesi {level:.1f}."
        if in_air[1] <= 2.0:
            change("cross_def", "stop", why)
        elif in_air[1] >= 3.5 and len(backs) == 3:
            change("cross_def", "invite", why)
    if chosen["engage"] == "high":
        change("gk_press", "yes", "Önde pres, rakip kaleciyi uzun oynamaya zorlar.")

    # Son uyum: birbiriyle çelişen talimat kalmasın
    if chosen["focus"] == "middle" and chosen["width"] == "wide":
        change("width", "standard", "Oyun merkeze yöneldiği için genişlik azaltıldı.")
    if chosen["focus"] == "middle" and chosen["patience"] == "early":
        change("patience", "standard", "Oyun merkeze yöneldiği için erken orta aranmaz.")
    if chosen["shots"] == "less" and chosen["patience"] == "standard" and chosen["passing"] == "short":
        change("patience", "box", "Uzaktan şut azaldığı için ceza sahasına pasla girilir.")
    if chosen["goal_kicks"] == "long":
        if not (rate(forwards, "heading", "jumping", "strength") or (0, 0))[1] >= 0.5:
            why = "Forvetler uzun topta güçlü değil."
            change("gk_target", "mixed", why)
            change("goal_kicks", "mixed", why)
    if chosen["time"] == "more" or chosen["won"] == "hold":
        change("gk_speed", "slow", "Zaman geçirme tercihiyle uyumlu." if chosen["time"] == "more" else "Dağılım korunurken acele edilmez.")
    elif chosen["won"] == "counter":
        change("gk_speed", "fast", "Kontra atak için top hızla oyuna girer.")

    return [
        Instruction(phase, name, values[chosen[key]][0], f"{english}: {values[chosen[key]][1]}", reasons.get(key, ""))
        for key, (phase, name, english, values) in _FIELDS.items()
    ]


# --- Gerekçe -----------------------------------------------------------------------
_SHAPE_WORDS = {
    "forvet": {1: "tek forvetli", 2: "çift forvetli"},
    "kanat/ofansif orta saha": {0: "kanat oyuncusu kullanmayan", 2: "iki kanatlı",
                                3: "üç ofansif oyunculu"},
    "merkez orta saha": {2: "ikili merkezli", 3: "üçlü merkezli", 4: "dört merkez oyunculu"},
}


def _depth_reason(formation: Formation, profile: TeamProfile, effects: dict[str, float]) -> str:
    """Kadro derinliğinin bu dizilişi nasıl etkilediği."""
    counts = {group: len(names) for group, names in profile.starters.items()}
    group = max(effects, key=lambda g: abs(effects[g]))
    effect, count = effects[group], counts[group]
    if abs(effect) < 0.5:
        listed = ", ".join(f"{n} {g}" for g, n in counts.items())
        return f"Kadro derinliği dengeli (ilk 11 seviyesinde {listed}); seçimi ilk 11 uyumu ve oyun sistemi belirledi."
    shape = f"{_SHAPE_WORDS[group][_uses(formation, group)]} {formation.shape}"
    few = count < DEPTH_GROUPS[group][1]
    if effect > 0:
        have = f"{'yalnızca ' if few else ''}{count} kaliteli {group} bulunduğu" if count else f"{group} bulunmadığı"
        return f"Kadroda ilk 11 seviyesinde {have} için {shape} öne çıktı (+{effect:.1f} puan)."
    have = f"{'yalnızca ' if few else ''}{count} kaliteli {group} var" if count else f"{group} yok"
    return (f"Kadroda ilk 11 seviyesinde {have}; {shape} bu yüzden {-effect:.1f} puan kaybetti ama ilk 11 uyumu ve "
            "oyun sistemiyle yine öne çıktı.")


def _rationale(formation: Formation, lineup: list[Assignment], profile: TeamProfile,
               effects: dict[str, float], xi: float) -> str:
    best, worst = max(lineup, key=lambda a: a.score), min(lineup, key=lambda a: a.score)
    parts = [formation.summary, _depth_reason(formation, profile, effects)]
    parts.append(
        f"İlk 11'in rol uyumu ortalama %{xi:.0f}; en iyi eşleşme {best.player} ({ROLES[best.ip_role].label}, %{best.score:.0f}), "
        f"en zayıf halka {worst.position_label} mevkisinde {worst.player} (%{worst.score:.0f})."
    )
    return " ".join(parts)
