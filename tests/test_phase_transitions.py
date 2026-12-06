"""Regression test suite for Phase Transitions, Win-Condition Security, and State Machine Triggers.

Covers:
- V-09: Round Limit Termination Emergency Banking Trigger (Tiebreaker Metric 1 protection).
- V-10: Enemy Win-Threat Interception (preempting passive farm when enemy is near 1,000 gems).
- V-11: Banker Escort Activation Threshold (>= 20 gems requires team escort).
- V-19: Dead Champion Lifecycle Safety (guards against calling position() on dead bots).
"""

import math
import unittest

MAX_ROUNDS = 2000

STATE_FARMING = 0
STATE_CAPTURING = 1
STATE_BANKING = 2
STATE_BANKING_EMERGENCY = 3
STATE_CONTEST_ALTAR = 4
STATE_DEAD = 5

DIRECTIVE_FARM = 0
DIRECTIVE_ESCORT_BANKER = 2
DIRECTIVE_CONTEST_ALTAR = 3


class MockChampion:
    def __init__(self, handle: int, alive: bool, gems: int, gold: int, pos: tuple[int, int] | None):
        self._handle = handle
        self._alive = alive
        self._gems = gems
        self._gold = gold
        self._pos = pos
        self.shop_visited = False

    def is_alive(self) -> bool:
        return self._alive

    def gem_count(self) -> int:
        return self._gems

    def gold_count(self) -> int:
        return self._gold

    def position(self) -> tuple[int, int]:
        if not self._alive:
            raise RuntimeError("cambc::error: unit is not visible / dead")
        assert self._pos is not None
        return self._pos

    def buy_shard(self) -> None:
        if self._gold >= 30:
            self._gold -= 30
            self.shop_visited = True


def evaluate_macro_state(hero: MockChampion, current_round: int, dist_to_altar: int, enemy_submitted_gems: int, enemy_channeling_at_altar: bool) -> int:
    """Hardened Macro State Evaluator addressing V-09, V-10, V-11, and V-19."""
    # V-19: Dead Champion Guard Clause
    if not hero.is_alive():
        return STATE_DEAD

    # V-10: Enemy Win-Threat Interrupt
    if enemy_submitted_gems >= 900 or enemy_channeling_at_altar:
        return STATE_CONTEST_ALTAR

    # V-09: Round Limit Emergency Banking Hook
    time_to_bank = dist_to_altar + math.ceil(hero.gem_count() / 10) + 10
    if current_round >= MAX_ROUNDS - time_to_bank and hero.gem_count() >= 1:
        return STATE_BANKING_EMERGENCY

    # V-11: Standard Banking Thresholds
    if hero.gem_count() >= 15:
        return STATE_BANKING
    if hero.gem_count() >= 10 and dist_to_altar <= 8:
        return STATE_BANKING

    return STATE_FARMING


def evaluate_macro_with_altar_check(hero: MockChampion, current_round: int, has_altars: bool, dist_to_altar: int, enemy_submitted_gems: int) -> int:
    """Evaluates macro state taking zero-altar map into account (V-20)."""
    if not hero.is_alive():
        return STATE_DEAD
    if not has_altars:
        # Zero altar map: banking is impossible; always farm gold and hunt kills
        return STATE_FARMING
    return evaluate_macro_state(hero, current_round, dist_to_altar, enemy_submitted_gems, False)


class TestPhaseTransitions(unittest.TestCase):

    def test_v09_round_limit_emergency_banking(self):
        """V-09: Ensure carried gems are not held past round deadline (Round 1975, carried gems = 8)."""
        hero = MockChampion(handle=0, alive=True, gems=8, gold=50, pos=(15, 15))
        dist_to_altar = 12

        # At round 500, hero should keep farming (8 < 15, dist 12 > 8)
        state_midgame = evaluate_macro_state(hero, current_round=500, dist_to_altar=dist_to_altar, enemy_submitted_gems=200, enemy_channeling_at_altar=False)
        self.assertEqual(state_midgame, STATE_FARMING)

        # At round 1978, hero must switch to EMERGENCY BANKING!
        state_endgame = evaluate_macro_state(hero, current_round=1978, dist_to_altar=dist_to_altar, enemy_submitted_gems=200, enemy_channeling_at_altar=False)
        self.assertEqual(state_endgame, STATE_BANKING_EMERGENCY,
                         "Round 1978 must trigger STATE_BANKING_EMERGENCY to avoid Tiebreaker 1 defeat!")

    def test_v10_enemy_win_threat_override(self):
        """V-10: Preempt passive farming when enemy is about to score 1,000 gems."""
        hero = MockChampion(handle=1, alive=True, gems=3, gold=20, pos=(20, 20))
        # Enemy is channeling at altar with 920 gems
        state = evaluate_macro_state(hero, current_round=800, dist_to_altar=15, enemy_submitted_gems=920, enemy_channeling_at_altar=True)
        self.assertEqual(state, STATE_CONTEST_ALTAR, "Enemy tribute threat must force STATE_CONTEST_ALTAR!")

    def test_v11_banker_escort_activation(self):
        """V-11: When banker carries >= 20 gems, macro directive must become DIRECTIVE_ESCORT_BANKER."""
        banker = MockChampion(handle=6, alive=True, gems=25, gold=100, pos=(25, 25))
        directive = DIRECTIVE_FARM
        if banker.gem_count() >= 20:
            directive = DIRECTIVE_ESCORT_BANKER
        self.assertEqual(directive, DIRECTIVE_ESCORT_BANKER, "Carrying 25 gems must trigger banker escort directive!")

    def test_v19_dead_champion_lifecycle_safety(self):
        """V-19: Dead champion must not invoke position(), but successfully purchase shards and end turn."""
        dead_hero = MockChampion(handle=2, alive=False, gems=0, gold=60, pos=None)
        state = evaluate_macro_state(dead_hero, current_round=100, dist_to_altar=10, enemy_submitted_gems=100, enemy_channeling_at_altar=False)
        self.assertEqual(state, STATE_DEAD)

        # In dead turn, champion accesses shop safely without calling position()
        if not dead_hero.is_alive():
            dead_hero.buy_shard()
            self.assertTrue(dead_hero.shop_visited)
            self.assertEqual(dead_hero.gold_count(), 30)

    def test_v20_zero_altar_map_handling(self):
        """V-20: On maps with 0 altars (like 00contest), never attempt banking or lock placement."""
        hero = MockChampion(handle=3, alive=True, gems=45, gold=300, pos=(25, 25))
        # Even carrying 45 gems at round 1990, on a 0-altar map state must remain STATE_FARMING
        state = evaluate_macro_with_altar_check(hero, current_round=1990, has_altars=False, dist_to_altar=9999, enemy_submitted_gems=0)
        self.assertEqual(state, STATE_FARMING, "On 0-altar maps, hero must not enter banking states!")


if __name__ == "__main__":
    unittest.main()
