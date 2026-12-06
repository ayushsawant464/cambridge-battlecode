# Cambridge Battlecode 2026 (`cambc2026a`)

Strategy research, red-team audit suite, and Python & C++20 bot implementations for **Cambridge Battlecode 2026 (`cambc2026a`)**.

---

## 1. Competition Brief

Cambridge Battlecode 2026 is a multi-agent strategy programming competition where two teams of AI-controlled **champions** compete on `30×30` to `100×100` grid maps under **Chebyshev ($L_\infty$) distance**.

### Core Game Loop
1. **Draft Phase:** Teams simultaneously pick **3–5 unique champions** from a 12-champion roster (`Ryth`, `Vesper Vale`, `Vendetta`, `Cassi & Issac`, `Stellar`, `Prism`, `Marcella`, `Willow`, `Ren`, `Varg`, `Tavi`, `Heart of Ruin`). The full map is visible during drafting, and the draft phase can write up to **1,024 bytes** into a frozen `DraftMemoryBuffer`.
2. **PvE Clearing & Capturing:** Maps contain neutral monster camps (**Wolf**, **Elk**, **Golem**, **Gem/Gold Clusters**, and **Monolith**). Once every monster in a connected camp group is defeated, occupying a spawn tile uncontested for **5 rounds** captures the group's **gems** and **gold**.
3. **Economy & Shopping:** Champions spend earned gold on their spawn tiles (or while dead) on stat shards, emblems, and consumables (such as wards and altar locks).
4. **Banking & Combat:** Carried gems do not count toward score until channeled at an **altar** (`ceil(gems / 10)` turns). Slain champions drop carried gems and grant kill gold.

### Win Conditions & Tiebreakers
- **Instant Victory:** First team to tribute **1,000 gems** wins immediately.
- **2,000-Round Limit:** If neither team reaches 1,000 gems by round 2,000, tiebreaks are evaluated in order:
  1. Tributed Gems
  2. Lifetime Gold Earned
  3. Champion Kills
  4. Team B (second-acting team in round 1)

### Engine Constraints
- **Sandboxed Wasm Execution:** Each champion runs in an isolated Wasmtime instance with deterministic per-turn instruction **fuel** budgets (`100,000` for C++/Rust, `500,000` for OCaml, `2,500,000` for Python; `10×` on Draft Turn 1, `2×` on Match Turn 1).
- **Zero Shared Vision:** Allies cannot see each other's fog-of-war observations directly; runtime team communication is strictly limited to an **8-byte `SharedMemoryBuffer`**.

---

## 2. What We Tried & Engineering Progression

### Phase 1: Environment Modeling, Counter Matrix & Red-Team Audit
- Documented the complete engine ABI and mechanics in [`game_environment_model.md`](game_environment_model.md) and built a $12 \times 12$ analytical matchup matrix and role evaluator in [`champion_counter_graph.md`](champion_counter_graph.md) and [`tools/strategy_engine.py`](tools/strategy_engine.py).
- Narrowed champion selection to a **6-Champion Meta Pool**:
  - **Vesper Vale (1):** `+33%` gold passive, ranged kiting, attack reset, 2-tile dash.
  - **Marcella (6):** `100%` stun immunity, `+2` gold per tributed gem, frontline anchor.
  - **Vendetta (2):** `70` base STR, cooldown resets on kill, 2-tile dash.
  - **Heart of Ruin (11):** Missing-HP damage scaling, self-shield, 2-tile area-stun dash.
  - **Ryth (0):** `1,200` base HP, 4-range AoE stun, bonus HP-to-STR scaling.
  - **Prism (5):** `+1.5` Focus per carried gem, 4-range stun & AoE burst.
- Authored [`strategy_spec.md`](strategy_spec.md) and performed a 20-point red-team failure audit ([`tests/vulnerabilities.txt`](tests/vulnerabilities.txt)) backed by **21 unit regression tests** in [`tests/`](tests/). Critical bugs caught during auditing included:
  - **V-01 / V-02:** Static camp-tier lists causing 80-tile low-yield marches and 4-champion swarm cannibalization on single camps.
  - **V-03:** Permanent camp bricking caused by placing indestructible wards (`ward_lifetime = -1`) on monster spawn tiles.
  - **V-04:** Traversing respawning camp tiles when `respawn_timer <= 2`, delaying camp regeneration indefinitely.
  - **V-13 / V-14:** Shared-memory camp ID truncation above `63` on large maps and overwriting adjacent bitfields.
  - **V-16 / V-17 / V-19:** Ranged move-then-attack cooldown exceptions, illegal actions while channeling, and calling `position()` on dead champions.

### Phase 2: Python Bot Iterations (`baseline-python` → `meta-bot-python`)
Starting from the provided [`bots/baseline-python`](bots/baseline-python) (random draft, single random stat shard, basic `DistanceField` routing), we built [`bots/meta-bot-python`](bots/meta-bot-python):
- **Map-Adaptive Drafting ([`draft.py`](bots/meta-bot-python/src/draft.py)):** Analyzes map dimensions, hole density, heavy PvE camp counts, and clusters during the `10×`-fuel draft turn, encoding map flags into `DraftMemoryBuffer`.
- **8-Byte Coordination ([`shared_mem.py`](bots/meta-bot-python/src/shared_mem.py)):** Bit-packed target camp state, priority-filtered enemy sightings, altar/banker flags, and dynamic sync-master election when lower-handle allies die.
- **Multi-Goal Gameplay ([`bot.py`](bots/meta-bot-python/src/bot.py)):** Pre-cached static camp geometry, role-specific shard builds, round-2000 endgame banking & enemy 900-gem altar contest overrides, TTK vs. TTD fight filtering, attack-reset combo chaining, tangential boundary kiting, aggro-safe bush recalls, `DistanceField` camp routing with respawn tracking, and spawn-tile-masked warding.

