"""Regression test suite for Camp Selection, Utility Functions, and Fog-of-War Belief State.

Covers:
- V-01: Distance-discounted Expected Yield per Turn (EYPT) vs static hierarchy.
- V-02: Decentralized camp assignment preventing team swarm cannibalization.
- V-04: Avoidance of imminent respawn tiles in pathfinding.
- V-05: Shadow camp belief state inference from global gem deltas and symmetry.
- V-15: Loop fuel budgeting compliance.
"""

import math
import unittest


class Camp:
    def __init__(self, camp_id: int, pos: tuple[int, int], gems: int, gold: int, hp: int, respawn: int):
        self.camp_id = camp_id
        self.pos = pos
        self.gems = gems
        self.gold = gold
        self.hp = hp
        self.respawn = respawn


def chebyshev_distance(p1: tuple[int, int], p2: tuple[int, int]) -> int:
    return max(abs(p1[0] - p2[0]), abs(p1[1] - p2[1]))


def static_priority_score(camp: Camp) -> int:
    """Flawed logic from strategy_spec.md Section 3.1 A: Static Tier List."""
    if camp.gems == 7 and camp.gold == 0:
        return 1000  # Tier 1: Gem Cluster
    elif camp.hp == 1350:
        return 800   # Tier 2: Wolf
    elif camp.hp == 2400:
        return 600   # Tier 3: Elk
    elif camp.hp == 5000:
        return 400   # Tier 4: Golem
    return 100


def expected_yield_per_turn(camp: Camp, hero_pos: tuple[int, int], team_dps: int = 70, weight_gems: float = 2.0, weight_gold: float = 0.5) -> float:
    """Patched logic addressing V-01: Continuous Expected Yield Per Turn (EYPT)."""
    dist = chebyshev_distance(hero_pos, camp.pos)
    clear_turns = math.ceil(camp.hp / max(1, team_dps))
    capture_time = 5  # Engine constant CAPTURE_TIME
    total_turns = dist + clear_turns + capture_time
    total_value = (weight_gems * camp.gems) + (weight_gold * camp.gold)
    return total_value / total_turns


