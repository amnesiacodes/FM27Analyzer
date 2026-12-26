"""Oyuncu rol puanları ve takım profili."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from .roles_config import IP, OOP, POSITION_LABELS, ROLES, familiarity, ip_share, roles_for

MIN_COVERAGE = 0.5  # rol ağırlığının en az yarısı biliniyorsa puan verilir
FOOT_PENALTY = 0.95
# Puan kaybı, mevkiler arası uzaklığın (1 - familiarity) katı olarak. Birincisi oynayamadığı mevki için, ikincisi
# oynayabildiği ama dosyadaki en iyi mevkisi olmayan yer için; ikincisi MAIN_LIMIT'i geçmez.
AWAY_PENALTY, MAIN_PENALTY, MAIN_LIMIT = 1.5, 0.3, 0.08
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
# Dizilişi belirleyen oyuncu grupları -> (mevkiler, dengeli bir kadroda beklenen ilk 11 seviyesinde oyuncu sayısı)
DEPTH_GROUPS: dict[str, tuple[frozenset[str], int]] = {
    "forvet": (frozenset({"ST"}), 2),
    "kanat": (frozenset({"AML", "AMR", "ML", "MR"}), 2),
    "10 numara": (frozenset({"AMC"}), 1),
    "merkez orta saha": (frozenset({"DM", "MC"}), 4),
}
SIDE_JOB = 0.5  # en iyi mevkisi başka grupta olan oyuncu, derinlik hesabında yarım oyuncudur
STARTER_MARGIN = 6  # en iyi 11 oyuncunun ortalamasına bu kadar yakın olan "ilk 11 seviyesinde" sayılır
WEAK_ZONE_MARGIN = 4  # bölge puanı takım ortalamasının bu kadar altındaysa "kalite düşük"
MAX_STARS = 3
STAR_SHARE = 0.8  # yıldız sayılmak için toplanabilecek işaret puanının en az bu kadarı


@dataclass
class TeamProfile:
    metrics: dict[str, float]
    relative: dict[str, float]  # takımın kendi seviyesine göre artı/eksi
    strengths: list[tuple[str, float, float]]  # (metrik, 0-100 değer, göreli fark)
    weaknesses: list[tuple[str, float, float]]
    zones: pd.DataFrame
    weak_zones: list[str]
    starters: dict[str, list[str]]  # grup -> o grupta ilk 11 seviyesinde oynayabilen oyuncular, iyiden kötüye
    depth: dict[str, float]  # grup -> aynı oyuncuların sayısı; en iyi mevkisi başka yerde olan SIDE_JOB kadar sayılır


@dataclass(frozen=True)
class RolePair:
    """Bir oyuncunun bir mevkideki iki rolü ve puanı (0-100)."""

    position: str
    ip: str
    oop: str
    score: float


def position_factor(player: Mapping, position: str) -> float:
    """Ana mevkisinde 1; oynayabildiği diğer mevkilerde biraz, oynayamadıklarında belirgin düşer.

    Dosyada en iyi mevki sütunu yoksa oynayabildiği her mevki ana mevki sayılır.
    """
    if position not in player["positions"]:
        return max(1 - AWAY_PENALTY * (1 - familiarity(player["positions"], position)), 0.05)
    main = player.get("main") or [position]
    return 1 - min(MAIN_PENALTY * (1 - familiarity(main, position)), MAIN_LIMIT)


def role_score(player: Mapping, role_name: str, phase: str, position: str) -> float:
    """0-100 uygunluk: ağırlıklı özellik ortalaması / 20, mevki aşinalığı ve ayak ile çarpılmış."""
    role = ROLES[role_name]
    weights = role.weights(phase, position)
    known = {a: w for a, w in weights.items() if player[a] > 0}
    if sum(known.values()) < MIN_COVERAGE * sum(weights.values()):
        return 0.0
    score = sum(player[a] * w for a, w in known.items()) / sum(known.values()) * 5
    score *= position_factor(player, position) * foot_factor(player.get("foot", ""), role.foot, position)
    return min(score, 100.0)


def best_pair(player: Mapping, position: str) -> RolePair:
    """Mevkide seçilebilen roller içinden her faz için en iyisini seçer."""
    scored = [
        max((role_score(player, role, phase, position), role) for role in roles_for(position, phase)) for phase in (IP, OOP)
    ]
    share = ip_share(position)
    total = share * scored[0][0] + (1 - share) * scored[1][0]
    return RolePair(position, scored[0][1], scored[1][1], round(total, 1))


def foot_factor(foot: str, preference: str, position: str) -> float:
    if not preference or foot not in {"L", "R"}:
        return 1.0
    same_side = foot == position[-1]
    return 1.0 if same_side == (preference == "same") else FOOT_PENALTY


def best_role(player: Mapping) -> RolePair:
    """Doğal mevkileri içinde en yüksek puan aldığı mevki ve rol ikilisi."""
    return max((best_pair(player, position) for position in player["positions"]), key=lambda pair: pair.score)


def rate_players(squad: pd.DataFrame) -> pd.DataFrame:
    """Kadroya en iyi mevki/rol/puan sütunlarını ekler ve puana göre sıralar."""
    rated = squad.copy()
    pairs = [best_role(p) for p in squad.to_dict("records")]
    rated[["best_position", "best_ip", "best_oop", "best_score"]] = [(p.position, p.ip, p.oop, p.score) for p in pairs]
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
                max(best_pair(p, pos).score for pos in positions.intersection(p["positions"]))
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


def starter_depth(rated: pd.DataFrame) -> dict[str, list[str]]:
    """Her grupta, oynayabildiği bir mevkide ilk 11 seviyesinde olan oyuncular.

    Seçenek bolluğu sayıldığı için ana mevkiye bakılmaz: 10 numara da oynayabilen bir merkez orta saha iki yerde sayılır.
    """
    players = [{**p, "main": []} for p in rated.to_dict("records")]
    needed = sum(sorted((best_role(p).score for p in players), reverse=True)[:11]) / min(len(players), 11) - STARTER_MARGIN
    result = {}
    for group, (positions, _) in DEPTH_GROUPS.items():
        scored = [
            (max(best_pair(p, position).score for position in positions.intersection(p["positions"])), p["name"])
            for p in players
            if positions.intersection(p["positions"])
        ]
        result[group] = [name for score, name in sorted(scored, key=lambda x: -x[0]) if score >= needed]
    return result


def group_depth(squad: pd.DataFrame, starters: dict[str, list[str]]) -> dict[str, float]:
    """Grup -> kadro derinliği. En iyi mevki sütunu yoksa herkes tam sayılır.

    Örneğin kanatta da oynayabilen bir 10 numara 10 numarada tam, kanatta yarım sayılır; yoksa yan mevkileri çok olan
    birkaç oyuncu dizilişi tek başına belirlerdi.
    """
    main = dict(zip(squad["name"], squad["main"])) if "main" in squad else {}
    return {
        group: sum(1.0 if not main.get(n) or DEPTH_GROUPS[group][0].intersection(main[n]) else SIDE_JOB for n in names)
        for group, names in starters.items()
    }


def star_shares(squad: pd.DataFrame) -> pd.Series:
    """Oyuncu -> takım için önemi (0-1).

    Oyundaki yetenek yıldızı (en yüksekse 2, yarım yıldız gerisi 1), maaş ve piyasa değeri (ilk üçteyse 1'er) ile
    "Yıldız Oyuncu" statüsü (1) toplanıp en yüksek toplama bölünür. Dosyada bunların en az ikisi yoksa herkes 0 alır.
    """
    points, possible, signals = pd.Series(0.0, index=squad.index), 0, 0
    if "ability" in squad and squad["ability"].nunique() > 1:
        gap = squad["ability"].max() - squad["ability"]
        points += 2.0 * (gap == 0) + 1.0 * ((gap > 0) & (gap <= 0.5))
        possible, signals = possible + 2, signals + 1
    for column in ("wage", "value"):
        if column in squad and squad[column].nunique() > 1:
            points += 1.0 * (squad[column] >= squad[column].nlargest(MAX_STARS).min())
            possible, signals = possible + 1, signals + 1
    if "star_status" in squad and squad["star_status"].any():
        points += 1.0 * squad["star_status"]
        possible, signals = possible + 1, signals + 1
    return points / possible if signals >= 2 else points * 0.0


def find_stars(squad: pd.DataFrame) -> list[str]:
    """Takımın yıldızları, en önemlisi başta. Önemi STAR_SHARE'in altında kalan yıldız sayılmaz."""
    share = star_shares(squad)
    order = share[share >= STAR_SHARE].sort_values(ascending=False, kind="stable").index[:MAX_STARS]
    return squad.loc[order, "name"].tolist()


def team_profile(squad: pd.DataFrame) -> TeamProfile:
    rated = rate_players(squad)
    core = rated.head(CORE_SIZE)
    metrics = {k: v for k, m in METRICS.items() if (v := _metric_value(core, m)) is not None}
    level = sum(v - METRICS[k].baseline for k, v in metrics.items()) / max(len(metrics), 1)
    relative = {k: round(v - METRICS[k].baseline - level, 1) for k, v in metrics.items()}
    ranked = sorted(metrics, key=relative.__getitem__, reverse=True)
    top, bottom = ranked[:3], ranked[3:][::-1][:3]
    zones = _zone_table(rated)
    starters = starter_depth(rated)
    return TeamProfile(
        metrics=metrics,
        relative=relative,
        strengths=[(METRICS[k].label, metrics[k], relative[k]) for k in top],
        weaknesses=[(METRICS[k].label, metrics[k], relative[k]) for k in bottom],
        zones=zones,
        weak_zones=[f"{r['Bölge']} ({r['Durum']})" for _, r in zones.iterrows() if r["Durum"] != "yeterli"],
        starters=starters,
        depth=group_depth(rated, starters),
    )
