"""İlk 11'i topa sahipken ve top rakipteyken olmak üzere iki sahada çizer: ekran için ayrı SVG, indirmek için tek PNG."""
from __future__ import annotations

import io

import matplotlib
from matplotlib.figure import Figure
from matplotlib.font_manager import get_font_names
from matplotlib.offsetbox import AnnotationBbox, TextArea, VPacker
from matplotlib.patches import Arc, Circle, Rectangle

from .roles_config import IP, OOP, ROLES, Slot
from .tactic_engine import Assignment, Tactic

BACKGROUND, FRAME, TURF, TURF_ALT = "#08090a", "#101112", "#0b0c0d", "#0f1011"
LINE, TRACK, ACCENT, WEAK = "#34363b", "#2b2d31", "#f7f8f8", "#8fbfff"
INK, INK_SOFT, LABEL_BG = "#f7f8f8", "#a3a8b1", "#0b0c0d"
W, H = 68.0, 80.0  # saha ekrana sığsın diye boyu gerçeğinden (105) kısa
RADIUS = 2.75
PITCH_SIZE = (5.7, 6.7)  # tek sahanın inç ölçüsü
ASPECT = PITCH_SIZE[0] / PITCH_SIZE[1]
# Arial (Linux'ta Liberation Sans) dar olduğu için yazılar daha büyük sığar; bulunamazsa matplotlib'in kendi yazı tipi kalır.
FONTS = [name for name in ("Arial", "Liberation Sans") if name in get_font_names()] + ["DejaVu Sans"]
NAME_SIZE, ROLE_SIZE = (10.5, 9.5) if len(FONTS) > 1 else (9.2, 8.2)
MAX_NAME, MAX_ROLE = 15, 24
MAX_STOPPER_ROLE = 17  # üçlü savunmada stoperler yan yana sıkışır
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


def two_lines(role: str, limit: int) -> str:
    """Uzun rol adını yanındaki oyuncuya taşmasın diye en dengeli yerinden ikiye böler."""
    if len(role) <= limit:
        return role
    words = role.split()
    splits = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return "\n".join(min(splits, key=lambda pair: max(map(len, pair)))) if splits else role


def _pitch(ax) -> None:
    for i in range(10):
        ax.add_patch(Rectangle((0, i * H / 10), W, H / 10, color=TURF if i % 2 else TURF_ALT, lw=0, zorder=0))
    style = {"fill": False, "ec": LINE, "lw": 1.1, "zorder": 1}
    ax.add_patch(Rectangle((0, 0), W, H, **style))
    ax.plot([0, W], [H / 2, H / 2], color=LINE, lw=1.1, zorder=1)
    ax.add_patch(Circle((W / 2, H / 2), 9.15, **style))
    for goal, inward in ((0, 1), (H, -1)):
        for width, depth in ((40.32, 13.0), (18.32, 4.5)):
            ax.add_patch(Rectangle(((W - width) / 2, goal if inward == 1 else goal - depth), width, depth, **style))
        ax.add_patch(Rectangle(((W - 7.32) / 2, goal), 7.32, -1.6 * inward, **style))
        start, end = (37, 143) if inward == 1 else (217, 323)
        ax.add_patch(Arc((W / 2, goal + 8 * inward), 18.3, 18.3, theta1=start, theta2=end, ec=LINE, lw=1.1, zorder=1))


def _place(slot: Slot) -> tuple[float, float]:
    """Yerin sahadaki noktası. Kanat bek ve üçlü savunmanın kenar stoperleri, etiketler değmesin diye azıcık kaydırılır."""
    x, y = slot.x, slot.y
    if slot.position in ("WBL", "WBR"):
        y -= 1.2
    elif slot.position == "DC" and slot.x in (25, 75):
        x, y = x + (1.5 if x > 50 else -1.5), y - 0.7
    return x / 100 * W, y / 100 * H