**Local Python Progression vs. `baseline-python`:**
- **`00collision` (`41×41`):** Progressed from early `0`-gem stalls → `217–232` loss → `256–312` (`29` kills) → **`612–314` win** (`4,996` vs `3,360` gold, `19` kills / `4` deaths vs `0` kills / `43` deaths).
- **`00ambush` (`100×100`):** Progressed from `204–531` loss → `324` → `440` → **`539–531` narrow win**.

### Phase 3: Online Ladder Reality Check & Pivot to C++20 (`meta-bot-cpp`)
Online ladder matches exposed critical bottlenecks in the Python bot (including `0–1006` in 762 rounds on a `40×40` map and `15–1007` in 1,327 rounds on a `50×65` map):
1. Python's Wasm fuel/interpreter overhead left tight margins on complex turns.
2. `meta-bot-python` exited early on *any* altar lock instead of tributing through **allied** altar locks (permitted by `GameRules.md`).
3. Ranged champions lost their attack allowance when moving first instead of checking attacks pre-move.

We pivoted to **[`bots/meta-bot-cpp`](bots/meta-bot-cpp)** (C++20 compiled to `wasm32-wasip1` with `-msimd128`, bulk memory, and Wasm exceptions):
- **Map-Size-Adaptive Draft ([`draft.cpp`](bots/meta-bot-cpp/src/draft.cpp)):** Prioritizes `Heart of Ruin` → `Marcella` → `Vesper Vale` → `Vendetta` on compact maps (`max_dim <= 45`) for early 2-tile stun-dash pressure, and `Vesper Vale` → `Marcella` → `Vendetta` → `Ryth` on larger macro maps.
- **Fixed Altar Lock Logic ([`bot.cpp`](bots/meta-bot-cpp/src/bot.cpp)):** Attacks enemy altar locks to break them, while tributing directly under allied altar locks.
- **Pipelined Camp Clearing & Micro:** Checks in-range camp attacks *before* moving (preserving ranged attacks), chains attack-reset abilities (`attack_or_combo`), evaluates closed-form TTK vs. TTD trades (`is_favorable_fight`), and retreats toward spawn instead of channeling an interrupted recall while under fire.

### Verified Match Results (`meta-bot-cpp` vs. `baseline-python`)
| Map | Size | Outcome | Score (Gems) | Gold Earned | K / D | Crashes |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `00collision` | `41×41` | **Win (Round 1,739)** | **1,006** – 72 | **12,869** – 2,640 | 36/0 – 0/44 | 0 |
| `00ambush` | `100×100` | **Win (Round 2,000)** | **741** – 531 | **4,752** – 3,378 | 0/15 – 0/71 | 0 |

---

## 3. Repository Structure

```text
.
├── bots/
│   ├── meta-bot-cpp/          # Final C++20 Wasm bot (best performance)
│   ├── meta-bot-python/       # Hardened Python bot + 8-byte shared memory protocol
│   ├── baseline-python/       # Competition baseline Python bot
│   ├── starter-python/        # Python workspace bot
│   └── optimal-opponent/      # Local benchmark harness copy
├── cmake/                     # WASI C++20 toolchain CMake configuration
├── maps/                      # 40 competition .map26a maps (00* and 01*)
├── sdk/                       # Official C++, Python, Rust, and OCaml SDKs
├── tests/                     # Red-team vulnerability catalog & 21 unit tests
├── tools/                     # Analytical draft engine & map probe bot
├── GameRules.md               # Official cambc2026a ruleset
├── BotAPIPython.md            # Official Python SDK API reference
├── game_environment_model.md  # Engine contract & memory model specification
├── champion_counter_graph.md  # 12x12 counter matrix & draft role theory
├── strategy_spec.md           # Hardened macro/micro strategy specification
└── cambc.toml                 # Workspace SDK configuration (v3.0.5)
```

---

## 4. Running Locally & Testing

> **Note:** The `cambc` CLI binary (`~95 MB`) and compiled `.cambc/` build/venv caches are excluded via `.gitignore`. Place the `cambc` binary from the Cambridge Battlecode platform in the repository root (or on your `PATH`).

### Run Unit Regression Tests
```bash
python3 -m unittest discover -s tests -v
```

### Build & Run Matches with `cambc`
```bash
# Build the C++ bot
./cambc build bots/meta-bot-cpp --release

# Run C++ bot vs baseline Python on 00collision
./cambc run bots/meta-bot-cpp bots/baseline-python --map 00collision

# Run on a large map and export JSON match stats
./cambc run bots/meta-bot-cpp bots/baseline-python --map 00ambush --statistics stats.json --json
```

---

## 5. Key Takeaways & Next Steps
- **C++ over Python for tight fuel/tempo:** Moving to C++20 eliminated fuel pressure and immediately pushed `00collision` from ~612 gems at round 2,000 to a **1,006-gem knockout win in round 1,739**.
- **Edge-case engine rules matter:** Allied altar-lock behavior and ranged move/attack mutual exclusion had outsized impact on real match scores.
- **Open improvements for `meta-bot-cpp`:** Porting decentralized camp claiming (via 8-byte shared memory) and active non-reset ability casts (e.g., `Heart of Ruin` dash stun / `Ryth` AoE stun) from the spec into `bot.cpp` to stop camp crowding on `100×100` maps and raise PvP kill conversion.
