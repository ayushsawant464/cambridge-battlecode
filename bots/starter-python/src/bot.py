"""Master Bot Implementation for Cambridge Battlecode 2026.

Hardened multi-goal strategic engine with:
- Multi-horizon evaluation (Win condition, Altar conversion, Camp economy, Combat micro, Survivability).
- Static map & camp pre-caching for O(1) loop lookups and zero fuel exhaustion.
- Single-pass native Bitboard DistanceField pathfinding with multi-goal fallback.
- Frame-perfect combat micro: basic attack + ability attack-reset combos + tangential kiting.
"""
import math
import cambc
from cambc import (
    game_map, Team, ItemType, ConsumableType, PassiveType,
    Bitboard, Vec2
)
from shared_mem import (
    SharedMemoryCoordinator,
    DIRECTIVE_FARM, DIRECTIVE_RALLY, DIRECTIVE_ESCORT_BANKER,
    DIRECTIVE_CONTEST_ALTAR, DIRECTIVE_RETREAT, DIRECTIVE_ENDGAME_RUSH,
    CAPTURE_NONE, CAPTURE_CLEARING, CAPTURE_HOLDING, CAPTURE_COMPLETED,
    ALTAR_FREE, ALTAR_ALLY_LOCKED, ALTAR_ENEMY_LOCKED, ALTAR_CONTESTED
)


def distance(a: Vec2, b: Vec2) -> int:
    return a.chebyshev_distance(b)


def tiles_around(position: Vec2, radius: int) -> Bitboard:
    b = Bitboard()
    b.draw_chebyshev(position, radius)
    return b


def get_terrain_blocked(avoid_respawns: Bitboard = None) -> Bitboard:
    blocked = game_map.walls() | game_map.holes() | game_map.altars() | game_map.spawn_region(Team.ENEMY)
    if avoid_respawns:
        blocked |= avoid_respawns
    return blocked


def get_blocked_tiles(avoid_respawns: Bitboard = None) -> Bitboard:
    blocked = (
        game_map.walls() | game_map.holes() | game_map.altars()
        | game_map.spawn_region(Team.ENEMY) | cambc.vision.champion_tiles()
        | cambc.vision.camp_tiles() | cambc.vision.teleport_tiles()
    )
    if avoid_respawns:
        blocked |= avoid_respawns
    me = cambc.me()
    if me.is_alive():
        blocked.set(me.position(), False)
    return blocked


