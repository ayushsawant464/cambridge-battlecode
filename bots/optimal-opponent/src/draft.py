"""Deterministic Drafting Algorithm & Triad Selection for Cambridge Battlecode 2026.

Exclusively selects from our 6-champion meta pool:
- Vesper Vale (1)
- Marcella (6)
- Vendetta (2)
- Heart of Ruin (11)
- Ryth (0)
- Prism (5)
"""

import struct
import cambc
from cambc import ChampionDraft, Team, CampType, game_map

# Priority order of our meta pool
META_POOL = [
    ChampionDraft.VESPER_VALE,    # 1 - Eco hyper-carry / kiter
    ChampionDraft.MARCELLA,        # 6 - Stun-immune banker / frontline anchor
    ChampionDraft.VENDETTA,        # 2 - Camp clearer / reset assassin
    ChampionDraft.HEART_OF_RUIN,   # 11 - AoE CC dive initiator
    ChampionDraft.RYTH,            # 0 - Disruption tank / scaling STR
    ChampionDraft.PRISM,           # 5 - Artillery battery / gem focus
]


def analyze_map():
    """Evaluates static map properties during the draft phase."""
    w = game_map.width()
    h = game_map.height()
    total_tiles = w * h
    hole_count = game_map.holes().count()
    hole_density = hole_count / max(1, total_tiles)

    camps = []
    for group in game_map.camp_groups():
        camps.extend(group.camps())
    heavy_pve_count = sum(
        1 for c in camps if c.is_elk() or c.is_golem() or c.is_monolith()
    )
    cluster_count = sum(
        1 for c in camps if c.is_gem_cluster() or c.is_gold_cluster()
    )

    return {
        "width": w,
        "height": h,
        "is_large": total_tiles >= 4900,
        "is_small": total_tiles <= 1600,
        "is_hole_dense": hole_density >= 0.08,
        "is_heavy_pve": heavy_pve_count >= 6,
        "is_cluster_rich": cluster_count >= 8,
    }


def select_best_pick(ally_picks, enemy_picks, team_size, map_features):
    """Calculates optimal next draft pick according to hierarchy, counters, and map conditions."""
    available = [champ for champ in META_POOL if champ not in ally_picks]
    if not available:
        # Fallback to any legal pick if meta pool exhausted (should not happen for <= 5 picks)
        return [p for p in range(12) if p not in ally_picks][0]

    # Rule 1: 3-Champion Maps (The Core Triad: Vesper + Marcella + Counter)
    if team_size == 3:
        if ChampionDraft.VESPER_VALE in available and ChampionDraft.VESPER_VALE not in ally_picks:
            return ChampionDraft.VESPER_VALE
        if ChampionDraft.MARCELLA in available and ChampionDraft.MARCELLA not in ally_picks:
            return ChampionDraft.MARCELLA
        # Pick 3: Dynamic Counter Adaptation against enemy draft
        if (ChampionDraft.CASSI_AND_ISSAC in enemy_picks or ChampionDraft.STELLAR in enemy_picks):
            if ChampionDraft.HEART_OF_RUIN in available:
                return ChampionDraft.HEART_OF_RUIN
            if ChampionDraft.VENDETTA in available:
                return ChampionDraft.VENDETTA
        if map_features["is_hole_dense"] or map_features["is_small"]:
            if ChampionDraft.HEART_OF_RUIN in available:
                return ChampionDraft.HEART_OF_RUIN
        if ChampionDraft.VENDETTA in available:
            return ChampionDraft.VENDETTA
        return available[0]

    # Rule 3: 4-Champion Maps (The Quad)
    if team_size == 4:
        if ChampionDraft.VESPER_VALE in available:
            return ChampionDraft.VESPER_VALE
        if ChampionDraft.MARCELLA in available:
            return ChampionDraft.MARCELLA
        if ChampionDraft.VENDETTA in available:
            return ChampionDraft.VENDETTA
        if map_features["is_heavy_pve"] and ChampionDraft.RYTH in available:
            return ChampionDraft.RYTH
        if ChampionDraft.HEART_OF_RUIN in available:
            return ChampionDraft.HEART_OF_RUIN
        return available[0]

    # Rule 4: 5-Champion Maps (The Quintet)
    if team_size == 5:
        if ChampionDraft.VESPER_VALE in available:
            return ChampionDraft.VESPER_VALE
        if ChampionDraft.MARCELLA in available:
            return ChampionDraft.MARCELLA
        if ChampionDraft.VENDETTA in available:
            return ChampionDraft.VENDETTA
        if ChampionDraft.HEART_OF_RUIN in available:
            return ChampionDraft.HEART_OF_RUIN
        if map_features["is_cluster_rich"] and ChampionDraft.PRISM in available:
            return ChampionDraft.PRISM
        if ChampionDraft.RYTH in available:
            return ChampionDraft.RYTH
        return available[0]

    return available[0]


def play():
    """Draft turn entrypoint invoked each draft round."""
    team_size = cambc.draft.team_size()
    ally_picks = cambc.draft.current_draft(Team.ALLY)
    enemy_picks = cambc.draft.current_draft(Team.ENEMY)

    map_features = analyze_map()
    best_pick = select_best_pick(ally_picks, enemy_picks, team_size, map_features)

    # Encode draft summary into 1,024 byte frozen draft memory
    # Byte 0: team_size, Byte 1: hole_dense, Byte 2: heavy_pve, Byte 3: cluster_rich
    draft_meta = bytearray(16)
    draft_meta[0] = team_size
    draft_meta[1] = 1 if map_features["is_hole_dense"] else 0
    draft_meta[2] = 1 if map_features["is_heavy_pve"] else 0
    draft_meta[3] = 1 if map_features["is_cluster_rich"] else 0
    draft_meta[4] = 1 if map_features["is_large"] else 0
    cambc.draft_memory.submit(bytes(draft_meta))

    cambc.draft.pick(best_pick)
