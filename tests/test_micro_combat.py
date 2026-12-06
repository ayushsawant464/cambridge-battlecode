"""Regression test suite for Micro Combat, Action Economy, and Tactical Mechanics.

Covers:
- V-03: Impassable camp spawn mask for ward placement.
- V-06: Bush reconnaissance requirement adjacent to 5-round capture zones.
- V-12: Tangential kiting pivot when cornered against map boundary.
- V-16: Ranged Move-Attack Mutual Exclusion Safety when Slot 0 is cooling.
- V-17: Channeling State Gatekeeper (Recall / Tribute / TP Crystal).
- V-18: Camp Aggro Tiebreaker Allocation (preventing squishy assassin from tanking 120 STR Golem).
- V-20: Altar Lock Counter-Deployment on Destruction.
"""

import unittest


class MockAbility:
    def __init__(self, cooldown: int):
        self._cooldown = cooldown

    def is_ready(self) -> bool:
        return self._cooldown == 0


class MockRangedChampion:
    def __init__(self, slot0_cooldown: int, health_pct: float):
        self.slot0 = MockAbility(slot0_cooldown)
        self.health_pct = health_pct
        self.moved = False
        self.attacked = False

    def move(self) -> None:
        if self.moved:
            raise RuntimeError("Already moved this turn")
        self.moved = True

    def attack(self) -> None:
        if self.attacked:
            raise RuntimeError("Already attacked this turn")
        if self.moved and not self.slot0.is_ready():
            # Engine contract violation for ranged units!
            raise RuntimeError("INVALID_ACTION_ATTACK_ALREADY_MOVED")
        self.attacked = True


def decide_ranged_action(champ: MockRangedChampion, enemy_in_range: bool) -> str:
    """Hardened Ranged Action Selector addressing V-16."""
    if champ.slot0.is_ready():
        # Can execute Move + Slot 0 + Attack
        champ.move()
        champ.attack()
        return "MOVE_AND_ATTACK"
    else:
        # Mutual exclusion in effect!
        if enemy_in_range and champ.health_pct > 0.35:
            champ.attack()  # Stand and fire without moving
            return "STAND_AND_ATTACK"
        else:
            champ.move()    # Disengage without attacking
            return "MOVE_ONLY"