def _player(ax, a: Assignment, phase: str, weak: bool) -> None:
    slot = a.slot(phase)
    x, y = _place(slot)
    ax.add_patch(Circle((x, y), RADIUS, fc=LABEL_BG, ec=TRACK, lw=2.2, zorder=3))
    # Halkanın dolan kısmı uyum yüzdesidir.
    ax.add_patch(
        Arc((x, y), 2 * RADIUS, 2 * RADIUS, theta1=90 - 3.6 * a.score, theta2=90, ec=WEAK if weak else ACCENT, lw=2.2, zorder=4)
    )
    ax.text(x, y - 0.1, f"%{a.score:.0f}", color=INK, fontsize=9.5, fontweight="bold", ha="center", va="center", zorder=5)
    lines = [
        TextArea(short_name(a.player), textprops={"parse_math": False, "color": INK, "fontsize": NAME_SIZE, "fontweight": "bold"}),
        *(TextArea(line, textprops={"color": INK_SOFT, "fontsize": ROLE_SIZE})
          for line in two_lines(short_role(ROLES[a.role(phase)].label(phase)), MAX_STOPPER_ROLE if slot.position == "DC" else MAX_ROLE).split("\n")),
    ]
    label = AnnotationBbox(
        VPacker(children=lines, align="center", pad=0, sep=1.6), (x, y - RADIUS - 0.7), box_alignment=(0.5, 1),
        pad=0.2, bboxprops={"boxstyle": "round,pad=0.15", "fc": LABEL_BG, "ec": "none", "alpha": 0.88}, zorder=5,
    )
    label.set_gid("label")
    ax.add_artist(label)


def _phase(fig: Figure, area: tuple[float, float, float, float], tactic: Tactic, phase: str) -> None:
    ax = fig.add_axes(area)
    ax.set(xlim=(-1, W + 1), ylim=(-4, H + 5), aspect="equal")
    ax.axis("off")
    _pitch(ax)
    weak = {spot.player for spot in tactic.weak_spots}
    for assignment in tactic.lineup:
        _player(ax, assignment, phase, assignment.player in weak)
    formation = tactic.formation if phase == IP else tactic.oop_formation
    ax.text(W / 2, H + 3.6, f"{dict(PHASES)[phase]}: {formation.name}", color=INK, fontsize=12.5, fontweight="bold",
            ha="center", va="center")


def draw_phase(tactic: Tactic, phase: str) -> Figure:
    with matplotlib.rc_context({"font.family": FONTS}):
        fig = Figure(figsize=PITCH_SIZE, facecolor=FRAME)
        _phase(fig, (0, 0, 1, 1), tactic, phase)
    return fig


def phase_svg(tactic: Tactic, phase: str) -> bytes:
    """Ekrandaki harita. Vektör olduğu için her ekran ölçeğinde ve pencere boyutunda net kalır."""
    buffer = io.BytesIO()
    with matplotlib.rc_context({"font.family": FONTS, "svg.fonttype": "path"}):
        draw_phase(tactic, phase).savefig(buffer, format="svg", facecolor=FRAME)
    return buffer.getvalue()


def draw_tactic(tactic: Tactic, title: str = "") -> Figure:
    """İki faz yan yana, başlığıyla birlikte."""
    width, height = 2 * PITCH_SIZE[0], PITCH_SIZE[1] + 0.6
    with matplotlib.rc_context({"font.family": FONTS}):
        fig = Figure(figsize=(width, height), facecolor=BACKGROUND)
        for left, (phase, _) in zip((0, 0.5), PHASES):
            _phase(fig, (left, 0, 0.5, PITCH_SIZE[1] / height), tactic, phase)
        heading, top = tactic.system.name, 1 - 0.32 / height
        fig.text(0.02, top, f"{title}: {heading}" if title else heading, color=INK, fontsize=16, fontweight="bold", va="center")
        fig.text(0.98, top, f"Toplam uyum %{tactic.score:.0f}", color=INK_SOFT, fontsize=12, ha="right", va="center")
    return fig
