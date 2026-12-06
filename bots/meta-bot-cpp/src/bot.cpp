// Champion decisions. main.cpp dispatches here after the draft.
#include <cambc.h>
#include "bot.h"
#include <array>
#include <iostream>
#include "random.h"
#include <cstdint>
#include <span>
#include <variant>
#include <utility>
#include <vector>
#include <algorithm>
#include <cmath>

using cambc::vec2;
using cambc::team;

namespace {

int distance(vec2 a, vec2 b) {
    return static_cast<int>(a.chebyshev_distance(b));
}

cambc::bitboard tiles_around(vec2 position, int radius) {
    cambc::bitboard tiles;
    tiles.clear();
    tiles.draw_chebyshev(position, radius);
    return tiles;
}

cambc::bitboard blocked_tiles() {
    auto blocked = cambc::map::walls() | cambc::map::holes() | cambc::map::altars()
        | cambc::map::spawn_region(team::enemy) | cambc::vision::champion_tiles()
        | cambc::vision::camp_tiles() | cambc::vision::teleport_tiles();
    blocked.set(cambc::self().position(), false);
    return blocked;
}

bool move_towards_closest(cambc::bitboard goals) {
    auto& me = cambc::self();
    if (!me.can_move() || goals.is_set(me.position()))
        return false;

    const auto blocked = blocked_tiles();
    goals &= ~blocked | cambc::vision::camp_tiles();
    if (goals.is_empty())
        return false;

    if (goals.count() == 1 && !blocked.is_set(goals.positions()[0])) {
        try {
            return me.move_towards(goals.positions()[0]);
        } catch (...) {
            return false;
        }
    }

    const auto path_walls = blocked & ~goals;
    cambc::distance_field field;
    cambc::bitboard visited;
    try {
        field.compute_to(path_walls, goals, tiles_around(me.position(), 0), visited);
    } catch (...) {
        return false;
    }

    auto step = me.position();
    for (auto tile : blocked.reachable_tiles(step, me.base_stats().base_move_speed).positions()) {
        if (field.get(tile) < field.get(step)) step = tile;
    }

    if (step != me.position()) {
        try {
            return me.move_absolute(step);
        } catch (...) {
            return false;
        }
    }
    return false;
}

// Attack and chain instant attack-reset abilities
template<class Target>
bool attack_or_combo(const Target& target) {
    auto& me = cambc::self();
    if (!me.can_attack() || !target.is_visible() || target.health() <= 0)
        return false;

    if (!me.attack_tiles().is_set(target.position()))
        return false;

    try {
        me.attack(target);
    } catch (...) {
        return false;
    }

    // Chain attack resets if available
    auto abilities = me.abilities();
    if (!me.can_attack() && abilities[0].is_attack_reset() && abilities[0].is_ready()) {
        try {
            abilities[0].use();
            if (me.can_attack() && target.is_visible() && target.health() > 0 && me.attack_tiles().is_set(target.position())) {
                me.attack(target);
            }
        } catch (...) {}
    } else if (!me.can_attack() && abilities[1].is_attack_reset() && abilities[1].is_ready()) {
        try {
            abilities[1].use();
            if (me.can_attack() && target.is_visible() && target.health() > 0 && me.attack_tiles().is_set(target.position())) {
                me.attack(target);
            }
        } catch (...) {}
    }
    return true;
}

// Check closed-form combat favorability (TTK vs TTD)
bool is_favorable_fight(const cambc::champion& me, const cambc::champion& enemy) {
    if (!enemy.is_visible() || enemy.health() <= 0)
        return false;

    const float enemy_hp = enemy.health();
    const float my_hp = me.health();
    const float my_str = me.strength();
    const float enemy_str = enemy.strength();

    // 1. Immediate Lethal Execute
    float my_burst = my_str;
    auto abilities = me.abilities();
    if (abilities[0].is_attack_reset() && abilities[0].is_ready()) my_burst += my_str;
    else if (abilities[1].is_attack_reset() && abilities[1].is_ready()) my_burst += my_str;

    if (my_burst >= enemy_hp) return true;

    // 2. Free Kite Advantage
    const int dist = distance(me.position(), enemy.position());
    if (me.attack_range() >= 4 && enemy.attack_range() == 1 && dist >= 2)
        return true;

    // 3. Turns to kill vs turns to die
    const int ttk = static_cast<int>(std::ceil(enemy_hp / std::max(1.0f, my_str)));
    const int ttd = static_cast<int>(std::ceil(my_hp / std::max(1.0f, enemy_str)));

    return ttk < ttd;
}

} // anonymous namespace

