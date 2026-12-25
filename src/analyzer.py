"""Oyuncu rol puanları ve takım profili."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from .roles_config import POSITION_LABELS, POSITION_ROLES, ROLES, familiarity

MIN_COVERAGE = 0.5  # rol ağırlığının en az yarısı biliniyorsa puan verilir
FOOT_PENALTY = 0.95
CORE_SIZE = 22  # takım profili en iyi 22 oyuncudan çıkar; kalabalık genç kadrosu ortalamayı bozmasın

_DEFENDERS = {"DR", "DC", "DL", "WBR", "WBL", "DM"}
_ATTACKERS = {"AMR", "AMC", "AML", "ST"}
_OUTFIELD = set(POSITION_LABELS) - {"GK"}


@dataclass(frozen=True)
class Metric:
    label: str
    attributes: tuple[str, ...]
    positions: frozenset[str]
    baseline: float  # dengeli bir kadroda metriğin takım ortalamasından doğal sapması


def _metric(label: str, attributes: str, positions: set[str], baseline: float) -> Metric:
    return Metric(label, tuple(attributes.split()), frozenset(positions), baseline)


# Her metrik, o işi sahada yapan mevkilerden ölçülür (bitiricilik stoperden ölçülmez).
# Stoperin markajı her takımda takımın genel pas ortalamasından yüksektir; bu doğal fark
# `baseline` ile düşülmezse her kadro "savunmada güçlü, pasta zayıf" görünür. Değerler
# dengeli kurgulanmış 60 sentetik kadronun ortalamasıdır, resmi veri değildir.
METRICS: dict[str, Metric] = {
    "pace": _metric("Hız / Çabukluk", "pace acceleration agility", _OUTFIELD, -3.4),
    "technique": _metric("Pas / Vizyon", "passing vision first_touch", _OUTFIELD, -4.1),
    "creativity": _metric("Yaratıcılık / Bire Bir", "dribbling flair technique", _ATTACKERS | {"MR", "ML", "MC"}, -2.2),
    "work": _metric("Çalışkanlık / Dayanıklılık", "work_rate stamina teamwork", _OUTFIELD, -0.8),
    "aerial": _metric("Hava Hakimiyeti", "jumping heading strength", {"DC", "ST"}, -0.2),
    "finishing": _metric("Bitiricilik", "finishing composure off_the_ball", _ATTACKERS, 1.4),
    "defending": _metric("Savunma Gücü", "tackling marking positioning", _DEFENDERS, 4.1),
    "mentality": _metric("Karar Verme / Konsantrasyon", "decisions concentration anticipation", _OUTFIELD, -2.1),
    "goalkeeping": _metric("Kalecilik", "reflexes handling one_on_ones positioning", {"GK"}, 7.3),
}

# bölge -> (mevkiler, ilk 11'de gereken, rotasyonla birlikte gereken)
ZONES: dict[str, tuple[set[str], int, int]] = {
    "Kaleci": ({"GK"}, 1, 2),
    "Sağ bek": ({"DR", "WBR"}, 1, 2),
    "Stoper": ({"DC"}, 2, 4),
    "Sol bek": ({"DL", "WBL"}, 1, 2),
    "Orta saha": ({"DM", "MC"}, 3, 5),
    "Sağ kanat": ({"AMR", "MR"}, 1, 2),
    "Sol kanat": ({"AML", "ML"}, 1, 2),
    "Santrafor": ({"ST"}, 1, 3),
}
WEAK_ZONE_MARGIN = 4  # bölge puanı takım ortalamasının bu kadar altındaysa "kalite düşük"


@dataclass
class TeamProfile:
    metrics: dict[str, float]
    relative: dict[str, float]  # takımın kendi seviyesine göre artı/eksi
    strengths: list[tuple[str, float, float]]  # (metrik, 0-100 değer, göreli fark)
    weaknesses: list[tuple[str, float, float]]
    zones: pd.DataFrame
    weak_zones: list[str]


def role_score(player: Mapping, role_key: str, duty: str, position: str | None = None) -> float:
    """0-100 uygunluk: ağırlıklı özellik ortalaması / 20. `position` verilirse mevki aşinalığı da katılır."""
    role = ROLES[role_key]
    weights = role.weights(duty)
    known = {a: w for a, w in weights.items() if player[a] > 0}
    if sum(known.values()) < MIN_COVERAGE * sum(weights.values()):
        return 0.0
    score = sum(player[a] * w for a, w in known.items()) / sum(known.values()) * 5
    if position:
        score *= familiarity(player["positions"], position) * _foot_factor(player.get("foot", ""), role.foot, position)
    return round(min(score, 100.0), 1)


def _foot_factor(foot: str, preference: str, position: str) -> float:
    if not preference or foot not in {"L", "R"}:
        return 1.0
    same_side = foot == position[-1]
    return 1.0 if same_side == (preference == "same") else FOOT_PENALTY


def best_role(player: Mapping) -> tuple[str, str, str, float]:
    """Doğal mevkilerindeki en yüksek puanlı (mevki, rol, görev, puan)."""
    options = [
        (position, role_key, duty, role_score(player, role_key, duty, position))
        for position in player["positions"]
        for role_key in POSITION_ROLES[position]
        for duty in ROLES[role_key].duties
    ]
    return max(options, key=lambda o: o[3])


def rate_players(squad: pd.DataFrame) -> pd.DataFrame:
    """Kadroya en iyi mevki/rol/görev/puan sütunlarını ekler ve puana göre sıralar."""
    rated = squad.copy()
    rated[["best_position", "best_role", "best_duty", "best_score"]] = [
        best_role(p) for p in squad.to_dict("records")
    ]
    return rated.sort_values("best_score", ascending=False, kind="stable").reset_index(drop=True)


def _plays(squad: pd.DataFrame, positions: set[str] | frozenset[str]) -> pd.DataFrame:
    return squad[[bool(positions.intersection(p)) for p in squad["positions"]]]


def _metric_value(squad: pd.DataFrame, metric: Metric) -> float | None:
    values = _plays(squad, metric.positions)[list(metric.attributes)]
    mean = values.where(values > 0).stack().mean()
    return None if pd.isna(mean) else round(float(mean) * 5, 1)


def zone_depth(squad: pd.DataFrame) -> pd.DataFrame:
    """Özellik gerektirmeden, yalnızca mevkilere bakarak bölge derinliği."""
    rows = []
    for zone, (positions, _, wanted) in ZONES.items():
        names = _plays(squad, positions)["name"].tolist()
        status = "derinlik az" if len(names) < wanted else "yeterli"
        rows.append({"Bölge": zone, "Oyuncu": len(names), "Gereken": wanted, "Durum": status, "Kimler": ", ".join(names)})
    return pd.DataFrame(rows)


def _zone_table(rated: pd.DataFrame) -> pd.DataFrame:
    players = rated.to_dict("records")
    rows = []
    for zone, (positions, starters, wanted) in ZONES.items():
        scores = sorted(
            (
                max(
                    role_score(p, r, d, pos)
                    for pos in positions.intersection(p["positions"])
                    for r in POSITION_ROLES[pos]
                    for d in ROLES[r].duties
                )
                for p in players
                if positions.intersection(p["positions"])
            ),
            reverse=True,
        )[:starters]
        count = len(_plays(rated, positions))
        quality = round(sum(scores) / starters, 1)
        rows.append({"Bölge": zone, "Oyuncu": count, "Gereken": wanted, "As Kalite": quality})
    table = pd.DataFrame(rows)
    average = table["As Kalite"].mean()

    def status(row: pd.Series) -> str:
        issues = []
        if row["Oyuncu"] < row["Gereken"]:
            issues.append("derinlik az")
        if row["As Kalite"] < average - WEAK_ZONE_MARGIN:
            issues.append("kalite geride")
        return ", ".join(issues) or "yeterli"

    table["Durum"] = table.apply(status, axis=1)
    return table


def team_profile(squad: pd.DataFrame) -> TeamProfile:
    rated = rate_players(squad)
    core = rated.head(CORE_SIZE)
    metrics = {k: v for k, m in METRICS.items() if (v := _metric_value(core, m)) is not None}
    level = sum(v - METRICS[k].baseline for k, v in metrics.items()) / max(len(metrics), 1)
    relative = {k: round(v - METRICS[k].baseline - level, 1) for k, v in metrics.items()}
    ranked = sorted(metrics, key=relative.__getitem__, reverse=True)
    top, bottom = ranked[:3], ranked[3:][::-1][:3]
    zones = _zone_table(rated)
    return TeamProfile(
        metrics=metrics,
        relative=relative,
        strengths=[(METRICS[k].label, metrics[k], relative[k]) for k in top],
        weaknesses=[(METRICS[k].label, metrics[k], relative[k]) for k in bottom],
        zones=zones,
        weak_zones=[f"{r['Bölge']} ({r['Durum']})" for _, r in zones.iterrows() if r["Durum"] != "yeterli"],
    )