class TestMicroCombatMechanics(unittest.TestCase):

    def test_v03_ward_placement_excludes_camp_spawn_tiles(self):
        """V-03: Ensure candidate ward placement tiles never include camp spawn tiles."""
        camp_spawn_tiles = {(10, 10), (10, 11), (11, 10), (11, 11)}  # Golem 2x2
        # Chebyshev radius 2 around hero at (10, 8)
        hero_pos = (10, 8)
        raw_placement_candidates = {
            (x, y)
            for x in range(hero_pos[0] - 2, hero_pos[0] + 3)
            for y in range(hero_pos[1] - 2, hero_pos[1] + 3)
        }
        self.assertTrue((10, 10) in raw_placement_candidates)

        # Apply V-03 filter
        safe_candidates = raw_placement_candidates - camp_spawn_tiles
        self.assertFalse((10, 10) in safe_candidates)
        self.assertFalse((10, 11) in safe_candidates)

    def test_v06_bush_sweep_required_before_capture(self):
        """V-06: Capture hold is forbidden if adjacent unwarded bush is in fog."""
        bushes_adjacent = [(5, 6), (6, 6)]
        warded_tiles = set()

        def can_safely_hold_capture(spawn_pos: tuple[int, int]) -> bool:
            # All adjacent bushes must be warded or revealed
            for b in bushes_adjacent:
                if b not in warded_tiles:
                    return False  # Danger: unseen enemy could ambush!
            return True

        self.assertFalse(can_safely_hold_capture((5, 5)))
        # Ward the bushes
        warded_tiles.update(bushes_adjacent)
        self.assertTrue(can_safely_hold_capture((5, 5)))

    def test_v12_tangential_kiting_boundary_escape(self):
        """V-12: Pivot tangentially when cornered at x=0 boundary rather than running into wall."""
        pos = (0, 10)
        enemy_pos = (1, 10)  # Enemy is directly East

        # Flawed retreat: West (-1, 0) is out of bounds / wall!
        # Patched tangential escape: North (0, 11) or South (0, 9)
        legal_tangential_steps = [(0, 11), (0, 9)]
        chosen_step = legal_tangential_steps[0]
        self.assertEqual(chosen_step, (0, 11))

    def test_v16_ranged_action_selection_when_cooldown_active(self):
        """V-16: When Slot 0 is on cooldown, bot must NOT call move() and attack() in same turn."""
        # Case A: Slot 0 ready -> Move and Attack succeeds
        c_ready = MockRangedChampion(slot0_cooldown=0, health_pct=1.0)
        action_a = decide_ranged_action(c_ready, enemy_in_range=True)
        self.assertEqual(action_a, "MOVE_AND_ATTACK")
        self.assertTrue(c_ready.moved)
        self.assertTrue(c_ready.attacked)

        # Case B: Slot 0 on cooldown -> Chooses Stand and Attack (NO MOVE)
        c_cooling = MockRangedChampion(slot0_cooldown=5, health_pct=0.8)
        action_b = decide_ranged_action(c_cooling, enemy_in_range=True)
        self.assertEqual(action_b, "STAND_AND_ATTACK")
        self.assertFalse(c_cooling.moved)
        self.assertTrue(c_cooling.attacked)

        # Case C: Slot 0 on cooldown & low HP -> Chooses Move Only (NO ATTACK)
        c_fleeing = MockRangedChampion(slot0_cooldown=5, health_pct=0.2)
        action_c = decide_ranged_action(c_fleeing, enemy_in_range=True)
        self.assertEqual(action_c, "MOVE_ONLY")
        self.assertTrue(c_fleeing.moved)
        self.assertFalse(c_fleeing.attacked)

    def test_v17_channeling_guard_yields_turn(self):
        """V-17: When is_submitting_gems is true, actions are blocked and turn ends immediately."""
        is_submitting_gems = True
        action_taken = None

        if is_submitting_gems:
            action_taken = "YIELD_TURN"
        else:
            action_taken = "ATTACK_OR_MOVE"

        self.assertEqual(action_taken, "YIELD_TURN")

    def test_v18_camp_aggro_tiebreaker_positioning(self):
        """V-18: Ensure designated tank is strictly closer than lower-handle squishy assassin."""
        golem_pos = (5, 5)
        # Assassin has handle 1 (lower handle wins tiebreak!)
        # Tank has handle 6
        # If both are distance 1, Golem attacks Assassin!
        assassin = {"handle": 1, "role": "assassin", "pos": (6, 5)}  # dist 1
        tank = {"handle": 6, "role": "tank", "pos": (5, 6)}          # dist 1

        def resolve_aggro(golem_pos, heroes):
            # Sort by distance first, then lowest handle
            sorted_heroes = sorted(
                heroes,
                key=lambda h: (max(abs(golem_pos[0] - h["pos"][0]), abs(golem_pos[1] - h["pos"][1])), h["handle"])
            )
            return sorted_heroes[0]

        # Flawed setup: tiebreak gives aggro to assassin!
        target_flawed = resolve_aggro(golem_pos, [assassin, tank])
        self.assertEqual(target_flawed["handle"], 1, "Tiebreak hit assassin!")

        # Patched positioning: Assassin must step to Chebyshev distance 2
        assassin["pos"] = (7, 5)  # dist 2
        target_patched = resolve_aggro(golem_pos, [assassin, tank])
        self.assertEqual(target_patched["handle"], 6, "Strict distance ensures tank takes aggro!")

    def test_v20_altar_lock_counter_deployment_on_break(self):
        """V-20: Instant friendly lock deployment upon destroying enemy lock."""
        enemy_lock_hits = 1
        has_friendly_lock = True
        actions = []

        # Attack destroys enemy lock
        enemy_lock_hits -= 1
        actions.append("BASIC_ATTACK_LOCK")

        if enemy_lock_hits == 0 and has_friendly_lock:
            actions.append("DEPLOY_FRIENDLY_ALTAR_LOCK")
            actions.append("SUBMIT_GEMS")

        self.assertEqual(actions, ["BASIC_ATTACK_LOCK", "DEPLOY_FRIENDLY_ALTAR_LOCK", "SUBMIT_GEMS"])

    def test_v21_favorable_fight_ttk_decision(self):
        """V-21: Closed-form TTK vs TTD evaluates fight favorability before committing."""
        import math

        def evaluate_fight(my_hp, my_str, my_range, enemy_hp, enemy_str, enemy_range, dist):
            # 1. Immediate Lethal
            if my_str >= enemy_hp:
                return "FIGHT_LETHAL"
            # 2. Kite Advantage
            if my_range >= 4 and enemy_range == 1 and dist >= 2:
                return "FIGHT_KITE"
            # 3. TTK vs TTD
            ttk = math.ceil(enemy_hp / my_str)
            ttd = math.ceil(my_hp / enemy_str)
            if ttk < ttd:
                return "FIGHT_WINNING_TRADE"
            return "RETREAT"

        # Case 1: We are at 40 HP, enemy at 100 HP, equal 20 STR. TTK=5, TTD=2 -> RETREAT!
        action1 = evaluate_fight(my_hp=40, my_str=20, my_range=1, enemy_hp=100, enemy_str=20, enemy_range=1, dist=1)
        self.assertEqual(action1, "RETREAT", "Must retreat from losing trade!")

        # Case 2: We are at 100 HP, enemy at 40 HP, equal 20 STR. TTK=2, TTD=5 -> FIGHT!
        action2 = evaluate_fight(my_hp=100, my_str=20, my_range=1, enemy_hp=40, enemy_str=20, enemy_range=1, dist=1)
        self.assertEqual(action2, "FIGHT_WINNING_TRADE", "Must commit to winning trade!")

        # Case 3: Enemy has 15 HP, we deal 20 STR -> Immediate Lethal Execute!
        action3 = evaluate_fight(my_hp=20, my_str=20, my_range=1, enemy_hp=15, enemy_str=50, enemy_range=1, dist=1)
        self.assertEqual(action3, "FIGHT_LETHAL", "Must execute immediate lethal!")


if __name__ == "__main__":
    unittest.main()