void Bot::buy_items() {
    auto& me = cambc::self();
    // 100% investment into Power Shards of Strength for scaling kill damage
    const auto strength_item = cambc::item_type::power_shard_of_strength;
    const unsigned count_str = me.gold_count() / strength_item.cost();
    if (count_str && me.can_buy(strength_item, count_str)) {
        try { me.buy(strength_item, count_str); } catch (...) {}
    }
}

void Bot::play_turn() {
    auto& me = cambc::self();
    if (!me.is_alive()) {
        buy_items();
        return;
    }

    if (me.is_recalling() || me.is_submitting_gems() || me.is_teleporting()
        || (!me.can_move() && !me.can_attack()))
        return;

    const auto origin = me.position();
    const bool at_spawn = cambc::map::spawn_region(team::ally).is_set(origin);
    if (at_spawn) buy_items();

    const bool has_altars = (cambc::map::altars().count() > 0);
    const int map_max_dim = std::max(cambc::map::width(), cambc::map::height());
    const int current_round = cambc::round_number();
    const int rounds_left = 2000 - current_round;
    const unsigned carried_gems = me.gem_count();

    // =====================================================================
    // GOAL 1: ALTAR BANKING & LOCK EXPLOITATION (GameRules line 238 compliant)
    // =====================================================================
    if (has_altars && carried_gems > 0) {
        int min_altar_dist = 9999;
        for (auto altar : cambc::map::altars().positions()) {
            min_altar_dist = std::min(min_altar_dist, distance(origin, altar));
        }

        const int time_to_bank = min_altar_dist + static_cast<int>(std::ceil(carried_gems / 10.0f)) + 12;
        const bool is_endgame = (rounds_left <= time_to_bank);

        bool should_bank = is_endgame;
        if (map_max_dim <= 45) {
            should_bank |= (carried_gems >= 6) || (carried_gems >= 1 && min_altar_dist <= 6);
        } else {
            should_bank |= (carried_gems >= 15) || (carried_gems >= 2 && min_altar_dist <= 12);
        }

        if (should_bank) {
            cambc::bitboard altar_goals;
            altar_goals.clear();
            for (auto altar : cambc::map::altars().positions()) {
                if (distance(origin, altar) <= cambc::constants::submit_gems_range) {
                    if (cambc::vision::has_altar_lock(altar)) {
                        auto lock = cambc::vision::altar_lock_at(altar);
                        if (lock.is_enemy()) {
                            // Enemy lock blocks tributes: break it!
                            try { me.attack(lock); return; } catch (...) {}
                        } else {
                            // Allied lock allows our team to tribute! (GameRules.md:238)
                            try { me.submit_gems(altar); return; } catch (...) {}
                        }
                    } else {
                        try { me.submit_gems(altar); return; } catch (...) {}
                    }
                }
                // Always add approach tiles regardless of lock visibility to eliminate fog ping-pong
                altar_goals |= tiles_around(altar, cambc::constants::submit_gems_range);
            }
            if (move_towards_closest(altar_goals)) return;
        }
    }

    // =====================================================================
    // GOAL 2: SURVIVAL RETREAT & RECALL (Aggro-safe recall)
    // =====================================================================
    if (!at_spawn && me.health() < me.max_health() * 0.35f) {
        bool enemies_nearby = !cambc::vision::champions(team::enemy).empty();
        bool camps_hitting_us = false;
        for (const auto& camp : cambc::vision::camps()) {
            if (distance(origin, camp.position()) <= camp.attack_range()) {
                camps_hitting_us = true;
                break;
            }
        }

        // If actively taking hits, do not channel an interrupted recall; step to safety!
        if ((enemies_nearby || camps_hitting_us) && me.can_move()) {
            if (move_towards_closest(cambc::map::spawn_region(team::ally))) return;
        }

        if (!camps_hitting_us) {
            try { me.recall(); return; } catch (...) {}
        }
    }

    // =====================================================================
    // GOAL 3: COMBAT & ENEMY DENIAL (Winning Trades Only)
    // =====================================================================
    const auto enemies = cambc::vision::champions(team::enemy);
    if (!enemies.empty()) {
        const auto* target_enemy = &enemies[0];
        for (const auto& e : enemies) {
            if (!has_altars) {
                if (e.health() < target_enemy->health()) target_enemy = &e;
            } else {
                if (e.gem_count() > target_enemy->gem_count()) target_enemy = &e;
            }
        }

        const int dist_to_enemy = distance(origin, target_enemy->position());
        bool near_altar = false;
        if (has_altars) {
            for (auto a : cambc::map::altars().positions()) {
                if (distance(target_enemy->position(), a) <= 6) { near_altar = true; break; }
            }
        }

        const bool should_engage = (dist_to_enemy <= me.attack_range())
            || (target_enemy->gem_count() >= 2)
            || near_altar
            || !has_altars;

        if (should_engage) {
            if (is_favorable_fight(me, *target_enemy)) {
                if (attack_or_combo(*target_enemy)) return;
                if (me.can_move()) {
                    try {
                        if (me.move_towards(target_enemy->position())) return;
                    } catch (...) {}
                }
            } else {
                // Unfavorable trade: step back toward ally spawn if in enemy threat range
                if (dist_to_enemy <= target_enemy->attack_range() && me.can_move()) {
                    if (move_towards_closest(cambc::map::spawn_region(team::ally))) return;
                }
            }
        }
    }

    // =====================================================================
    // GOAL 4: CAMP REWARD CAPTURE (Step into reward tiles)
    // =====================================================================
    const auto current_visible = cambc::vision::visible_tiles();
    for (const auto& group : cambc::map::camp_groups()) {
        const auto spawns = group.spawn_tiles();
        if ((spawns & current_visible).is_empty())
            continue; // Guard against api_not_in_vision exception

        try {
            if (std::holds_alternative<cambc::map::camp_group_reward_available>(group.state())) {
                if (spawns.is_set(origin)) return; // Hold position for capture
                if (!spawns.positions().empty() && distance(origin, spawns.positions()[0]) <= 8) {
                    if (move_towards_closest(spawns)) return;
                }
            }
        } catch (...) {}
    }

    // =====================================================================
    // GOAL 5: PIPELINED CAMP CLEARING (Prioritize attacks in range before moving)
    // =====================================================================
    // Pre-move attack check (vital for ranged champions who cannot attack after moving!)
    if (me.can_attack()) {
        for (const auto& camp : cambc::vision::camps()) {
            if (camp.is_visible() && me.attack_tiles().is_set(camp.position()) && camp.health() > 0) {
                if (attack_or_combo(camp)) return;
            }
        }
    }

    static const auto camp_groups = [] {
        std::vector<std::pair<cambc::map::camp_group, cambc::bitboard>> groups;
        for (const auto& group : cambc::map::camp_groups()) groups.emplace_back(group, group.spawn_tiles());
        return groups;
    }();
    static const auto camp_spawns = [] {
        cambc::bitboard tiles;
        tiles.clear();
        for (const auto& [group, spawns] : camp_groups) tiles |= spawns;
        return tiles;
    }();

    auto goals = camp_spawns;
    const auto visible = cambc::vision::visible_tiles();
    for (const auto& [group, spawns] : camp_groups) {
        if (!(spawns & visible).is_empty()) {
            try {
                if (std::holds_alternative<cambc::map::camp_group_respawning>(group.state())) {
                    goals &= ~spawns;
                }
            } catch (...) {}
        }
    }

    const bool moved = move_towards_closest(goals);

    // Melee champions can attack after moving:
    if (moved && me.can_attack()) {
        for (const auto& camp : cambc::vision::camps()) {
            if (camp.is_visible() && me.attack_tiles().is_set(camp.position()) && camp.health() > 0) {
                if (attack_or_combo(camp)) break;
            }
        }
    }
}
