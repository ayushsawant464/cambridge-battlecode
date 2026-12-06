"""Strategy Engine & Draft Optimizer for Cambridge Battlecode 2026 (cambc2026a).

Provides analytical, rule-grounded draft evaluation, counter-pick calculation,
combat micro predictions, and team role balancing without blind search.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import List, Tuple, Dict, Set


# ---------------------------------------------------------------------------
# 1. Champion Registry & Base Stats
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ChampionData:
    id: int
    name: str
    archetype: str  # 'Tank', 'Carry', 'Assassin', 'Mage', 'Support', 'Farmer'
    is_ranged: bool
    base_hp: int
    hp_growth: float
    base_str: int
    str_growth: float
    base_foc: int
    foc_growth: float
    has_stun: bool
    is_stun_immune: bool
    has_dash: bool
    has_attack_reset: bool
    description: str


CHAMPIONS: Dict[int, ChampionData] = {
    0: ChampionData(
        id=0, name="Ryth", archetype="Tank", is_ranged=False,
        base_hp=1200, hp_growth=100.0, base_str=45, str_growth=5.0, base_foc=100, foc_growth=10.0,
        has_stun=True, is_stun_immune=False, has_dash=False, has_attack_reset=True,
        description="High HP frontline with 4-range area stun; converts bonus HP to strength."
    ),
    1: ChampionData(
        id=1, name="Vesper Vale", archetype="Carry", is_ranged=True,
        base_hp=1000, hp_growth=100.0, base_str=55, str_growth=5.0, base_foc=100, foc_growth=10.0,
        has_stun=False, is_stun_immune=False, has_dash=True, has_attack_reset=True,
        description="+33% gold passive, high sustained ranged DPS, 2-tile dash."
    ),
    2: ChampionData(
        id=2, name="Vendetta", archetype="Assassin", is_ranged=False,
        base_hp=1000, hp_growth=100.0, base_str=70, str_growth=6.0, base_foc=100, foc_growth=10.0,
        has_stun=False, is_stun_immune=False, has_dash=True, has_attack_reset=True,
        description="Resets all cooldowns on kill (monsters/heroes), high 70 STR, 2-tile dash."
    ),
    3: ChampionData(
        id=3, name="Cassi & Issac", archetype="Mage", is_ranged=True,
        base_hp=600, hp_growth=65.0, base_str=30, str_growth=3.0, base_foc=70, foc_growth=13.0,
        has_stun=True, is_stun_immune=False, has_dash=True, has_attack_reset=True,
        description="2 bodies (Cassi ranged stun/nuke, Issac melee brawler). Linked fate: either dies -> both die."
    ),
    4: ChampionData(
        id=4, name="Stellar", archetype="Mage", is_ranged=True,
        base_hp=650, hp_growth=65.0, base_str=30, str_growth=3.5, base_foc=70, foc_growth=7.0,
        has_stun=False, is_stun_immune=False, has_dash=False, has_attack_reset=False,
        description="Heavy 2.0x Focus single burst & 1.4x Focus AoE. Low HP, no mobility."
    ),
    5: ChampionData(
        id=5, name="Prism", archetype="Mage", is_ranged=True,
        base_hp=700, hp_growth=60.0, base_str=35, str_growth=2.5, base_foc=80, foc_growth=8.0,
        has_stun=True, is_stun_immune=False, has_dash=False, has_attack_reset=False,
        description="+1.5 Focus per carried gem; 1.5x Focus stun and AoE damage."
    ),
    6: ChampionData(
        id=6, name="Marcella", archetype="Tank", is_ranged=False,
        base_hp=1200, hp_growth=100.0, base_str=45, str_growth=5.0, base_foc=60, foc_growth=15.0,
        has_stun=True, is_stun_immune=True, has_dash=False, has_attack_reset=True,
        description="100% Stun Immune, +2 gold per gem tributed, enhanced stunning auto-attack."
    ),
    7: ChampionData(
        id=7, name="Willow", archetype="Support", is_ranged=True,
        base_hp=700, hp_growth=50.0, base_str=55, str_growth=3.0, base_foc=120, foc_growth=5.0,
        has_stun=False, is_stun_immune=False, has_dash=False, has_attack_reset=True,
        description="3.0x Focus ally heal (cannot heal self), attack reset, pure team support."
    ),
    8: ChampionData(
        id=8, name="Ren", archetype="Tank", is_ranged=False,
        base_hp=900, hp_growth=100.0, base_str=35, str_growth=5.0, base_foc=100, foc_growth=9.0,
        has_stun=True, is_stun_immune=False, has_dash=True, has_attack_reset=False,
        description="0.2x Focus retaliation on hit (even on death), 4-range stun, 2-tile dash."
    ),
    9: ChampionData(
        id=9, name="Varg", archetype="Farmer", is_ranged=False,
        base_hp=1000, hp_growth=100.0, base_str=40, str_growth=5.0, base_foc=100, foc_growth=10.0,
        has_stun=False, is_stun_immune=False, has_dash=False, has_attack_reset=True,
        description="Splash damage in radius 1, 2.5x Focus self shield (5 turns), premier camp clearer."
    ),
    10: ChampionData(
        id=10, name="Tavi", archetype="Carry", is_ranged=True,
        base_hp=900, hp_growth=75.0, base_str=45, str_growth=5.0, base_foc=110, foc_growth=10.0,
        has_stun=True, is_stun_immune=False, has_dash=False, has_attack_reset=True,
        description="Remote shard shop anywhere on map, 100% sell refund at base, 4-range stun."
    ),
    11: ChampionData(
        id=11, name="Heart of Ruin", archetype="Assassin", is_ranged=False,
        base_hp=1000, hp_growth=100.0, base_str=30, str_growth=3.5, base_foc=100, foc_growth=12.0,
        has_stun=True, is_stun_immune=False, has_dash=True, has_attack_reset=False,
        description="Up to +50% damage when low HP, self-shield, 2-tile dash with area stun on landing."
    )
}


# ---------------------------------------------------------------------------
# 2. Analytical 12x12 Counter Payoff Matrix
# ---------------------------------------------------------------------------
# Values: +2 (Hard Counter), +1 (Favored), 0 (Even), -1 (Disfavored), -2 (Hard Countered)

PAYOFF_MATRIX: Dict[int, Dict[int, int]] = {
    # 0: Ryth
    0: {0: 0, 1: -1, 2: 1, 3: 2, 4: 1, 5: 1, 6: -2, 7: 1, 8: 0, 9: 1, 10: 0, 11: 0},
    # 1: Vesper Vale
    1: {0: 1, 1: 0, 2: -1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 2, 8: 1, 9: 1, 10: 0, 11: -1},
    # 2: Vendetta
    2: {0: -1, 1: 1, 2: 0, 3: 2, 4: 2, 5: 1, 6: -1, 7: 2, 8: -1, 9: 0, 10: 1, 11: 0},
    # 3: Cassi & Issac
    3: {0: -2, 1: -1, 2: -2, 3: 0, 4: 1, 5: 0, 6: -1, 7: 0, 8: -1, 9: -2, 10: -1, 11: -2},
    # 4: Stellar
    4: {0: -1, 1: -1, 2: -2, 3: -1, 4: 0, 5: 0, 6: -1, 7: 1, 8: -1, 9: 1, 10: -1, 11: -2},
    # 5: Prism
    5: {0: -1, 1: -1, 2: -1, 3: 0, 4: 0, 5: 0, 6: -1, 7: 1, 8: 0, 9: 1, 10: 0, 11: -1},
    # 6: Marcella
    6: {0: 2, 1: -1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 0, 7: 1, 8: 1, 9: 1, 10: 1, 11: 1},
    # 7: Willow
    7: {0: -1, 1: -2, 2: -2, 3: 0, 4: -1, 5: -1, 6: -1, 7: 0, 8: -1, 9: -1, 10: -1, 11: -2},
    # 8: Ren
    8: {0: 0, 1: -1, 2: 1, 3: 1, 4: 1, 5: 0, 6: -1, 7: 1, 8: 0, 9: 1, 10: 0, 11: 0},
    # 9: Varg
    9: {0: -1, 1: -1, 2: 0, 3: 2, 4: -1, 5: -1, 6: -1, 7: 1, 8: -1, 9: 0, 10: -1, 11: -1},
    # 10: Tavi
    10: {0: 0, 1: 0, 2: -1, 3: 1, 4: 1, 5: 0, 6: -1, 7: 1, 8: 0, 9: 1, 10: 0, 11: -1},
    # 11: Heart of Ruin
    11: {0: 0, 1: 1, 2: 0, 3: 2, 4: 2, 5: 1, 6: -1, 7: 2, 8: 0, 9: 1, 10: 1, 11: 0},
}


# ---------------------------------------------------------------------------
# 3. Team Composition & Role Synergy Evaluator
# ---------------------------------------------------------------------------

def calculate_role_balance(team_ids: List[int]) -> Tuple[float, Dict[str, int]]:
    """Calculates team role balance score and role distribution."""
    roles: Dict[str, int] = {
        "Tank": 0,
        "Carry": 0,
        "Assassin": 0,
        "Mage": 0,
        "Support": 0,
        "Farmer": 0
    }
    has_stun = 0
    has_burst = 0
    has_mobility = 0

    for cid in team_ids:
        champ = CHAMPIONS[cid]
        roles[champ.archetype] += 1
        if champ.has_stun:
            has_stun += 1
        if champ.has_dash:
            has_mobility += 1
        if champ.base_str >= 55 or champ.base_foc >= 100:
            has_burst += 1

    score = 0.0

    # Rule 1: Frontline is mandatory (at least 1 tank or bruiser)
    if roles["Tank"] >= 1:
        score += 3.0
    else:
        score -= 4.0  # Heavy penalty for 0 frontline

    # Rule 2: Sustained carry / eco engine is mandatory
    if roles["Carry"] >= 1 or roles["Farmer"] >= 1 or roles["Assassin"] >= 1:
        score += 3.0
    else:
        score -= 4.0

    # Rule 3: Stun / CC coverage (needed to interrupt tributes)
    if has_stun >= 1:
        score += 2.5
    else:
        score -= 3.0  # Cannot stop enemy tribute without stun!

    # Rule 4: Mobility (dash for gap closing or escape)
    if has_mobility >= 1:
        score += 1.5

    # Rule 5: Diversity bonus (avoid drafting 3 identical roles)
    unique_roles = sum(1 for count in roles.values() if count > 0)
    score += unique_roles * 0.8

    return score, roles


# ---------------------------------------------------------------------------
# 4. Draft Optimizer Engine
# ---------------------------------------------------------------------------

@dataclass
class Recommendation:
    champion_id: int
    name: str
    archetype: str
    total_score: float
    counter_score: float
    synergy_score: float
    reasons: List[str]


def evaluate_next_pick(
    my_picks: List[int],
    enemy_picks: List[int],
    team_size: int = 3
) -> List[Recommendation]:
    """Evaluates all legal next draft picks and returns ranked recommendations."""
    available_picks = [cid for cid in range(12) if cid not in my_picks]
    results: List[Recommendation] = []

    for cid in available_picks:
        champ = CHAMPIONS[cid]
        counter_score = 0.0
        reasons: List[str] = []

        # 1. Matchup advantages against known enemy picks
        for eid in enemy_picks:
            edge = PAYOFF_MATRIX[cid][eid]
            counter_score += edge * 2.0
            echamp = CHAMPIONS[eid]
            if edge == 2:
                reasons.append(f"Hard-counters {echamp.name} (+2)")
            elif edge == 1:
                reasons.append(f"Favored vs {echamp.name} (+1)")
            elif edge == -2:
                reasons.append(f"Heavily disfavored vs {echamp.name} (-2)")

        # 2. Team role synergy with proposed pick
        candidate_team = my_picks + [cid]
        synergy_score, roles = calculate_role_balance(candidate_team)

        # Baseline independent pick power (Gold engine, high STR, etc.)
        independent_power = 0.0
        if cid == 1:  # Vesper Vale
            independent_power += 2.5
            reasons.append("+33% gold economy scaling")
        elif cid == 2:  # Vendetta
            independent_power += 2.0
            reasons.append("Kill cooldown resets on camps & champions")
        elif cid == 0:  # Ryth
            independent_power += 2.0
            reasons.append("High 1200 HP frontline + AoE stun")
        elif cid == 6 and any(CHAMPIONS[e].has_stun for e in enemy_picks):
            independent_power += 3.0
            reasons.append("100% Stun Immunity nullifies enemy CC")
        elif cid == 3:  # Cassi & Issac
            independent_power -= 1.5  # Linked fate penalty
            reasons.append("Caution: Linked Fate vulnerability")

        total_score = counter_score + synergy_score + independent_power

        results.append(Recommendation(
            champion_id=cid,
            name=champ.name,
            archetype=champ.archetype,
            total_score=round(total_score, 2),
            counter_score=round(counter_score, 2),
            synergy_score=round(synergy_score, 2),
            reasons=reasons
        ))

    results.sort(key=lambda x: x.total_score, reverse=True)
    return results


# ---------------------------------------------------------------------------
# 5. CLI Execution & Demonstration
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Cambridge Battlecode 2026 Strategy Engine")
    parser.add_argument("--my-picks", type=int, nargs="*", default=[], help="Champion IDs already drafted by your team")
    parser.add_argument("--enemy-picks", type=int, nargs="*", default=[], help="Champion IDs drafted by opponent")
    parser.add_argument("--team-size", type=int, default=3, help="Total champions per team (3 to 5)")
    args = parser.parse_args()

    print("=" * 70)
    print(" CAMBRIDGE BATTLECODE 2026 — DRAFT & STRATEGY OPTIMIZER")
    print("=" * 70)
    print(f"My Current Picks   : {[f'{cid}: {CHAMPIONS[cid].name}' for cid in args.my_picks] or 'None (First Pick)'}")
    print(f"Enemy Current Picks: {[f'{cid}: {CHAMPIONS[cid].name}' for cid in args.enemy_picks] or 'None'}")
    print(f"Team Size          : {args.team_size}")
    print("-" * 70)

    recommendations = evaluate_next_pick(args.my_picks, args.enemy_picks, args.team_size)

    print("\nRANKED RECOMMENDATIONS FOR NEXT PICK:")
    print(f"{'Rank':<5} {'ID':<4} {'Name':<16} {'Archetype':<12} {'Total':<8} {'Counter':<8} {'Synergy':<8}")
    print("-" * 70)
    for i, rec in enumerate(recommendations[:6], 1):
        print(f"#{i:<4} {rec.champion_id:<4} {rec.name:<16} {rec.archetype:<12} {rec.total_score:<8} {rec.counter_score:<8} {rec.synergy_score:<8}")
        if rec.reasons:
            print(f"      └─ Reasons: {', '.join(rec.reasons)}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()
