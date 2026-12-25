"""Kadroya en uygun iki taktiği, ilk 11'i ve takım talimatlarını üretir."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from .analyzer import METRICS, TeamProfile, role_score, team_profile
from .roles_config import FORMATIONS, POSITION_LABELS, ROLES, Formation, Slot, familiarity

# Toplam uyum = ilk 11 kalitesi + kadronun tarza uygunluğu + yedek kalitesi
XI_WEIGHT, STYLE_WEIGHT, DEPTH_WEIGHT = 0.70, 0.20, 0.10
# Takımın tarza uygun yönleri ortalamasının üstündeyse tarz puanı ilk 11 puanının üstüne çıkar.
STYLE_GAIN = 2.0
# Plan B için: farklı yaklaşımlı bir taktik en iyi adaya bu kadar yakınsa tercih edilir.
CONTRAST_MARGIN = 2.0

IN_POSSESSION, TRANSITION, OUT_OF_POSSESSION = "Topa Sahipken", "Geçiş Oyununda", "Top Rakipteyken"


@dataclass(frozen=True)
class Assignment:
    slot: Slot
    player: str
    role_key: str
    duty: str
    score: float
    natural: bool

    @property
    def role(self) -> str:
        return ROLES[self.role_key].name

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
class Tactic:
    formation: Formation
    lineup: list[Assignment]
    bench: list[Assignment]
    score: float
    xi_score: float
    style_score: float
    depth_score: float
    instructions: list[Instruction]
    rationale: str


# --- İlk 11 ------------------------------------------------------------------------
def pick_lineup(players: list[dict], slots: tuple[Slot, ...]) -> list[Assignment]:
    """Toplam puanı en yüksek yapan dağılım. Bir oyuncu yalnızca bir mevkiye yazılır."""
    options = [
        [max(((role_score(p, r, d, s.position), r, d) for r, d in s.options), key=lambda o: o[0]) for p in players]
        for s in slots
    ]
    matrix = np.array([[o[0] for o in row] for row in options])
    slot_idx, player_idx = linear_sum_assignment(matrix, maximize=True)
    result = []
    for i, j in zip(slot_idx, player_idx):
        score, role_key, duty = options[i][j]
        player, slot = players[j], slots[i]
        natural = familiarity(player["positions"], slot.position) == 1.0
        result.append(Assignment(slot, player["name"], role_key, duty, score, natural))
    return result


def _average(assignments: list[Assignment]) -> float:
    return sum(a.score for a in assignments) / 11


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
    known = {k: w for k, w in formation.style.items() if k in profile.relative}
    lean = sum(profile.relative[k] * w for k, w in known.items()) / sum(known.values()) if known else 0.0
    style = min(max(xi + STYLE_GAIN * lean, 0.0), 100.0)
    score = XI_WEIGHT * xi + STYLE_WEIGHT * style + DEPTH_WEIGHT * depth
    starters = squad.iloc[[a.player for a in lineup]].reset_index(drop=True)
    lineup = named(lineup)
    return Tactic(
        formation=formation,
        lineup=lineup,
        bench=named(bench),
        score=round(score, 1),
        xi_score=round(xi, 1),
        style_score=round(style, 1),
        depth_score=round(depth, 1),
        instructions=build_instructions(formation, lineup, starters),
        rationale=_rationale(formation, lineup, profile, xi),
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
        if t.formation.approach != plan_a.formation.approach and runner_up.score - t.score <= CONTRAST_MARGIN
    ]
    return plan_a, (contrast[0] if contrast else runner_up)


# --- Takım talimatları -------------------------------------------------------------
_PASSING = {
    "short": ("Daha Kısa", "Passing Directness: Shorter"),
    "balanced": ("Dengeli", "Passing Directness: Balanced"),
    "direct": ("Daha Direkt", "Passing Directness: More Direct"),
}
_TEMPO = {
    "low": ("Daha Düşük", "Tempo: Lower"),
    "standard": ("Standart", "Tempo: Standard"),
    "high": ("Daha Yüksek", "Tempo: Higher"),
}
_WIDTH = {
    "narrow": ("Daha Dar", "Attacking Width: Narrower"),
    "standard": ("Standart", "Attacking Width: Standard"),
    "wide": ("Daha Geniş", "Attacking Width: Wider"),
}
_BUILD_UP = {
    "short": ("Presi Pasla Aş", "Build-Up Strategy: Play Through Press"),
    "mixed": ("Karışık", "Build-Up Strategy: Mixed"),
    "direct": ("Direkt Çık", "Build-Up Strategy: Direct"),
}
_CROSS = {
    "low": ("Yerden Orta", "Crossing Style: Low Crosses"),
    "balanced": ("Dengeli", "Crossing Style: Balanced"),
    "high": ("Yüksek Orta", "Crossing Style: High Crosses"),
}
_LOST = {
    "press": ("Karşı Pres", "Defensive Transition: Counter-Press"),
    "standard": ("Standart", "Defensive Transition: Standard"),
    "regroup": ("Yerleş", "Defensive Transition: Regroup"),
}
_WON = {
    "counter": ("Kontra Atak", "Attacking Transition: Counter-Attack"),
    "standard": ("Standart", "Attacking Transition: Standard"),
    "patient": ("Sabırlı Oyun Kur", "Attacking Transition: Patient Build-Up"),
}
_KEEPER = {
    "short": ("Kısa, stoperlere", "Goal Kicks: Short, GK Distribution Target: Centre-Backs"),
    "mixed": ("Karışık, beklere", "Goal Kicks: Mixed, GK Distribution Target: Full-Backs"),
    "long": ("Uzun, forvetlere", "Goal Kicks: Long, GK Distribution Target: Forwards"),
}
_LINE = {
    "low": ("Daha Geride", "Defensive Line: Deeper"),
    "standard": ("Standart", "Defensive Line: Standard"),
    "high": ("Daha Önde", "Defensive Line: Higher"),
}
_ENGAGE = {
    "high": ("Önde Pres", "Line of Engagement: High Press"),
    "mid": ("Orta Blok", "Line of Engagement: Mid Block"),
    "low": ("Alçak Blok", "Line of Engagement: Low Block"),
}
_PRESS = {
    "less": ("Daha Az", "Trigger Press: Less Often"),
    "balanced": ("Dengeli", "Trigger Press: Balanced"),
    "more": ("Daha Sık", "Trigger Press: More Often"),
}
_OFFSIDE = {
    "trap": ("Ofsayt Taktiği", "Defensive Line Behaviour: Offside Trap"),
    "balanced": ("Dengeli", "Defensive Line Behaviour: Balanced"),
}
_TACKLE = {
    "ease": ("Ayakta Kal", "Tackling: Ease Off"),
    "standard": ("Standart", "Tackling: Standard"),
    "hard": ("Sert Gir", "Tackling: Aggressive"),
}

# (faz, talimat adı, değer sözlüğü)
_FIELDS = {
    "passing": (IN_POSSESSION, "Pas Şekli", _PASSING),
    "tempo": (IN_POSSESSION, "Tempo", _TEMPO),
    "width": (IN_POSSESSION, "Hücum Genişliği", _WIDTH),
    "build_up": (IN_POSSESSION, "Oyun Kurma", _BUILD_UP),
    "cross": (IN_POSSESSION, "Orta Şekli", _CROSS),
    "lost": (TRANSITION, "Top Kaybedilince", _LOST),
    "won": (TRANSITION, "Top Kazanılınca", _WON),
    "keeper": (TRANSITION, "Kaleci Dağıtımı", _KEEPER),
    "engage": (OUT_OF_POSSESSION, "Pres Hattı", _ENGAGE),
    "line": (OUT_OF_POSSESSION, "Savunma Hattı", _LINE),
    "press": (OUT_OF_POSSESSION, "Pres Şiddeti", _PRESS),
    "offside": (OUT_OF_POSSESSION, "Hat Davranışı", _OFFSIDE),
    "tackle": (OUT_OF_POSSESSION, "Müdahale", _TACKLE),
}

_BASE = {
    "4231": dict(passing="short", tempo="high", width="standard", build_up="short", cross="balanced", lost="press",
                 won="counter", keeper="short", engage="high", line="high", press="more", offside="trap",
                 tackle="standard"),
    "433": dict(passing="short", tempo="standard", width="wide", build_up="short", cross="balanced", lost="press",
                won="standard", keeper="short", engage="high", line="high", press="balanced", offside="trap",
                tackle="standard"),
    "442": dict(passing="direct", tempo="high", width="standard", build_up="direct", cross="balanced",
                lost="regroup", won="counter", keeper="long", engage="mid", line="standard", press="balanced",
                offside="balanced", tackle="standard"),
    "352": dict(passing="balanced", tempo="standard", width="wide", build_up="mixed", cross="balanced",
                lost="standard", won="standard", keeper="mixed", engage="mid", line="standard", press="balanced",
                offside="balanced", tackle="standard"),
    "5212": dict(passing="direct", tempo="standard", width="narrow", build_up="direct", cross="balanced",
                 lost="regroup", won="counter", keeper="long", engage="low", line="low", press="less",
                 offside="balanced", tackle="ease"),
}


def _attr_mean(rows: pd.DataFrame, *attributes: str) -> float | None:
    values = rows[list(attributes)]
    mean = values.where(values > 0).stack().mean()
    return None if pd.isna(mean) else float(mean)


def build_instructions(formation: Formation, lineup: list[Assignment], starters: pd.DataFrame) -> list[Instruction]:
    """Şablondan başlar, ilk 11'in özellikleri kaldırmıyorsa düzeltir. `starters` lineup ile aynı sıradadır."""
    chosen = dict(_BASE[formation.key])
    reasons: dict[str, str] = {}

    def group(*positions: str) -> pd.DataFrame:
        return starters[[a.slot.position in positions for a in lineup]]

    def change(key: str, value: str, reason: str) -> None:
        if chosen[key] != value:
            chosen[key] = value
            reasons[key] = reason

    outfield = starters[[a.slot.position != "GK" for a in lineup]]
    keeper, backs, forwards = group("GK"), group("DC"), group("ST")

    passing = _attr_mean(outfield, "passing", "first_touch")
    if passing is not None and passing < 11.5 and chosen["passing"] == "short":
        why = f"İlk 11'in pas/ilk kontrol ortalaması {passing:.1f}."
        change("passing", "balanced", why)
        change("build_up", "mixed", why)
        change("keeper", "mixed", why)

    kicking = _attr_mean(keeper, "passing", "first_touch", "kicking")
    if kicking is not None and kicking < 9.5 and chosen["keeper"] == "short":
        change("keeper", "mixed", f"Kalecinin ayak/pas ortalaması {kicking:.1f}.")

    back_pace = _attr_mean(backs, "pace", "acceleration")
    if back_pace is not None and back_pace < 11 and chosen["line"] == "high":
        why = f"Stoperlerin hız ortalaması {back_pace:.1f}, arkada boşluk bırakmak riskli."
        change("line", "standard", why)
        change("offside", "balanced", why)

    engine = _attr_mean(outfield, "work_rate", "stamina")
    if engine is not None and engine < 12.5:
        why = f"İlk 11'in çalışkanlık/dayanıklılık ortalaması {engine:.1f}."
        if chosen["press"] == "more":
            change("press", "balanced", why)
        if chosen["lost"] == "press":
            change("lost", "standard", why)
        if chosen["engage"] == "high":
            change("engage", "mid", why)

    aerial = _attr_mean(forwards, "heading", "jumping")
    if aerial is not None and aerial >= 14:
        change("cross", "high", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")
    elif aerial is not None and aerial < 11.5:
        change("cross", "low", f"Santrafor(lar)ın kafa/zıplama ortalaması {aerial:.1f}.")

    tackling = _attr_mean(group("DC", "DR", "DL", "WBR", "WBL", "DM", "MC"), "tackling", "aggression")
    if tackling is not None and tackling >= 14 and chosen["tackle"] == "standard":
        change("tackle", "hard", f"Savunma ve orta sahanın top kapma/agresiflik ortalaması {tackling:.1f}.")

    return [
        Instruction(phase, name, *values[chosen[key]], reasons.get(key, ""))
        for key, (phase, name, values) in _FIELDS.items()
    ]


# --- Gerekçe -----------------------------------------------------------------------
def _rationale(formation: Formation, lineup: list[Assignment], profile: TeamProfile, xi: float) -> str:
    impact = {k: w * profile.relative[k] for k, w in formation.style.items() if k in profile.relative}
    helps = [k for k in sorted(impact, key=impact.__getitem__, reverse=True) if impact[k] > 0][:2]
    hurts = min(impact, key=impact.__getitem__, default=None)

    def show(key: str) -> str:
        return f"{METRICS[key].label} ({profile.metrics[key]:.0f}/100)"

    best, worst = max(lineup, key=lambda a: a.score), min(lineup, key=lambda a: a.score)
    parts = [formation.summary]
    support = f"Kadronun bu tarza en çok katkı veren yönü {' ve '.join(map(show, helps))}" if helps else ""
    risk = f"dikkat isteyen yönü {show(hurts)}" if hurts and impact[hurts] < 0 else ""
    if support or risk:
        text = "; ".join(filter(None, (support, risk if support else f"Bu tarzın kadroda {risk}")))
        parts.append(text + ".")
    parts.append(
        f"İlk 11'in rol uyumu ortalama %{xi:.0f}; en iyi eşleşme {best.player} ({best.role}, %{best.score:.0f}), "
        f"en zayıf halka {worst.position_label} mevkisinde {worst.player} (%{worst.score:.0f})."
    )
    return " ".join(parts)
