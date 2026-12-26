"""Testlerde kullanılan yapay kadrolar ve taktik yardımcıları."""
import numpy as np
import pandas as pd

from src.analyzer import METRICS, team_profile
from src.parser import ATTRIBUTE_GROUPS, ATTRIBUTES
from src.roles_config import IP, OOP, ROLES, Formation, PlayStyle, roles_for
from src.tactic_engine import Tactic, build_tactic, pair_slots, rank_tactics

KEEPING = set(ATTRIBUTE_GROUPS["Kalecilik"])


def best_tactics(squad: pd.DataFrame) -> list[Tactic]:
    """Her oyun sisteminin ve topa sahipkenki her dizilişin en iyi taktiği."""
    profile = team_profile(squad)
    board, ranked = rank_tactics(squad, profile)
    chosen = {}
    for candidate in ranked:
        chosen.setdefault(candidate.system.name, candidate)
        chosen.setdefault(candidate.ip.key, candidate)
    return [build_tactic(board, c, profile) for c in {id(c): c for c in chosen.values()}.values()]


def squad_for(system: PlayStyle, ip: Formation, oop: Formation, rng: np.random.Generator) -> pd.DataFrame:
    """Mevkileri iki dizilişe, güçlü yönleri sisteme uyan; seviyesi rastgele 22 kişilik kadro."""
    level, targets, rows = rng.uniform(9, 14), pair_slots(ip, oop), []
    for line in range(2):
        for i, slot in enumerate(ip.slots):
            places = ((IP, slot.position), (OOP, oop.slots[targets[i]].position))
            positions = sorted({position for _, position in places})
            keeper = slot.position == "GK"
            values = {a: level - 1.5 * line + rng.normal(0, 1.3) - 6 * (a in KEEPING and not keeper) for a in ATTRIBUTES}
            for phase, position in places:
                for attribute in {a for role in roles_for(position, phase)[:3] for a in ROLES[role].key_attributes(phase)}:
                    values[attribute] += 1.2
            for metric, weight in system.needs.items():
                if METRICS[metric].positions.intersection(positions):
                    for attribute in METRICS[metric].attributes:
                        values[attribute] += 0.9 * weight
            rows.append({"name": f"Oyuncu {line}-{i}", "age": 25, "position": "", "positions": positions, "foot": "R",
                         **{a: int(np.clip(round(v), 1, 20)) for a, v in values.items()}})
    return pd.DataFrame(rows)


def confirm(app, ip: str | None = None, oop: str | None = None):
    """Uygulamadaki diziliş sorusunu yanıtlayıp onaylar; diziliş verilmezse cevap Hayır'dır."""
    app.radio[0].set_value("Evet" if ip else "Hayır").run()
    if ip:
        app.selectbox[0].set_value(ip).run()
        app.selectbox[1].set_value(oop).run()
    return next(b for b in app.main.button if b.label == "Onayla").click().run()
