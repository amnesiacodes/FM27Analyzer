"""İlk 11'i topa sahipken ve top rakipteyken olmak üzere iki sahada yan yana çizer."""
from __future__ import annotations

from matplotlib.figure import Figure
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
from matplotlib.patches import Arc, Circle, Rectangle

from .roles_config import IP, OOP, ROLES
from .tactic_engine import Assignment, Tactic

BACKGROUND, TURF, TURF_ALT = "#0E1512", "#143527", "#163B2B"
LINE, TRACK, ACCENT = "#5C8A75", "#2B5443", "#4FD18B"
INK, INK_SOFT, LABEL_BG = "#F3F8F5", "#B9CDC3", "#0B1A13"
W, H = 68.0, 105.0  # metre
RADIUS = 2.7
MAX_NAME = 15
PHASES = ((IP, "Topa Sahipken"), (OOP, "Top Rakipteyken"))
# Haritada yer açmak için uzun rol adlarının mevki kısmı kısaltılır: "Pres Yapan DOS" gibi.
_SHORT_WORDS = {
    "İç Koridorda Oynayan": "İç Koridor", "Geniş Alanda Oynayan": "Geniş Alan", "Geniş Bölgede Oynayan": "Geniş Bölge",
    "Dar Alanda Oynayan": "Dar Alan",
}
_SHORT = {
    "Defansif Orta Saha": "DOS", "Ofansif Orta Saha": "OOS", "Merkez Orta Saha": "OS", "Kanat Oyuncusu": "Kanat",
}


def short_name(name: str) -> str:
    """Uzun isimleri 'A. Soyad' biçimine indirir."""
    if len(name) <= MAX_NAME:
        return name
    parts = name.split()
    if len(parts) > 1:
        name = f"{parts[0][0]}. {parts[-1]}"
    return name if len(name) <= MAX_NAME else name[: MAX_NAME - 1] + "…"


def short_role(name: str) -> str:
    for long, short in _SHORT_WORDS.items():
        name = name.replace(long, short)
    for long, short in _SHORT.items():
        if name.endswith(" " + long):
            return name.removesuffix(long) + short
    return name


def _pitch(ax) -> None:
    for i in range(10):
        ax.add_patch(Rectangle((0, i * H / 10), W, H / 10, color=TURF if i % 2 else TURF_ALT, lw=0, zorder=0))
    style = {"fill": False, "ec": LINE, "lw": 1.3, "zorder": 1}
    ax.add_patch(Rectangle((0, 0), W, H, **style))
    ax.plot([0, W], [H / 2, H / 2], color=LINE, lw=1.3, zorder=1)
    ax.add_patch(Circle((W / 2, H / 2), 9.15, **style))
    for goal, inward in ((0, 1), (H, -1)):
        for width, depth in ((40.32, 16.5), (18.32, 5.5)):
            ax.add_patch(Rectangle(((W - width) / 2, goal if inward == 1 else goal - depth), width, depth, **style))
        ax.add_patch(Rectangle(((W - 7.32) / 2, goal), 7.32, -1.6 * inward, **style))
        start, end = (37, 143) if inward == 1 else (217, 323)
        ax.add_patch(Arc((W / 2, goal + 11 * inward), 18.3, 18.3, theta1=start, theta2=end, ec=LINE, lw=1.3, zorder=1))


def _player(ax, a: Assignment, phase: str) -> None:
    slot = a.slot(phase)
    x, y = slot.x / 100 * W, slot.y / 100 * H
    ax.add_patch(Circle((x, y), RADIUS, fc=LABEL_BG, ec=TRACK, lw=3, zorder=3))
    # Halkanın dolan kısmı uyum yüzdesidir.
    ax.add_patch(
        Arc((x, y), 2 * RADIUS, 2 * RADIUS, theta1=90 - 3.6 * a.score, theta2=90, ec=ACCENT, lw=3, zorder=4)
    )
    ax.text(x, y - 0.1, f"%{a.score:.0f}", color=INK, fontsize=10.5, fontweight="bold", ha="center", va="center", zorder=5)
    lines = [
        TextArea(short_name(a.player), textprops={"parse_math": False, "color": INK, "fontsize": 9.5, "fontweight": "bold"}),
        TextArea(short_role(ROLES[a.role(phase)].label(phase)), textprops={"color": INK_SOFT, "fontsize": 9.5}),
    ]
    label = AnnotationBbox(
        VPacker(children=lines, align="center", pad=0, sep=2.5), (x, y - RADIUS - 0.9), box_alignment=(0.5, 1),
        pad=0.3, bboxprops={"boxstyle": "round,pad=0.25", "fc": LABEL_BG, "ec": "none", "alpha": 0.88}, zorder=5,
    )
    label.set_gid("label")
    ax.add_artist(label)


def draw_tactic(tactic: Tactic, title: str = "") -> Figure:
    fig = Figure(figsize=(14.6, 11.6), facecolor=BACKGROUND)
    for left, (phase, label), formation in zip((0.01, 0.505), PHASES, (tactic.formation, tactic.oop_formation)):
        ax = fig.add_axes((left, 0.005, 0.485, 0.885))
        ax.set(xlim=(-1, W + 1), ylim=(-6, H + 2), aspect="equal")
        ax.axis("off")
        _pitch(ax)
        for assignment in tactic.lineup:
            _player(ax, assignment, phase)
        fig.text(left + 0.2425, 0.908, f"{label}: {formation.name}", color=INK, fontsize=14, fontweight="bold", ha="center",
                 va="center")
    heading = tactic.system.name
    fig.text(0.03, 0.962, f"{title}: {heading}" if title else heading, color=INK, fontsize=18, fontweight="bold", va="center")
    fig.text(0.97, 0.962, f"Toplam uyum %{tactic.score:.0f}", color=INK_SOFT, fontsize=13, ha="right", va="center")
    return fig