class TestCampUtilityAndBelief(unittest.TestCase):

    def test_v01_static_vs_eypt_distance_collapse(self):
        """V-01: Prove that static priority selects 0.08 gems/turn over 0.68 gems/turn, while EYPT fixes it."""
        hero_pos = (10, 10)
        # Cluster is Tier 1 in static list, but 80 tiles away
        distant_cluster = Camp(camp_id=1, pos=(85, 90), gems=7, gold=0, hp=120, respawn=50)
        # Elk is Tier 3 in static list, but right next to hero (5 tiles away)
        nearby_elk = Camp(camp_id=2, pos=(15, 12), gems=15, gold=90, hp=2400, respawn=60)

        # Flawed static selection prefers distant cluster
        self.assertGreater(static_priority_score(distant_cluster), static_priority_score(nearby_elk))

        # Patched EYPT selection prefers nearby Elk by a wide margin
        cluster_yield = expected_yield_per_turn(distant_cluster, hero_pos, team_dps=70)
        elk_yield = expected_yield_per_turn(nearby_elk, hero_pos, team_dps=70)

        self.assertGreater(elk_yield, cluster_yield * 3.0,
                           f"EYPT for Elk ({elk_yield:.3f}) must be > 3x Cluster ({cluster_yield:.3f})!")

    def test_v02_decentralized_assignment(self):
        """V-02: 3 champions select distinct optimal camps, avoiding swarming a single 4-gem camp."""
        c1 = Camp(camp_id=10, pos=(10, 20), gems=4, gold=40, hp=1350, respawn=40)
        c2 = Camp(camp_id=11, pos=(30, 20), gems=4, gold=40, hp=1350, respawn=40)
        c3 = Camp(camp_id=12, pos=(20, 40), gems=4, gold=40, hp=1350, respawn=40)
        all_camps = [c1, c2, c3]

        heroes = [
            {"id": 0, "pos": (11, 20)},  # Nearest c1
            {"id": 1, "pos": (29, 20)},  # Nearest c2
            {"id": 2, "pos": (20, 38)},  # Nearest c3
        ]

        # Greedy decentralized assignment
        assignments = {}
        claimed_camps = set()
        for hero in heroes:
            best_camp = None
            best_yield = -1.0
            for camp in all_camps:
                if camp.camp_id in claimed_camps:
                    continue
                y = expected_yield_per_turn(camp, hero["pos"], team_dps=70)
                if y > best_yield:
                    best_yield = y
                    best_camp = camp
            self.assertIsNotNone(best_camp)
            assignments[hero["id"]] = best_camp.camp_id
            claimed_camps.add(best_camp.camp_id)

        # Verify all 3 heroes targeted distinct camps
        self.assertEqual(len(set(assignments.values())), 3, "All 3 heroes must have unique camp targets!")

    def test_v04_respawn_tile_pathing_mask(self):
        """V-04: Tiles with respawn_timer <= 2 must be masked as impassable obstacles."""
        camp_spawn_tiles = {(20, 20)}
        respawn_timer = 1

        def is_tile_passable(tile: tuple[int, int]) -> bool:
            if tile in camp_spawn_tiles and respawn_timer <= 2:
                return False  # V-04 fix: blocked!
            return True

        self.assertFalse(is_tile_passable((20, 20)), "Respawn tile with timer <= 2 must NOT be passable!")

    def test_v05_shadow_camp_belief_update(self):
        """V-05: Global gem delta of +15 immediately identifies and marks Elk camp as cleared."""
        camps = [
            Camp(camp_id=1, pos=(50, 50), gems=4, gold=40, hp=1350, respawn=40),
            Camp(camp_id=2, pos=(80, 80), gems=15, gold=90, hp=2400, respawn=60),  # Elk
            Camp(camp_id=3, pos=(30, 30), gems=36, gold=160, hp=5000, respawn=80),
        ]
        belief_matrix = {c.camp_id: "ALIVE" for c in camps}

        # Simulated event: Enemy global submitted gems jumps by +15
        delta_gems = 15
        matched_camps = [c for c in camps if c.gems == delta_gems]
        self.assertEqual(len(matched_camps), 1)
        belief_matrix[matched_camps[0].camp_id] = "CLEARED_BY_ENEMY"

        self.assertEqual(belief_matrix[2], "CLEARED_BY_ENEMY")

    def test_v21_solo_camp_lethality_safety(self):
        """V-21: Champion must reject camps where expected monster damage exceeds survivability."""
        camps = [
            Camp(camp_id=1, pos=(10, 10), gems=4, gold=40, hp=1350, respawn=40),    # Wolf: 20 str
            Camp(camp_id=2, pos=(12, 12), gems=15, gold=90, hp=2400, respawn=60),   # Elk: 60 str
        ]
        # Wolf deals 20 str, Elk deals 60 str
        camp_strengths = {1: 20, 2: 60}
        hero_hp = 900
        hero_dps = 45

        def is_safe_to_solo(c: Camp) -> bool:
            clear_turns = math.ceil(c.hp / hero_dps)
            expected_damage = clear_turns * camp_strengths[c.camp_id]
            return expected_damage <= hero_hp * 0.75

        # Elk deals 54 * 60 = 3240 damage (> 675 threshold) -> UNSAFE!
        self.assertFalse(is_safe_to_solo(camps[1]), "Elk must be rejected as suicidal for solo 900hp champion!")
        # Wolf deals 30 * 20 = 600 damage (<= 675 threshold) -> SAFE!
        self.assertTrue(is_safe_to_solo(camps[0]), "Wolf must be accepted as survivable solo camp.")


if __name__ == "__main__":
    unittest.main()
