"""İlk 11'i koyu temalı dikey saha üzerinde çizer."""
from __future__ import annotations

from matplotlib.figure import Figure
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
from matplotlib.patches import Arc, Circle, Rectangle

from .roles_config import ROLES
from .tactic_engine import Assignment, Tactic

BACKGROUND, TURF, TURF_ALT = "#0E1512", "#143527", "#163B2B"
LINE, TRACK, ACCENT = "#5C8A75", "#2B5443", "#4FD18B"
INK, INK_SOFT, LABEL_BG = "#F3F8F5", "#B9CDC3", "#0B1A13"
W, H = 68.0, 105.0  # metre
RADIUS = 2.7
MAX_NAME = 15
IP_MARK, OOP_MARK = "▲", "▼"
# Haritada yer açmak için uzun rol adlarının mevki kısmı kısaltılır: "Pres Yapan DOS" gibi.
_SHORT = {
    "Defansif Orta Saha": "DOS", "Merkez Orta Saha": "OS", "Kanat Oyuncusu": "Kanat",
    "Defensive Midfielder": "DM", "Central Midfielder": "CM", "Attacking Midfielder": "AM", "Wide Midfielder": "WM",
    "Centre Forward": "CF", "Centre-Back": "CB", "Wing-Back": "WB", "Goalkeeper": "GK",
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


def _player(ax, a: Assignment) -> None:
    x, y = a.slot.x / 100 * W, a.slot.y / 100 * H
    ax.add_patch(Circle((x, y), RADIUS, fc=LABEL_BG, ec=TRACK, lw=3, zorder=3))
    # Halkanın dolan kısmı uyum yüzdesidir.
    ax.add_patch(
        Arc((x, y), 2 * RADIUS, 2 * RADIUS, theta1=90 - 3.6 * a.score, theta2=90, ec=ACCENT, lw=3, zorder=4)
    )
    ax.text(x, y - 0.1, f"%{a.score:.0f}", color=INK, fontsize=10.5, fontweight="bold", ha="center", va="center", zorder=5)
    lines = [
        TextArea(short_name(a.player), textprops={"color": INK, "fontsize": 10.5, "fontweight": "bold"}),
        TextArea(f"{IP_MARK} {short_role(ROLES[a.ip_role].label)}", textprops={"color": INK_SOFT, "fontsize": 9}),
        TextArea(f"{OOP_MARK} {short_role(ROLES[a.oop_role].label)}", textprops={"color": INK_SOFT, "fontsize": 9}),
    ]
    label = AnnotationBbox(
        VPacker(children=lines, align="center", pad=0, sep=2.5), (x, y - RADIUS - 0.9), box_alignment=(0.5, 1),
        pad=0.3, bboxprops={"boxstyle": "round,pad=0.25", "fc": LABEL_BG, "ec": "none", "alpha": 0.88}, zorder=5,
    )
    label.set_gid("label")
    ax.add_artist(label)


def draw_tactic(tactic: Tactic, title: str = "") -> Figure:
    fig = Figure(figsize=(7.4, 11.2), facecolor=BACKGROUND)
    ax = fig.add_axes((0.02, 0.01, 0.96, 0.93))
    ax.set(xlim=(-1, W + 1), ylim=(-7.5, H + 2), aspect="equal")
    ax.axis("off")
    _pitch(ax)
    for assignment in tactic.lineup:
        _player(ax, assignment)
    heading = f"{tactic.formation.shape}  {tactic.formation.title}"
    fig.text(0.05, 0.965, f"{title}: {heading}" if title else heading, color=INK, fontsize=16, fontweight="bold", va="center")
    fig.text(0.95, 0.965, f"Toplam uyum %{tactic.score:.0f}", color=INK_SOFT, fontsize=12, ha="right", va="center")
    fig.text(0.5, 0.012, f"{IP_MARK} Topa sahipken     {OOP_MARK} Top rakipteyken", color=INK_SOFT, fontsize=10, ha="center")
    return fig