class Bot:
    def __init__(self):
        self.role = None
        self.item_strategy = None
        self.prev_health = None
        self.all_camp_spawns = None
        self.cached_altars = None
        self.has_altars = True
        self.archetype = "STANDARD_MACRO"
        self.cached_camps = None
        self.all_camp_goals = None
        self.camp_cooldowns = {}

    def init_champion(self, me: cambc.Champion):
        passive = me.passive()
        if passive == PassiveType.BONUS_GOLD:
            self.role = "carry"
            self.item_strategy = [ItemType.POWER_SHARD_OF_STRENGTH]
        elif passive == PassiveType.STUN_IMMUNITY:
            self.role = "banker"
            self.item_strategy = [ItemType.DURABILITY_SHARD_OF_HEALTH, ItemType.POWER_SHARD_OF_HEALTH]
        elif passive == PassiveType.RESET_COOLDOWNS_ON_KILL:
            self.role = "assassin"
            self.item_strategy = [ItemType.POWER_SHARD_OF_STRENGTH, ItemType.MONSTER_SHARD_OF_STRENGTH]
        elif passive == PassiveType.MISSING_HEALTH_DAMAGE:
            self.role = "diver"
            self.item_strategy = [ItemType.DURABILITY_SHARD_OF_HEALTH, ItemType.POWER_SHARD_OF_FOCUS]
        elif passive == PassiveType.HEALTH_STRENGTH:
            self.role = "tank"
            self.item_strategy = [ItemType.POWER_SHARD_OF_HEALTH, ItemType.DURABILITY_SHARD_OF_HEALTH]
        elif passive == PassiveType.GEM_FOCUS:
            self.role = "artillery"
            self.item_strategy = [ItemType.POWER_SHARD_OF_FOCUS, ItemType.POWER_SHARD_OF_STRENGTH]
        else:
            self.role = "carry"
            self.item_strategy = [ItemType.POWER_SHARD_OF_STRENGTH]

        self.prev_health = me.health()

        # Cache static map features once to eliminate runtime fuel waste
        self.cached_altars = [p for p in game_map.altars().positions()]
        self.has_altars = len(self.cached_altars) > 0
        max_dim = max(game_map.width(), game_map.height())
        if not self.has_altars:
            self.archetype = "0_ALTAR_BRAWLER"
            if self.role == "banker":
                self.item_strategy = [ItemType.POWER_SHARD_OF_STRENGTH, ItemType.DURABILITY_SHARD_OF_HEALTH]
        elif max_dim <= 35:
            self.archetype = "MICRO_ARENA"
        elif max_dim >= 75:
            self.archetype = "GIANT_MACRO"
        else:
            self.archetype = "STANDARD_MACRO"

        self.all_camp_spawns = Bitboard()
        self.all_camp_goals = Bitboard()
        self.cached_camps = []

        for g in game_map.camp_groups():
            tiles = g.spawn_tiles()
            self.all_camp_spawns |= tiles
            self.all_camp_goals |= tiles
            pos_list = tiles.positions()
            center = pos_list[0] if pos_list else Vec2(0, 0)
            hp = sum(c.base_stats().base_health for c in g.camps())
            str_val = sum(c.base_stats().base_strength for c in g.camps())
            self.cached_camps.append({
                "group": g,
                "tiles": tiles,
                "center": center,
                "gem_val": g.gem_value(),
                "gold_val": g.gold_value(),
                "total_hp": hp,
                "total_str": str_val,
            })

    def buy_items(self, me: cambc.Champion):
        """Purchases role-specific items and combat shards."""
        if self.item_strategy is None:
            self.init_champion(me)

        for shard in self.item_strategy:
            count = me.gold_count() // shard.cost()
            if count > 0 and me.can_buy(shard, count):
                try:
                    me.buy(shard, count)
                except cambc.Error:
                    pass
                break

    def step_towards(self, me: cambc.Champion, goals: Bitboard, avoid_mask: Bitboard = None) -> bool:
        """Fast native DistanceField pathing separating terrain gradient from dynamic obstacles."""
        if not me.can_move():
            return False
        origin = me.position()
        if goals.is_set(origin):
            return False

        terrain = get_terrain_blocked(avoid_mask)
        valid_goals = goals & ~terrain
        if valid_goals.is_empty():
            return False

        field = cambc.DistanceField()
        field.compute_to(terrain & ~valid_goals, valid_goals, tiles_around(origin, 0), cambc.Bitboard())

        # Occupied landing tiles cannot be entered
        occupied = cambc.vision.champion_tiles() | cambc.vision.camp_tiles() | cambc.vision.teleport_tiles()
        occupied.set(origin, False)
        physically_blocked = terrain | occupied

        reachable = physically_blocked.reachable_tiles(origin, me.base_stats().base_move_speed)
        candidates = [origin, *reachable.positions()]
        best_step = min(candidates, key=field.get)
        if best_step != origin and field.get(best_step) < field.get(origin):
            try:
                return me.move_absolute(best_step)
            except cambc.Error:
                return False
        return False

    def execute_ranged_combat(self, me: cambc.Champion, target) -> bool:
        """Ranged combat micro: max-range attack + reset combo + tangential kiting."""
        if not target:
            return False
        try:
            if not target.is_visible():
                return False
            t_pos = target.position()
        except cambc.Error:
            return False

        slot0 = me.abilities()[0]
        attack_tiles = me.attack_tiles()
        in_range = attack_tiles.is_set(t_pos)

        # If already in range, basic attack first
        if in_range and me.can_attack():
            try:
                me.attack(target)
                if not me.can_attack() and slot0.is_attack_reset() and slot0.is_ready():
                    slot0.use()
                    if me.can_attack() and target.is_visible() and target.health() > 0 and me.attack_tiles().is_set(target.position()):
                        me.attack(target)
            except cambc.Error:
                pass
            return True

        # If not in range, step in if safe
        if not in_range and me.can_move():
            try:
                if me.move_towards(t_pos):
                    return True
                else:
                    # Tangential kiting escape
                    my_pos = me.position()
                    dist = distance(my_pos, t_pos)
                    if dist <= 2:
                        dx = 1 if my_pos.x > t_pos.x else -1
                        dy = 1 if my_pos.y > t_pos.y else -1
                        escape_tile = Vec2(my_pos.x + dx, my_pos.y + dy)
                        if not get_blocked_tiles().is_set(escape_tile):
                            me.move_towards(escape_tile)
                        else:
                            pivot_tile = Vec2(my_pos.x - dy, my_pos.y + dx)
                            if not get_blocked_tiles().is_set(pivot_tile):
                                me.move_towards(pivot_tile)
                    return True
            except cambc.Error:
                return False
        return False

    def execute_melee_combat(self, me: cambc.Champion, target) -> bool:
        """Melee Move + Attack and Double-Attack reset execution."""
        if not target:
            return False
        try:
            if not target.is_visible():
                return False
            t_pos = target.position()
        except cambc.Error:
            return False

        attack_tiles = me.attack_tiles()
        in_range = attack_tiles.is_set(t_pos)

        # If not in range, step in
        if not in_range and me.can_move():
            try:
                me.move_towards(t_pos)
                if target.is_visible():
                    in_range = me.attack_tiles().is_set(target.position())
            except cambc.Error:
                return False

        if in_range and me.can_attack():
            try:
                if target.is_visible():
                    me.attack(target)

                    slot0, slot1 = me.abilities()
                    if not me.can_attack() and slot0.is_attack_reset() and slot0.is_ready():
                        try:
                            slot0.use()
                            if target.is_visible() and me.can_attack() and target.health() > 0:
                                me.attack(target)
                        except cambc.Error:
                            pass
                    elif not me.can_attack() and slot1.is_attack_reset() and slot1.is_ready():
                        try:
                            slot1.use()
                            if target.is_visible() and me.can_attack() and target.health() > 0:
                                me.attack(target)
                        except cambc.Error:
                            pass

                    # Only dash against enemy champions for stun, not camps
                    if (not isinstance(target, cambc.Camp)) and slot1.is_dash() and slot1.is_ready() and target.is_visible() and target.health() > 0 and me.can_cast():
                        my_pos = me.position()
                        cur_t = target.position()
                        free_tiles = tiles_around(cur_t, 1) & tiles_around(my_pos, 2) & ~get_blocked_tiles()
                        for tile in free_tiles.positions():
                            try:
                                if slot1.use(tile):
                                    break
                            except cambc.Error:
                                continue
                return True
            except cambc.Error:
                return False
        return False

    def is_favorable_fight(self, me: cambc.Champion, enemy: cambc.Champion) -> bool:
        """Calculates whether we are mathematically favored or guaranteed to win a combat engagement."""
        try:
            if not enemy.is_visible() or enemy.health() <= 0:
                return False
            enemy_hp = enemy.health()
            my_hp = me.health()

            my_str = me.strength()
            enemy_str = enemy.strength()

            # Calculate our immediate 1-turn burst damage
            my_burst = my_str
            slot0, slot1 = me.abilities()
            if slot0.is_attack_reset() and slot0.is_ready():
                my_burst += my_str
            elif slot1.is_attack_reset() and slot1.is_ready():
                my_burst += my_str

            # 1. Immediate Lethal Execution: Can we kill the enemy this turn?
            if my_burst >= enemy_hp:
                return True

            # 2. Free Range Advantage / Kiting:
            # If we are ranged (range >= 4) and enemy is melee (range == 1):
            dist = distance(me.position(), enemy.position())
            if me.attack_range() >= 4 and enemy.attack_range() == 1:
                if dist >= 2:
                    return True

            # 3. Turns-to-Kill (TTK) vs Turns-to-Die (TTD):
            my_dps = max(1.0, my_str)
            enemy_dps = max(1.0, enemy_str)

            ttk = math.ceil(enemy_hp / my_dps)
            ttd = math.ceil(my_hp / enemy_dps)

            # Favorable if we kill them strictly before they kill us
            return ttk < ttd
        except cambc.Error:
            return True

    def find_best_move(self, me: cambc.Champion) -> None:
        """Multi-Goal Strategic Evaluator aligning instant micro with the long-term win condition."""
        current_round = cambc.round_number()
        origin = me.position()
        dist_to_altar = min(distance(origin, a) for a in self.cached_altars) if self.has_altars else 9999
        my_score = cambc.global_submitted_gems(Team.ALLY)
        enemy_score = cambc.global_submitted_gems(Team.ENEMY)
        delta_score = my_score - enemy_score
        rounds_left = 2000 - current_round
        carried_gems = me.gem_count()

        # =====================================================================
        # GOAL 1: MACRO MATCH WIN STATE & TIEBREAKER PRESERVATION
        # =====================================================================
        # If enemy is about to hit 1,000 gems, immediately abort all farming to contest altar
        if self.has_altars and enemy_score >= 900:
            altar_goals = Bitboard()
            for a in self.cached_altars:
                altar_goals |= tiles_around(a, 1)
            self.step_towards(me, altar_goals)
            enemies = cambc.vision.champions(Team.ENEMY)
            if enemies:
                self.execute_melee_combat(me, enemies[0]) if me.attack_range() == 1 else self.execute_ranged_combat(me, enemies[0])
            return

        # Endgame deadline banking: ensure carried gems are banked before round 2000 ends
        time_to_bank = dist_to_altar + math.ceil(carried_gems / 10) + 12
        is_endgame_bank = (rounds_left <= time_to_bank) and (carried_gems >= 1)

        # Dynamic banking threshold:
        # On small/medium maps (<= 45 tiles), bank at >= 1 gem to guarantee zero gem feed on death!
        # On large maps, bank at >= 3 gems or >= 1 gem when within 16 tiles of an altar.
        if self.has_altars:
            if max(game_map.width(), game_map.height()) <= 45:
                should_bank = carried_gems >= 1
            else:
                should_bank = (
                    is_endgame_bank
                    or (carried_gems >= 3)
                    or (carried_gems >= 1 and dist_to_altar <= 16)
                )
        else:
            should_bank = False

        # =====================================================================
        # GOAL 2: OBJECTIVE BANKING CONVERSION & ALTAR CONTROL
        # =====================================================================
        if should_bank and self.has_altars:
            if carried_gems >= 20 and self.role == "banker":
                SharedMemoryCoordinator.write_banker_status(int(me), True, True, 1)

            # Check if adjacent to an altar
            for altar in self.cached_altars:
                if distance(origin, altar) <= cambc.constants.SUBMIT_GEMS_RANGE:
                    if cambc.vision.has_altar_lock(altar):
                        lock = cambc.vision.altar_lock_at(altar)
                        if lock and lock.is_enemy():
                            try:
                                me.attack(lock)
                                return
                            except cambc.Error:
                                pass
                        break
                    else:
                        try:
                            me.submit_gems(altar)
                            return
                        except cambc.Error:
                            pass

            # Path towards nearest altar; if step succeeds, return; else fall through
            altar_goals = Bitboard()
            for a in self.cached_altars:
                altar_goals |= tiles_around(a, cambc.constants.SUBMIT_GEMS_RANGE)
            if self.step_towards(me, altar_goals):
                return

        # =====================================================================
        # GOAL 3: COMBAT & ENEMY DENIAL (Targeting High-Value Carries / Defense)
        # =====================================================================
        enemies = cambc.vision.champions(Team.ENEMY)
        if enemies:
            target_enemy = enemies[0]
            for e in enemies:
                if not self.has_altars:
                    if e.health() < target_enemy.health():
                        target_enemy = e
                else:
                    if e.gem_count() > target_enemy.gem_count():
                        target_enemy = e

            dist_to_enemy = distance(origin, target_enemy.position())
            # Only pursue if enemy is in attack range, carries gems >= 2, contests altar, or on 0-altar map
            near_altar = False
            if self.has_altars:
                near_altar = min(distance(target_enemy.position(), a) for a in self.cached_altars) <= 6

            should_engage = (
                dist_to_enemy <= me.attack_range()
                or target_enemy.gem_count() >= 2
                or near_altar
                or not self.has_altars
            )

            if should_engage:
                if self.is_favorable_fight(me, target_enemy):
                    if me.attack_range() > 1:
                        if self.execute_ranged_combat(me, target_enemy):
                            return
                    else:
                        if self.execute_melee_combat(me, target_enemy):
                            return
                else:
                    # Unfavorable trade: do NOT commit to a losing fight!
                    # If enemy threatens us in attack range, step back toward allied spawn
                    if dist_to_enemy <= target_enemy.attack_range() and me.can_move():
                        if self.step_towards(me, game_map.spawn_region(Team.ALLY)):
                            return

        # =====================================================================
        # GOAL 4: SURVIVAL & ASSET PRESERVATION (Recall & Safe Retreat)
        # =====================================================================
        at_spawn = game_map.spawn_region(Team.ALLY).is_set(origin)
        if not at_spawn and me.health() < me.max_health() * 0.35:
            # Check for active threats within attack range
            threats_nearby = bool(enemies)
            if not threats_nearby:
                for c in cambc.vision.camps():
                    try:
                        if distance(origin, c.position()) <= c.attack_range():
                            threats_nearby = True
                            break
                    except cambc.Error:
                        pass

            if threats_nearby and me.can_move():
                self.step_towards(me, game_map.spawn_region(Team.ALLY))
                return

            # Safe retreat: step into bush if adjacent before channeling
            bushes = game_map.bushes() & tiles_around(origin, 1)
            if not bushes.is_empty() and me.can_move():
                try:
                    me.move_towards(bushes.positions()[0])
                except cambc.Error:
                    pass
            try:
                me.recall()
                return
            except cambc.Error:
                pass

        # =====================================================================
        # GOAL 5: CAMP CAPTURE & REWARD CLAIMING (Holding or Stepping In)
        # =====================================================================
        visible_tiles = cambc.vision.visible_tiles()
        for cdata in self.cached_camps:
            tiles = cdata["tiles"]
            if not (tiles & visible_tiles).is_empty():
                try:
                    if isinstance(cdata["group"].state(), game_map.CampGroupRewardAvailable):
                        # If standing on spawn tile, hold position for the 5-round capture
                        if tiles.is_set(origin):
                            return
                        # If nearby (e.g. ranged champion cleared camp from distance), step in to capture!
                        if distance(origin, cdata["center"]) <= 8:
                            if self.step_towards(me, tiles):
                                return
                except cambc.Error:
                    pass

        # =====================================================================
        # GOAL 6: ATTACK CAMP IN RANGE
        # =====================================================================
        visible_camps = cambc.vision.camps()
        if visible_camps and me.can_attack():
            attack_tiles = me.attack_tiles()
            target_camp = None
            for c in visible_camps:
                try:
                    if c.is_visible() and attack_tiles.is_set(c.position()) and c.health() > 0:
                        target_camp = c
                        break
                except cambc.Error:
                    pass
            if target_camp:
                if me.attack_range() > 1:
                    self.execute_ranged_combat(me, target_camp)
                else:
                    self.execute_melee_combat(me, target_camp)
                return

        # =====================================================================
        # GOAL 7: EPISODIC MAP MEMORY & MULTI-GOAL CAMP ROUTING (V-05 Fix)
        # =====================================================================
        for i, cdata in enumerate(self.cached_camps):
            tiles = cdata["tiles"]
            if not (tiles & visible_tiles).is_empty():
                try:
                    state = cdata["group"].state()
                    if isinstance(state, game_map.CampGroupRespawning):
                        self.camp_cooldowns[i] = current_round + state.timer
                    elif isinstance(state, game_map.CampGroupAlive):
                        self.camp_cooldowns.pop(i, None)
                except cambc.Error:
                    pass

        avoid_respawns = Bitboard()
        active_camp_goals = Bitboard()

        for i, cdata in enumerate(self.cached_camps):
            tiles = cdata["tiles"]
            respawn_round = self.camp_cooldowns.get(i, 0)
            if current_round < respawn_round:
                if respawn_round - current_round <= 2:
                    avoid_respawns |= tiles
                continue
            active_camp_goals |= tiles

        moved = self.step_towards(me, active_camp_goals, avoid_respawns)

        # Fresh attack pipeline: after moving, if a camp is now in range, strike immediately!
        if moved and me.can_attack():
            fresh_camps = cambc.vision.camps()
            if fresh_camps:
                attack_tiles = me.attack_tiles()
                for c in fresh_camps:
                    try:
                        if c.is_visible() and attack_tiles.is_set(c.position()) and c.health() > 0:
                            if me.attack_range() > 1:
                                self.execute_ranged_combat(me, c)
                            else:
                                self.execute_melee_combat(me, c)
                            break
                    except cambc.Error:
                        pass

        # =====================================================================
        # GOAL 8: STRATEGIC VISION & RECONNAISSANCE (Warding)
        # =====================================================================
        if me.ward_cooldown() == 0:
            raw_ward_tiles = me.ward_placement_tiles()
            safe_ward_tiles = (
                raw_ward_tiles
                & ~self.all_camp_spawns
                & ~cambc.vision.ward_tiles(Team.ALLY)
                & ~get_blocked_tiles()
            )
            # Only test up to 3 tiles to strictly cap fuel consumption
            for tile in safe_ward_tiles.positions()[:3]:
                try:
                    if me.place_ward(tile):
                        break
                except cambc.Error:
                    continue

    def play_turn(self):
        me = cambc.me()

        # Gatekeeper 1: Dead Champion Lifecycle Safety
        if not me.is_alive():
            self.buy_items(me)
            SharedMemoryCoordinator.update_sync_master_if_eligible(me)
            return

        if self.role is None:
            self.init_champion(me)

        # Gatekeeper 2: Channeling State Safety
        if me.is_submitting_gems() or me.is_teleporting() or me.is_recalling():
            return

        # Clock sync master update
        SharedMemoryCoordinator.update_sync_master_if_eligible(me)

        # Shop before leaving spawn
        at_spawn = game_map.spawn_region(Team.ALLY).is_set(me.position())
        if at_spawn:
            self.buy_items(me)

        # Execute multi-goal decision engine
        self.find_best_move(me)
