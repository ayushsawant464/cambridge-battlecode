#include <cambc.h>
#include "draft.h"
#include <algorithm>
#include <array>
#include <vector>

void play_draft() {
    using cambc::champion_draft;
    const auto chosen = cambc::draft::current_draft(cambc::team::ally);
    const int max_dim = std::max(cambc::map::width(), cambc::map::height());
    
    // Adaptive Meta Pool:
    // Small maps (<= 45): Heart of Ruin is Pick 1 for 2-tile dash area stun & low-HP missing scaling!
    std::vector<champion_draft> meta_pool;
    if (max_dim <= 45) {
        meta_pool = {
            champion_draft::heart_of_ruin, // Pick 1 priority on small maps
            champion_draft::marcella,      // Stun-immune anchor
            champion_draft::vesper_vale,   // Ranged carry
            champion_draft::vendetta,      // Reset assassin
            champion_draft::ryth,          // Area stun tank
            champion_draft::prism
        };
    } else {
        // Large maps: Vesper Vale & Marcella anchor economy and uninterrupted tributes
        meta_pool = {
            champion_draft::vesper_vale,
            champion_draft::marcella,
            champion_draft::vendetta,
            champion_draft::ryth,
            champion_draft::heart_of_ruin,
            champion_draft::prism
        };
    }

    for (auto pick : meta_pool) {
        if (std::find(chosen.begin(), chosen.end(), pick) == chosen.end()) {
            cambc::draft::pick(pick);
            return;
        }
    }

    for (int i = 0; i < 12; ++i) {
        auto pick = static_cast<champion_draft>(i);
        if (std::find(chosen.begin(), chosen.end(), pick) == chosen.end()) {
            cambc::draft::pick(pick);
            return;
        }
    }
}
