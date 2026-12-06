# Cambridge Battlecode 2026 (cambc2026a) — Environment & Engine Specification

**Document Version:** 1.0.0  
**Target Environment:** Cambridge Battlecode 2026 (`cambc2026a`)  
**Engine Contract:** Native Wasm Host / C++ Engine C-ABI (`cambc.h`, `_cambc`, `constants.py`)  

---

## 1. Executive Overview & Win Conditions

### 1.1 Match Objective
The primary objective of Cambridge Battlecode 2026 is to harvest **gems** from neutral monster camps, transport them across the map, and **tribute** them at sacred **altars**. Tributed gems permanently increment team victory points. Carried gems do not count toward victory and are vulnerable to theft or destruction upon unit death.

```
       [Neutral Camp Defeated] 
                  │
                  ▼
         [5-Round Capture] ──► Champions Receive Carried Gems + Gold
                  │
                  ▼
         [Travel to Altar]
                  │
                  ▼
         [Channeled Tribute] ──► Permanent Team Score (Tributed Gems)
```

### 1.2 Win Conditions & Termination Rules
1. **Instant Victory (Tribute Threshold):**  
   The first team whose cumulative tributed gems satisfy:
   $$\text{Global Tributed Gems} \ge 1,000$$
   immediately wins the match at the instant the tribute channel resolves at turn start.

2. **Round Limit (Turn 2,000 Termination):**  
   If neither team achieves 1,000 tributed gems by the conclusion of round 2,000 (`MAX_ROUNDS = 2000`), the match concludes immediately, and the winner is determined by a strict four-tiered tiebreaker hierarchy.

### 1.3 Tiebreaker Hierarchy
At round 2,000, tiebreaks are evaluated in the following deterministic sequence:

| Priority | Tiebreaker Metric | Evaluation Criteria | Rules & Edge Cases |
| :---: | :--- | :--- | :--- |
| **1** | **Tributed Gems** | Higher global tributed gems wins | Strictly permanent score; carried gems are completely ignored. |
| **2** | **Lifetime Gold Earned** | Higher cumulative earned gold wins | Sum of all gold earned across the entire match (from camps, kills, passives). Gold spent on items does **not** decrease this total. Tavi shop refunds do **not** count as earned gold. |
| **3** | **Champion Kills** | Higher total enemy champion kills wins | Cumulative enemy champion casualties inflicted. (Killing Cassi & Issac awards 1 kill). |
| **4** | **Team B Advantage** | **Team B wins automatically** | If metrics 1–3 are identical, Team B (the team that acted second in round 1) is awarded victory. |

> [!IMPORTANT]
> The starting team alternates every round. Team A starts odd rounds (1, 3, 5, ...), and Team B starts even rounds (2, 4, 6, ...). If all metrics are tied at round 2,000, Team B wins because Team A possessed the initial tempo advantage on Round 1.

---

## 2. Engine Execution Model & Resource Budgets

### 2.1 WebAssembly Runtime (Wasmtime)
The game engine compiles and executes bot binaries inside sandboxed WebAssembly (Wasm) virtual machines managed via Wasmtime. Execution is strictly single-threaded, synchronous, and deterministic across different host hardware architectures.

- **Instruction Counting via Fuel:** Determinism is enforced by counting execution instructions as Wasmtime **fuel**. One fuel unit roughly approximates one machine instruction.
- **Turn Suspension & Resumption:** If a bot exhausts its fuel budget before calling `cambc.end_turn()` or yielding, the Wasm instance is suspended at its exact program counter and call stack. In the subsequent round, execution resumes from that exact point of suspension.
- **No Fuel Carryover:** Unused fuel at turn completion does **not** carry over to subsequent turns.

### 2.2 Language Fuel Allocations
Different programming languages incur varying runtime overheads (e.g., garbage collection, interpreter loop overhead). The engine balances compute equity by assigning language-specific fuel budgets proportional to C++ baseline efficiency:

| Language | Per-Turn Fuel Budget | Multiplier vs C++ | Draft Turn 1 Budget | Match Turn 1 Budget |
| :--- | :---: | :---: | :---: | :---: |
| **C++ / Rust** | **100,000** (100k) | $1.0\times$ | **1,000,000** (1.0M) | **200,000** (200k) |
| **OCaml** | **500,000** (500k) | $5.0\times$ | **5,000,000** (5.0M) | **1,000,000** (1.0M) |
| **Python** | **2,500,000** (2.5M) | $25.0\times$ | **25,000,000** (25.0M) | **5,000,000** (5.0M) |

#### Boost Multipliers:
- **Draft Turn 1 ($10\times$):** Allows initial precomputations (global map BFS, path caching, distance field pre-allocations, draft tree search).
- **Match Turn 1 ($2\times$):** Provides initial bot setup budget (allocating bitboards, reading draft memory, building spatial indices).

### 2.3 Memory Architecture & Inter-Bot Communication
Every champion runs in an isolated Wasm runtime instance. Champions cannot access each other's memory address space directly. Inter-agent communication is strictly governed by two hardware-emulated buffers:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        Draft Memory (1,024 Bytes)                     │
│  Phase: Draft Only (Write-Once / Freezes) ──► Match Phase (Read-Only)  │
└────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────┐
│                        Shared Memory (8 Bytes)                         │
│  Phase: Entire Match (Read / Write by All Teammates Every Turn)         │
└────────────────────────────────────────────────────────────────────────┘
```

#### A. Draft Memory (`DraftMemoryBuffer`)
- **Capacity:** Exactly **1,024 bytes** (`DRAFT_MEMORY_BYTES = 1024`).
- **Write Lifecycle:** Writable exclusively during the draft phase via `cambc.draft_memory.submit(data)`. Each submit replaces the buffer contents.
- **Freeze Transition:** Once the drafting phase concludes, the 1,024 bytes freeze permanently.
- **Match Phase Access:** In match gameplay, all allied champions have read-only access (`bytes(cambc.draft_memory)` or indexing `cambc.draft_memory[i]`). Attempting to write raises `ErrorCode.INVALID_ACTION_MEMORY_DRAFT_FROZEN`.

#### B. Shared Memory (`SharedMemoryBuffer`)
- **Capacity:** Exactly **8 bytes** (`SHARED_MEMORY_BYTES = 8`).
- **Read/Write Operations:** Readable and writable by every living and dead champion on the team throughout every round of the match.
- **Isolation:** Opponents cannot inspect or tamper with your team's shared memory buffer.
- **API Methods:** Single byte indexing (`buf[offset] = val`, `val = buf[offset]`) or batch operations (`buf.read(offset, out)`, `buf.write(offset, data)`).
- **Strategy & Bit Packing:** Must be packed using bit manipulation or `struct.pack`/`unpack` (e.g., 64 bits to store enemy sightings, active camp targets, altar locks, or team state machines).

---

## 3. Map Structure, Terrain & Symmetries

### 3.1 Dimensions & Coordinate Space
- **Grid Extents:** Maps are rectangular grids with dimensions ranging from $30 \times 30$ up to $100 \times 100$ tiles:
  $$W, H \in [30, 100]$$
- **Coordinate System:** 2D Cartesian integer vector `Vec2(x, y)`:
  - Origin `(0, 0)` is at the **South-West (bottom-left)** corner.
  - $+x$ extends **East (right)**: $x \in [0, W - 1]$.
  - $+y$ extends **North (up)**: $y \in [0, H - 1]$.

### 3.2 Metric Space: Chebyshev Metric ($L_\infty$)
Game mechanics (movement, attack range, spell ranges, ability splash radii, altar tribute adjacency) operate strictly under the **Chebyshev distance metric** ($L_\infty$ / King's move metric):

$$D_{\text{Chebyshev}}(p_1, p_2) = \max(|x_1 - x_2|, |y_1 - y_2|)$$

- Diagonals count as exactly **1 tile distance**.
- A radius of $R$ defines a square of dimensions $(2R + 1) \times (2R + 1)$ centered at the origin tile.
- *Exception:* Euclidean radius $L_2$ ($\sqrt{\Delta x^2 + \Delta y^2}$) is available as a utility helper via `Bitboard.draw_circle()`, but combat ranges and grid adjacency use Chebyshev distance (`Vec2.chebyshev_distance()`, `Bitboard.draw_chebyshev()`).

### 3.3 Terrain Tile Primitives
The game world contains five distinct static terrain types:

| Terrain Type | Blocks Movement? | Blocks Vision? | Can Dash Over? | Can TP Crystal Reach? | Key Mechanical Properties |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Wall** | **Yes** | **Yes** | **No** | **No** (Destination must be free) | Complete optical and kinetic barrier. Teleport crystal ignores intervening walls but cannot land on them. |
| **Hole** | **Yes** | **No** | **Yes** | **Yes** (Intervening) | Optical transparency (units can see across). Blocks standard walk, but can be traversed by Dash abilities and Teleport Crystal. Cannot land on holes. |
| **Bush** | **No** | **Conditional** | **Yes** | **Yes** | Full movement permeability. External sight cannot penetrate. Inside a bush, the player sees out and through the connected bush cluster. |
| **Altar** | **Yes** | **No** | **No** | **No** (Cannot land) | Sacred stone structure used for gem tributes. Champions tribute while standing adjacent ($D_{\text{Chebyshev}} \le 1$). Can receive an Altar Lock. |
| **Spawn Region** | **Opponents Only** | **No** | **Yes** | **Yes** (Allies only) | Allied champions spawn here, heal to full at turn end, and access the item shop. Opponents are physically prohibited from entering. |

### 3.4 Map Symmetries
Maps are procedurally or hand-crafted with strict geometric symmetries (`cambc.Symmetry`). Bot drafting algorithms can deduce the enemy spawn and camp layout via reflection transformations:

```python
class Symmetry(IntEnum):
    HORIZONTAL = 0    # Reflected across vertical axis: (x, y) -> (W - 1 - x, y)
    VERTICAL = 1      # Reflected across horizontal axis: (x, y) -> (x, H - 1 - y)
    ROTATIONAL180 = 2 # Rotated 180 degrees: (x, y) -> (W - 1 - x, H - 1 - y)
```

The SDK provides native C++ accelerated spatial transforms:
- `Vec2.reflect_horizontal()`, `Vec2.reflect_vertical()`, `Vec2.rotate_180()`
- `Bitboard.reflect_horizontal()`, `Bitboard.reflect_vertical()`, `Bitboard.rotate_180()`, `Bitboard.reflect(symmetry)`

---

## 4. Vision & Fog-of-War Architecture

### 4.1 Vision Model: Symmetric Shadowcasting
Vision computation is calculated using **Symmetric Shadowcasting** (based on Albert Ford's algorithm).
- **Champion Vision Radius:** Exactly **8 tiles** Chebyshev (`vision_radius = 8.0`).
- **Ward Vision Radius:** Exactly **6 tiles** Chebyshev (`ward_vision_radius = 6.0`).
- **Monsters Vision Radius:** Exactly **8 tiles** Chebyshev (monsters see through bushes and cannot be ambushed from foliage).

```
         Wall / Bush (Blocks external ray)
Viewer ───────► [ X ] ───────► (Shadow / Unseen)
Viewer ───────► [ H ] ───────► [ Target ] (Holes do not block rays)
```

### 4.2 Bush Cluster Vision Mechanics
Bushes provide tactical concealment with distinct internal vs. external rules:
1. **Outside Looking In:** If a champion is outside a bush tile, line of sight terminates at the bush border. The bush tile itself and all tiles behind it are obscured (fog-of-war).
2. **Inside Looking Out:** If a champion stands inside a bush tile, the entire 8-connected cluster of contiguous bush tiles becomes completely transparent to that champion. The champion can see through the entire cluster, sees all other units inside that cluster, and casts line-of-sight rays outward into open terrain.
3. **Cluster to Cluster:** Standing in Bush Cluster $A$ does **not** grant vision into an unconnected Bush Cluster $B$.

### 4.3 Asymmetric Fog-of-War (Zero Ally Shared Vision)
> [!IMPORTANT]
> **Allies DO NOT share vision.**  
> Champion $A$ can only see tiles within its personal vision field (its 8-tile sight radius plus the 6-tile radius of its own active ward). What Champion $B$ observes is completely invisible to Champion $A$ unless transmitted through the 8-byte shared memory buffer.

### 4.4 Wards (Trinkets)
Every champion carries a free personal ward mechanism:
- **Placement Range:** Up to **2 tiles** Chebyshev (`ward_placement_radius = 2.0`).
- **Active Limit:** Maximum **1 active ward** per champion (`active_wards = 1`). Placing a new ward immediately deactivates and removes the champion's previous ward.
- **Recharge Cooldown:** Requires **10 owner turn ends** to recharge 1 ward charge (`ward_cooldown = 10`).
- **Durability & Lifetime:** Wards are permanent (`ward_lifetime = -1`), cannot be damaged, and cannot be destroyed by enemy basic attacks.
- **Ally vs Enemy Ward Visibility:** Allied wards and their vision cones are visible to the owner champion. Enemy wards are visible only when inside the champion's active line of sight.

### 4.5 Hidden Obstruction Collision & Tile Reveal Rule
When a champion attempts to step, dash, or teleport into a destination tile that appears free on their fog-of-war map, but is secretly occupied by an unseen enemy (e.g., hidden in a bush):
1. The movement/spell execution fails and returns `False` (in C++: returns `false` without throwing `cambc::error`).
2. The blocked tile is immediately revealed to the acting champion for the remainder of the round (`tile_reveal_rounds = 1`).
3. **No action allowance is lost:** The champion retains their movement allowance, spell cooldown, or consumable crystal. The bot may immediately choose an alternative destination and act again on the same turn.
4. *Contrast:* Attempting to move into a tile **already known** to be occupied raises an immediate runtime error (`ErrorCode.INVALID_ACTION_MOVE_BAD_DESTINATION`).

---

## 5. Exact Turn & Round Execution Sequence

The engine executes each round through two distinct phases: Phase 1 (Neutral & Environmental Upkeep) and Phase 2 (Champion Turns).

```mermaid
sequenceDiagram
    autonumber
    Note over Engine, Neutral Camps: Phase 1: Environment & Neutral Upkeep
    Engine->>Neutral Camps: 1. Respawn camps (timer == 0 & spawn unblocked)
    Engine->>Engine: 2. Update active wards & lingering spells
    Engine->>Neutral Camps: 3. Resolve camp captures (5-round timer countdown)
    Engine->>Neutral Camps: 4. Camp turns (Turn Start zero-timers -> Attack nearest -> Turn End timer dec)

    Note over Engine, Team B: Phase 2: Champion Turns (Alternating Teams)
    loop Each Champion Turn (Ordered by Priority -> Draft Order)
        Engine->>Engine: 5. Turn Start: Resolve zero-timers (Respawn, Buffs, Channels)
        Engine->>Engine: 6. Channel Completion (Tribute completes, Recall arrives, TP arrives)
        Engine->>Engine: 7. Action Phase (Move, Attack, Cast Spell, Ward, Consumable, Shop)
        Engine->>Engine: 8. Turn End: Decrement timers (Channels, Buffs, Cooldowns)
        Engine->>Engine: 9. Spawn Healing (Heal to full if alive on team spawn)
    end
```

### 5.1 Phase 1: Environment & Neutral Upkeep (Round Start)

1. **Camp Respawn Resolution:**
   - For all camp groups in `CampGroupRespawning`: If the respawn timer has reached zero, the engine checks whether all spawn tiles of the group are vacant.
   - If **all** spawn tiles are free of champions, wards, and locks, the entire group respawns simultaneously at full health.
   - If **any** spawn tile is occupied or obstructed, the respawn of the **entire group is delayed** by 1 round until all constituent tiles are clear.
2. **Spell & Ward Updates:**
   - Existing area-of-effect spells and ward states are updated. Expired temporary effects are cleared.
3. **Camp Capture Resolution:**
   - Evaluated for all camp groups where all member monsters are dead (`CampGroupRewardAvailable`).
   - If an uncontested team occupies at least one spawn tile of the camp:
     - If newly occupied: A **5-round capture countdown** initiates (`capture_time = 5`).
     - If uncontested and already in progress: The countdown timer decrements by 1.
     - If the capture timer reaches zero: Rewards (total gold and gems) are distributed among all allied champions occupying the camp region at that moment. The camp group immediately transitions to `CampGroupRespawning`.
   - **Contested / Vacated Reset:** If enemy champions enter the region (contested) or all allied champions leave the region (vacated), the capture timer **resets to 5 rounds immediately**. Additional allies do not accelerate capture.
4. **Camp AI Turns:**
   - Every living camp monster executes its turn in sequence:
     - **Turn Start:** Expire zero-timer buffs/debuffs (e.g., stuns expiring).
     - **Action (if awake):** Evaluates all enemy champions within attack range. Attacks the **nearest champion** (breaking ties by lowest handle). Deals damage equal to monster Strength. (Cluster camps have Strength 0 and do not attack).
     - **Turn End:** Decrement active cooldowns and buff/debuff durations (including newly applied ones). Sleeping camps process cooldowns. If an awake camp has no champions in attack range for **2 consecutive rounds** (`camp_sleep_time = 2`), it falls asleep.

---

### 5.2 Phase 2: Champion Turns & Priority Scheduling

#### Alternating Team Priority:
- **Round Swapping:** The team that acts first alternates every round:
  - Odd rounds (1, 3, 5, ...): Team A acts first.
  - Even rounds (2, 4, 6, ...): Team B acts first.
- **Inter-Team Interleaving:** Teams alternate turns champion-by-champion:
  $$\text{Team First}[0] \to \text{Team Second}[0] \to \text{Team First}[1] \to \text{Team Second}[1] \to \dots$$

#### Intra-Team Priority Queue:
- Within a team, champions are scheduled according to their **Priority** rating (`champion.priority()`):
  $$\text{Priority Value: Higher acts first}$$
- **Tiebreaker:** If priority values are identical, execution order defaults to **Draft Order**.
- **Dynamic Priority Modification:** A champion may call `champion.set_priority(p)`. This change takes effect from the **next round** onward and persists until modified again.
- **Dead Champions Act:** Dead champions still receive a scheduled turn! While dead, they cannot move, attack, or cast spells, but they **can access the shop** to purchase equipment or consumables.

---

### 5.3 Anatomy of a Single Champion Turn

Each champion's turn executes through three rigid sequential sub-phases:

```
┌────────────────────────────────────────────────────────────────────────┐
│ 1. Turn Start (Zero-Timer Resolution)                                  │
│    • Respawn check (if dead & timer == 0, spawn on base with full HP) │
│    • Ward recharge increment                                           │
│    • Buff / Shield / Stun zero-timer expiration                        │
│    • Pending Channel Execution (Recall arrives, Tribute finishes)       │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│ 2. Action Economy Phase                                                │
│    • Up to 1 Move step (Melee allows Move+Attack; Ranged Move XOR Atk) │
│    • Up to 1 Basic Attack                                              │
│    • Up to 1 Champion Ability Cast (Shared limit across Slot 0 & 1)    │
│    • Consumables, Ward placement, Start/Cancel Channels, Shop          │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│ 3. Turn End (Timer Decrements & Spawn Upkeep)                          │
│    • Decrement active channel timers (Recall, Tribute, TP Crystal)     │
│    • Decrement ability cooldown timers (8-turn cooldown)               │
│    • Decrement active buff / shield / stun durations                   │
│    • Decrement ward recharge timer                                     │
│    • Spawn Healing: If alive on friendly spawn, heal to 100% max HP    │
└────────────────────────────────────────────────────────────────────────┘
```

#### Detailed Sub-phase Rules:
1. **Turn Start Execution:**
   - **Respawn:** If a dead champion's 60-round respawn counter (`respawn_time = 60`) reaches zero, and a friendly spawn tile is vacant, the champion materializes at full health with all ability cooldowns reset.
   - **Channel Arrival:** Channels whose timers reached zero at the previous turn end execute **now**:
     - *Recall:* Champion is instantly relocated to a vacant friendly spawn tile.
     - *Tribute:* Carried gems are deposited into global score.
     - *Teleport Crystal:* Champion teleports to destination tile.
2. **Action Phase Execution:**
   - Actions may be taken in any legal sequence (e.g., Attack then Move for Melee; Cast Spell then Move if compatible).
3. **Turn End Decrement & Upkeep:**
   - All timers tick down by 1. Channels that started during this turn tick their first decrement at this turn end.
   - **Spawn Healing:** Any living champion standing on an allied spawn tile at turn end restores `spawn_healing` ($1.0 = 100\%$) of their maximum health.

---

## 6. Champion Action Economy & Constraints

### 6.1 Per-Turn Action Budget
During a single turn, an active champion operates under the following resource constraints:

| Action Category | Turn Budget | Range (Chebyshev) | Mutual Exclusion / Compatibility Rules |
| :--- | :---: | :---: | :--- |
| **Basic Movement** | **1 tile** | 1 (8 directions) | **Melee:** Can move AND attack in either order.<br>**Ranged:** Movement and Basic Attack are **mutually exclusive**. Choosing one consumes the other allowance. |
| **Basic Attack** | **1 attack** | Melee: **1 tile**<br>Ranged: **3 tiles** | Requires line of sight. Deals damage equal to Strength. Can be refreshed via Attack Reset abilities. |
| **Ability Cast** | **1 cast** | Kitspecific | Shared allowance: Casting Slot 0 prevents casting Slot 1 on the same turn. Cooldown is 8 turn ends per slot. Spells tagged "Excludes walking" cannot share a turn with a movement step. |
| **Ward Placement** | Unlimited* | 2 tiles | Consumes 1 ward charge. Recharges over 10 owner turn ends. Maximum 1 active ward in the world per champion. |
| **Consumables** | Unlimited* | Tool-specific | Requires item in inventory (carry limit 1 of each type). |
| **Channels** | 1 start / 1 cancel | Adjacency | Starting a channel locks the champion out of other actions until complete or cancelled. 1 cancel per turn. |
| **Shopping** | Unlimited | On spawn | Buy shards/emblems/consumables. Requires standing on spawn tile or being dead (Tavi exempt). |

### 6.2 Melee vs. Ranged Action Mechanics

```
    MELEE CHAMPIONS                        RANGED CHAMPIONS
┌───────────────────────┐              ┌───────────────────────┐
│     [ Move 1 Tile ]   │              │     [ Move 1 Tile ]   │
│           +           │     VS       │          XOR          │
│   [ Basic Attack ]    │              │   [ Basic Attack ]    │
│  (In Either Order)    │              │ (Mutually Exclusive)  │
└───────────────────────┘              └───────────────────────┘
```

- **Ranged Mutual Exclusion:** A ranged champion must ordinarily choose between repositioning or attacking.
- **Attack-Reset Bypass:** Abilities with the `ATTACK_RESET` property immediately restore the champion's `can_attack()` flag. A ranged champion can move 1 tile, cast an attack-reset ability, and then legally execute a basic attack!

### 6.3 Ability Mechanics & Walking Exclusions
- **Ability Slots:** Every champion kit has exactly two ability slots (Slot 0 and Slot 1).
- **Cooldown:** Successfully casting an ability starts an **8-turn-end cooldown** on that specific slot (`cooldown = 8`).
- **Walking Compatibility:**
  - **Compatible:** The ability can be cast before or after moving on the same turn.
  - **Excludes Walking:** If the champion has already taken a step this turn, the spell cannot be cast (`ErrorCode.INVALID_ACTION_SPELL_CAST_ALREADY_MOVED`). Conversely, casting an "excludes walking" spell consumes the movement allowance, preventing subsequent walking (`ErrorCode.INVALID_ACTION_MOVE_EXCLUSIVE_SPELL_CAST`).

---

## 7. Complete Champion Roster & Mathematical Models

The game features **12 draft choices** producing **13 playable champion entities** (Draft choice #3 creates Cassi & Issac).

### 7.1 Master Champion Attributes & Base Stats Table

| Draft ID | Champion Name | Class | Base HP | HP Growth | Base STR | STR Growth | Base FOC | FOC Growth | Camp Dmg Mult | Passive Type |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **0** | **Ryth** | Melee | 1,200 | +100 | 45 | +5.0 | 100 | +10.0 | $1.0\times$ | `HEALTH_STRENGTH` |
| **1** | **Vesper Vale** | Ranged | 1,000 | +100 | 55 | +5.0 | 100 | +10.0 | $1.0\times$ | `BONUS_GOLD` |
| **2** | **Vendetta** | Melee | 1,000 | +100 | 70 | +6.0 | 100 | +10.0 | $1.0\times$ | `RESET_COOLDOWNS_ON_KILL` |
| **3a** | **Cassi** | Ranged | 600 | +65 | 30 | +3.0 | 70 | +13.0 | $1.0\times$ | *Linked Fate* |
| **3b** | **Issac** | Melee | 900 | +80 | 40 | +3.0 | 100 | +10.0 | $1.0\times$ | *Linked Fate* |
| **4** | **Stellar** | Ranged | 650 | +65 | 30 | +3.5 | 70 | +7.0 | $1.0\times$ | `NONE` |
| **5** | **Prism** | Ranged | 700 | +60 | 35 | +2.5 | 80 | +8.0 | $1.0\times$ | `GEM_FOCUS` |
| **6** | **Marcella** | Melee | 1,200 | +100 | 45 | +5.0 | 60 | +15.0 | $1.0\times$ | `STUN_IMMUNITY` |
| **7** | **Willow** | Ranged | 700 | +50 | 55 | +3.0 | 120 | +5.0 | $1.0\times$ | `NONE` |
| **8** | **Ren** | Melee | 900 | +100 | 35 | +5.0 | 100 | +9.0 | $1.0\times$ | `RETALIATION` |
| **9** | **Varg** | Melee | 1,000 | +100 | 40 | +5.0 | 100 | +10.0 | $1.0\times$ | `SPLASH_ATTACK` |
| **10** | **Tavi** | Ranged | 900 | +75 | 45 | +5.0 | 110 | +10.0 | $1.0\times$ | `REMOTE_SHOP` |
| **11** | **Heart of Ruin** | Melee | 1,000 | +100 | 30 | +3.5 | 100 | +12.0 | $1.0\times$ | `MISSING_HEALTH_DAMAGE` |

*Note:* Base attack range is 1 tile for Melee and 3 tiles for Ranged. Shard growth increments stats per purchased matching shard (cost 30g).

---

### 7.2 Detailed Kit Modeling & Mathematical Scaling Formulas

#### 0. Ryth (Melee Fighter / Disrupter)
- **Passive (`HEALTH_STRENGTH`):** Gains bonus Strength equal to 1.0% (`RYTH_HEALTH_STRENGTH_RATIO = 0.01`) of bonus health:
  $$\text{Strength} = \text{Base Strength} + \Delta\text{STR}_{\text{shards}} + 0.01 \times (\text{Max Health} - \text{Base Health})$$
- **Slot 0: Area Stun (`AOE_DAMAGE`):**
  - Effect: Deals $1.0 \times \text{Focus}$ damage to all enemies and camps in Chebyshev radius 1 around target tile, and stuns all targets hit for 1 round.
  - Range: 4 tiles | Radius: 1 tile | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Ground.
- **Slot 1: Attack Reset (`ATTACK_RESET`):**
  - Effect: Resets basic attack cooldown immediately.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.

#### 1. Vesper Vale (Ranged Marksman / Gold Engine)
- **Passive (`BONUS_GOLD`):** Gains **+33% bonus gold** on all gold acquired (`VESPER_VALE_BONUS_GOLD_PERCENT = 33`).
  - Stacks additively with Treasure Emblem (+20%):
    $$\text{Gold Earned} = \text{Base Gold} \times (1.0 + 0.33 + 0.20) = 1.53 \times \text{Base Gold}$$
- **Slot 0: Attack Reset (`ATTACK_RESET`):**
  - Effect: Resets basic attack cooldown (restores attack allowance for ranged combat).
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Dash (`DASH`):**
  - Effect: Moves up to 2 steps (including diagonals) along a legal path, crossing holes.
  - Range: 2 tiles | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Ground.

#### 2. Vendetta (Melee Assassin / Reset Specialist)
- **Passive (`RESET_COOLDOWNS_ON_KILL`):** Whenever Vendetta scores a kill on an enemy champion OR neutral camp monster, all her ability cooldowns immediately reset to 0.
- **Slot 0: Attack Reset (`ATTACK_RESET`):**
  - Effect: Resets basic attack cooldown.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Dash (`DASH`):**
  - Effect: Moves up to 2 steps along a legal path, traversing holes.
  - Range: 2 tiles | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Ground.

#### 3. Cassi & Issac (Dual Entity / Linked Fate)
- **Shared Passive (Linked Fate):**
  - Draft selection #3 yields two independent bot instances and entities: Cassi (Ranged caster) and Issac (Melee brawler).
  - Separate positions, separate carried bags, separate items, separate turn execution.
  - **Fatal Link:** If either Cassi or Issac dies, the other **dies instantly**. Both drop their carried gems, and the killer receives exactly 1 kill reward (100 gold + combined carried gems).
- **Cassi Kit:**
  - *Slot 0: Single-Target Damage (`DAMAGE`):* Deals $2.0 \times \text{Focus}$ damage. Range: 4 | Walk: **Excludes walking** | Targets: Enemy or Camp.
  - *Slot 1: Stun (`CC`):* Deals 0 damage; stuns target for 1 round. Range: 4 | Walk: **Compatible** | Targets: Enemy or Camp.
- **Issac Kit:**
  - *Slot 0: Attack Reset (`ATTACK_RESET`):* Resets basic attack cooldown. Range: Self | Walk: **Compatible** | Targets: Self.
  - *Slot 1: Dash (`DASH`):* Moves up to 2 steps. Range: 2 | Walk: **Compatible** | Targets: Ground.

#### 4. Stellar (Ranged Artillery Mage)
- **Passive (`NONE`):** No inherent passive.
- **Slot 0: Single-Target Damage (`DAMAGE`):**
  - Deals $2.0 \times \text{Focus}$ single-target damage.
  - Range: 4 tiles | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Enemy or Camp.
- **Slot 1: Area Damage (`AOE_DAMAGE`):**
  - Deals $1.4 \times \text{Focus}$ damage to all units in Chebyshev radius 1 (no stun).
  - Range: 4 tiles | Radius: 1 tile | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Ground.

#### 5. Prism (Ranged Gem-Battery Mage)
- **Passive (`GEM_FOCUS`):** Gains **+1.5 Focus per carried gem** (`PRISM_FOCUS_PER_GEM = 1.5`):
  $$\text{Effective Focus} = \text{Base Focus} + \Delta\text{FOC}_{\text{shards}} + 1.5 \times \text{Carried Gems}$$
  - *Dynamic trade-off:* Carrying 40 gems grants $+60\text{ Focus}$ (massive spell amplification), but tributing those gems removes the bonus immediately.
- **Slot 0: Damage & Stun (`AOE_DAMAGE` / `CC`):**
  - Deals $1.5 \times \text{Focus}$ damage and applies a 1-round stun to the target.
  - Range: 4 tiles | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Enemy or Camp.
- **Slot 1: Area Damage (`AOE_DAMAGE`):**
  - Deals $1.0 \times \text{Focus}$ damage in Chebyshev radius 1.
  - Range: 4 tiles | Radius: 1 tile | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Ground.

#### 6. Marcella (Melee Juggernaut / Economic Bulwark)
- **Passive (`STUN_IMMUNITY`):**
  - Permanently **immune to stuns**. Stun debuffs applied to Marcella are discarded.
  - Earns **+2 bonus gold per gem tributed** (`MARCELLA_TRIBUTE_GOLD_PER_GEM = 2`).
- **Slot 0: Enhanced Attack Reset (`ATTACK_RESET`):**
  - Resets basic attack cooldown. Marcella's next basic attack is enhanced: applies a **1-round stun** upon impact.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Single-Target Damage (`DAMAGE`):**
  - Deals $2.0 \times \text{Focus}$ damage.
  - Range: 4 tiles | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Enemy or Camp.

#### 7. Willow (Ranged Support / Healer)
- **Passive (`NONE`):** No inherent passive.
- **Slot 0: Ally Heal (`HEAL`):**
  - Restores up to $3.0 \times \text{Focus}$ health to an allied champion. (Cannot target self).
  - Range: 4 tiles | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Allies (excluding self).
- **Slot 1: Attack Reset (`ATTACK_RESET`):**
  - Resets basic attack cooldown.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.

#### 8. Ren (Melee Brawler / Punisher)
- **Passive (`RETALIATION`):** Whenever Ren suffers damage from any attacker, he immediately retaliates, dealing:
  $$\text{Retaliation Damage} = 0.2 \times \text{Focus} \quad (\text{REN\_RETALIATION\_FOCUS\_RATIO} = 0.2)$$
  - Triggers even if the incoming damage is lethal to Ren.
- **Slot 0: Damage & Stun (`DAMAGE` / `CC`):**
  - Deals $0.75 \times \text{Focus}$ damage and applies a 1-round stun.
  - Range: 4 tiles | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Enemy or Camp.
- **Slot 1: Dash (`DASH`):**
  - Moves up to 2 steps along a legal path.
  - Range: 2 tiles | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Ground.

#### 9. Varg (Melee Berserker / Cleaver)
- **Passive (`SPLASH_ATTACK`):** Basic attacks splash damage equal to $1.0 \times \text{Strength}$ onto all other enemies and camps within Chebyshev radius 1 (`VARG_SPLASH_RADIUS = 1.0`) of the primary target. Primary target is not struck twice.
- **Slot 0: Attack Reset (`ATTACK_RESET`):**
  - Resets basic attack cooldown.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Self-Shield (`SHIELD`):**
  - Grants a personal shield with absorption capacity:
    $$\text{Shield Value} = 2.5 \times \text{Focus}$$
  - Lasts for **5 turns** or until depleted.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.

#### 10. Tavi (Ranged Merchant / Tactician)
- **Passive (`REMOTE_SHOP`):**
  - Can purchase stat shards from **anywhere on the map** (no spawn tile required).
  - Consumables (Altar Lock, Teleport Crystal) still require standing on a spawn tile or being dead.
  - Health shards purchased away from spawn increase maximum health, but **do not heal current health**.
  - **Full Value Sell:** Tavi can sell equipment at spawn for **100% full gold refund**. Gold from refunds does not count toward lifetime earned gold for tiebreakers.
- **Slot 0: Attack Reset (`ATTACK_RESET`):**
  - Resets basic attack cooldown.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Damage & Stun (`DAMAGE` / `CC`):**
  - Deals $1.4 \times \text{Focus}$ damage and applies a 1-round stun.
  - Range: 4 tiles | Walk: **Excludes walking** | Cooldown: 8 turn ends | Targets: Enemy or Camp.

#### 11. Heart of Ruin (Melee Berserker / Area Disruptor)
- **Passive (`MISSING_HEALTH_DAMAGE`):** Deals up to **+50% bonus damage** on all damage dealt (basic attacks and ability landing), scaling linearly with missing health percentage:
  $$\text{Damage Multiplier} = 1.0 + 0.50 \times \left(1.0 - \frac{\text{Current Health}}{\text{Max Health}}\right)$$
  - Full HP ($100\%$): $+0\%$ bonus ($1.0\times$).
  - Half HP ($50\%$): $+25\%$ bonus ($1.25\times$).
  - Near 0 HP ($0\%$): $+50\%$ bonus ($1.50\times$).
  - Shields do **not** count as health in this calculation.
- **Slot 0: Self-Shield (`SHIELD`):**
  - Grants a personal shield with absorption capacity:
    $$\text{Shield Value} = 1.5 \times \text{Focus}$$
  - Lasts for **5 turns**.
  - Range: Self | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Self.
- **Slot 1: Stunning Area Dash (`DASH`):**
  - Dashes up to 2 steps to a legal destination tile.
  - **Arrival Detonation:** Deals $1.5 \times \text{Focus}$ damage to all tiles in Chebyshev radius 1 (8 surrounding tiles) and stuns all enemies and camps hit for 1 turn!
  - Landing damage is amplified by the missing-health passive:
    $$\text{Landing Damage} = 1.5 \times \text{Focus} \times \left[1.0 + 0.50 \times \left(1.0 - \frac{\text{Current HP}}{\text{Max HP}}\right)\right]$$
  - Range: 2 tiles | Radius: 1 tile | Walk: **Compatible** | Cooldown: 8 turn ends | Targets: Ground.

---

## 8. Neutral Camps, Aggro & Group Captures

### 8.1 Monster Roster & Attributes
Neutral camps are distributed across the map and provide all non-passive gold and gems in the game:

| Monster Name | Camp Type Enum | Health | Strength | Attack Range | Sight Range | Gold Reward | Gem Reward | Respawn Cooldown |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Wolf** | `WOLF` | 1,350 | 20 | 3 | 8 | 40 | 4 | 40 rounds |
| **Elk** | `ELK` | 2,400 | 60 | 4 | 8 | 90 | 15 | 60 rounds |
| **Golem** | `GOLEM` | 5,000 | 120 | 4 | 8 | 160 | 36 | 80 rounds |
| **Gem Cluster** | `GEM_CLUSTER` | 120 | 0 | 0 | 8 | 0 | 7 | 50 rounds |
| **Gold Cluster**| `GOLD_CLUSTER`| 120 | 0 | 0 | 8 | 20 | 0 | 50 rounds |
| **Monolith** | `MONOLITH` | 20,000 | 200 | 5 | 8 | 300 | 200 | 150 rounds |

### 8.2 Camp Group Definition
- **Cardinal Adjacency:** Monster camps that are 4-cardinally connected (North, South, East, West) merge into a single compound **Camp Group**.
- **Group Rewards:** A camp group's total reward equals the direct sum of all individual monsters in that group.
- **Unified Group State:** The group exists in one of three states:
  1. `CampGroupAlive`: At least one monster in the group is living.
  2. `CampGroupRewardAvailable`: Every monster in the group has been eliminated; awaiting capture.
  3. `CampGroupRespawning(timer)`: Captured; counting down rounds until respawn.

### 8.3 Monster AI & Aggro State Machine

```
      [ Asleep / Friendly ]
               │
               │ (Champion inflicts damage on ANY group member)
               ▼
         [ Group Awake ] ◄────────────────────────┐
               │                                  │ (Champion re-enters range)
               │ (No champions in attack range    │
               │  for 2 consecutive rounds)       │
               ▼                                  │
         [ Falling Asleep ] ──────────────────────┘
               │ (Second round without targets)
               ▼
      [ Asleep / Friendly ]
```

- **Friendly until Struck:** All monsters spawn asleep (`CampState.ASLEEP`). They ignore champions until damaged.
- **Group Awakening:** Damaging any monster in a group awakens the **entire group**.
- **Target Selection:** An awake monster evaluates all visible enemy champions within its attack range and attacks the closest champion (breaking ties by lowest handle). Monsters do not move or pursue targets.
- **Sleep Reset:** If an awake camp has no champions within its attack range for **2 consecutive rounds** (`camp_sleep_time = 2`), it returns to the sleeping state (`CampState.ASLEEP`).

---

### 8.4 Capture Countdown Mechanics

Once all monsters in a camp group are dead, the group enters `CampGroupRewardAvailable`:
1. **Uncontested Capture Start:** A team initiates capture by occupying at least one of the camp's original spawn tiles with a living champion during Phase 1.3 (Round Start Capture Phase).
2. **5-Round Countdown:** The capture timer initializes to **5 rounds** (`capture_time = 5`).
3. **Timer Decrements:** Each round during Phase 1.3, if the region remains occupied and uncontested, the timer decrements by 1.
4. **Contestation & Abandonment Reset:**
   - If an enemy champion enters any tile in the group's spawn region (contested), capture progress **instantly resets to 5**.
   - If all allied champions leave the region (vacated), capture progress **instantly resets to 5**.
   - Multiple allied champions do **not** accelerate the countdown.
5. **Reward Splitting Formula:**
   When the timer reaches zero, the rewards are distributed among all allied champions standing within the spawn region:
   $$\text{Gold per Champion} = \left\lfloor \frac{\text{Total Group Gold}}{N} \right\rfloor, \quad \text{Gems per Champion} = \left\lfloor \frac{\text{Total Group Gems}}{N} \right\rfloor$$
   - **Integer Remainder:** The champion with the lowest entity handle (`champion._handle`) receives the remainder:
     $$\text{Remainder Gold} = \text{Total Gold} \pmod N, \quad \text{Remainder Gems} = \text{Total Gems} \pmod N$$
6. **Respawn Scheduling:**
   - Following capture, the camp group enters `CampGroupRespawning`.
   - The respawn timer is initialized to the **maximum cooldown** among all monsters originally in the group:
     $$\text{Respawn Timer} = \max_{m \in \text{Group}} (\text{Respawn Cooldown}_m)$$
   - **Spawn Tile Blocking:** When the respawn counter hits zero, if any tile of the camp is occupied (by a champion, ward, or lock), the entire group's respawn is **postponed** round-by-round until all tiles are clear.

---

## 9. Gems, Altars, Channels & Tributes

### 9.1 Carried Gems vs. Tributed Gems
- **Carried Gems:** Stored in the champion's inventory (`champion.gem_count()`).
  - Do **not** count toward the 1,000 gem victory condition or tiebreaker score.
  - Drop on death: Transferred entirely to the killer champion, or permanently destroyed if slain by a neutral camp monster.
- **Tributed Gems:** Deposited permanently at an altar (`cambc.global_submitted_gems(team)`).
  - Count directly toward match victory. Permanent and irreversible.

### 9.2 Tribute Channel Duration & Mechanics
A champion standing adjacent to an Altar tile ($D_{\text{Chebyshev}} \le 1$, `submit_gems_range = 1`) carrying at least 1 gem can initiate a tribute channel via `champion.submit_gems(altar_pos)`.

#### Duration Mathematical Formula:
The channel duration in owner turn ends is calculated as:
$$\text{Duration} = \max\left(1, \left\lceil \frac{\text{Starting Carried Gems}}{10} \right\rceil\right)$$

- 1 to 10 gems: **1 turn end**
- 11 to 20 gems: **2 turn ends**
- 21 to 30 gems: **3 turn ends**
- $G$ gems: $\lceil G / 10 \rceil$ turn ends

#### Tribute Execution Sequence:
1. **Initiation:** Champion calls `submit_gems()`.
2. **First Tick:** The channel timer decrements at the end of the champion's turn (including the starting turn).
3. **Execution at Next Turn Start:** Once the countdown reaches zero, completion occurs at the **start of that champion's next turn**.
   - *Example (1-tick tribute):* Started on Turn $T$ Action Phase $\to$ decrements to 0 at Turn $T$ End $\to$ completes at Turn $T+1$ Start!
4. **Whole Bag Deposit:** Upon completion, the champion tributes their **entire current inventory of gems**, including any gems acquired after starting the channel (e.g., from a camp capture resolving in Phase 1 before Turn $T+1$ Start).

---

### 9.3 Channel Vulnerability Matrix

The engine features three channeled actions: **Recall**, **Tribute**, and **Teleport Crystal**. Their vulnerabilities to interruptions differ fundamentally:

| Channel Type | Base Duration (Turn Ends) | Interrupted by Damage? | Interrupted by Stun? | Interrupted by Death? | Interrupted by Altar Lock? | Can Manually Cancel? | Arrival / Completion Timing |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Recall** | 5 (3 with Home) | **YES** (Any damage) | **YES** | **YES** | N/A | **YES** (`cancel_recall`) | Turn Start: Teleports to spawn tile. |
| **Tribute** | $\max(1, \lceil \text{gems}/10 \rceil)$ | **NO** (Damage immune) | **YES** | **YES** | **YES** (Enemy lock) | **YES** (`cancel_submit_gems`) | Turn Start: Deposits whole bag into global score. |
| **Teleport Crystal** | 3 | **NO** (Damage immune) | **YES** (Enemy stun) | **YES** | N/A | **NO** (Irrevocable) | Turn Start: Teleports to target tile. |

> [!IMPORTANT]
> **Tribute Channels are Immune to Damage.**  
> Attacking a channeling enemy with ordinary damage spells or basic attacks will **not** interrupt their tribute! To stop an enemy tribute, you must:
> 1. Apply a **Stun** (e.g., Ryth, Prism, Ren, Heart of Ruin, Marcella enhanced auto, Tavi, Cassi).
> 2. **Kill** the champion before their next turn starts.
> 3. Deploy an **Altar Lock** onto the altar tile.

---

### 9.4 Altar Locks

An Altar Lock is a consumable tool purchased for **10 gold** (`cost = 10`, carry limit 1).
- **Placement:** Placed on an altar tile within Chebyshev distance 2 (`ward_placement_radius = 2.0`).
- **Disruption:** Placing an Altar Lock **instantly cancels** all active enemy tribute channels at that altar!
- **Asymmetric Blocking:** Prevents enemy champions from initiating tributes at that altar. Allied champions may continue to tribute normally.
- **Destruction:** Requires **5 basic attacks** to destroy (`altar_lock_hits = 5`).
- **Implicit Attack Redirection:** If an enemy champion attempts to call `submit_gems()` on a locked altar, the engine implicitly converts the tribute action into a basic attack against the Altar Lock!

---

## 10. Shop, Shards, Emblems & Consumables

### 10.1 Economic Parameters
- **Kill Reward:** **100 gold** awarded to the killer champion (`kill_gold = 100`).
- **Assist Gold:** **0 gold** (`assist_gold = 0`). Assists grant no gold.
- **Passive Gold:** **0 gold** (`passive_gold = 0`).
- **Camp Slain Gold:** Directly awarded upon capturing the camp region.

### 10.2 Stat Shards
Champions purchase shards to permanently increment their core stats based on their individual growth coefficients:
- **Cost:** **30 gold** each.
- **Purchasable Types:**
  - *Strength Shard:* Adds champion's Strength growth value.
  - *Health Shard:* Adds champion's Health growth value.
  - *Focus Shard:* Adds champion's Focus growth value.
- **Permanent Stacking:** Shard stats stack infinitely without caps. Purchasing Health on spawn heals for the amount gained.

---

### 10.3 Emblem Combination & Families
Purchasing **5 matching shards** of the same family automatically fuses them into a finished **Emblem** (total investment: $5 \times 30\text{g} = 150\text{g}$).

There are **7 emblem families**, each existing in Strength, Health, and Focus variants (21 distinct emblems total):

| Emblem Family | Shard Stat Allocation | Completed Emblem Passive Effect |
| :--- | :--- | :--- |
| **Monster** | 5 shards of chosen stat | **+10% more damage** dealt to neutral camps. |
| **Power** | 6 shards worth of chosen stat | **No passive**; grants 1 extra shard's worth of stats (6x growth instead of 5x). |
| **Durability** | 5 shards of chosen stat | **10% incoming damage reduction** from all sources. |
| **Treasure** | 5 shards of chosen stat | **+20% more gold earned** from all sources. (Stacks additively with Vesper Vale). |
| **Jungle** | 5 shards of chosen stat | **30% less damage taken** from neutral camps. |
| **Home** | 5 shards of chosen stat | **50% shorter recall duration**: 5 turn ends reduced to **3 turn ends** (rounded up). |
| **Bruiser** | 5 of chosen stat + 1 of each other stat | **No passive**; grants a broad spread of stats (e.g., 5 STR + 1 HP + 1 FOC shards). |

#### Stacking Rules:
- **Stat Values Stack:** Shards embedded within completed emblems retain all their raw stat points, including duplicate emblems.
- **Passives DO NOT Stack:** Owning two Durability emblems grants $10\%$ damage reduction, not $20\%$. Owning two Treasure emblems grants $+20\%$ gold, not $+40\%$.

---

### 10.4 Consumables

| Consumable | Cost | Carry Limit | Usage Rules & Mechanics |
| :--- | :---: | :---: | :--- |
| **Altar Lock** | 10g | 1 | Placed on an altar within range 2. Blocks enemy tributes until destroyed by 5 basic attacks. Cancels active enemy channels upon deployment. |
| **Teleport Crystal** | 10g | 1 | Targets a legal ground tile up to 3 tiles away (Chebyshev). Ignores intervening walls and holes. Requires 3 turn ends of channeling. Immune to ordinary damage interrupts. |

---

## 11. Native SDK C++ Accelerators

To maximize computational throughput within tight fuel limits, the SDK provides native C++ data structures with SIMD/bit-parallel implementations.

### 11.1 Native Bitboard (`cambc.Bitboard`)
Fixed-capacity 2D bitmask matching map dimensions ($W \times H \le 10,000$ bits).

#### Core Native Capabilities:
1. **Bitwise Logic:** `&`, `|`, `^`, `~`, `&=`, `|=`, `^=` executed via 64-bit word operations.
2. **Geometric Drawing:**
   - `draw_chebyshev(center: Vec2, radius: float)`: Fills a Chebyshev bounding square.
   - `draw_circle(center: Vec2, radius: float)`: Fills a Euclidean circular disc ($L_2$).
3. **Directional Shifts:**
   - `shift_right(count)` / `shift_right_into(count, out)`: Shifts bits horizontally.
   - `shift_up(count)` / `shift_up_into(count, out)`: Shifts bits vertically.
4. **Spatial Transforms:**
   - `reflect_horizontal()`, `reflect_vertical()`, `rotate_180()`, `reflect(symmetry)`.
5. **Algorithmic Path Acceleration (`reachable_tiles`):**
   ```python
   reachable = blocked_bitboard.reachable_tiles(origin=me.position(), distance=me.base_stats().base_move_speed)
   ```
   - Executes a native C++ 8-directional BFS flood fill from `origin`, treating the bitboard as impassable walls.
   - Accepts optional `frontier` and `scratch` bitboards to achieve **zero-allocation** path querying across tight loops.
6. **Shadowcasting Acceleration (`shadow_cast`):**
   ```python
   visible_mask = wall_bitboard.shadow_cast(origin=viewer_pos, distance=8)
   ```
   - High-speed native implementation of Albert Ford's symmetric shadowcasting algorithm.
7. **Buffer Export/Import:**
   - `export_raw_buffer()` / `import_raw_buffer()`: Engine chunked bit format.
   - `export_linear_buffer()` / `import_linear_buffer()`: 1 byte per tile row-major representation.

---

### 11.2 Native Distance Field (`cambc.DistanceField`)
2D grid storing integer shortest-path distances across the entire map, accelerated via native multi-source Dijkstra/BFS.

```python
# Multi-source shortest path computation
field = cambc.DistanceField()
# Computes shortest distance from any goal tile, pathfinding around blocked obstacles
field.compute(walls=blocked_tiles, roots=goal_tiles, visited=cambc.Bitboard(), max_distance=100)

# Instant optimal path reconstruction
step_direction = field.next_move_from(me.position()) # Returns Vec2 direction delta
all_optimal_steps = field.next_moves_from(me.position()) # Returns list of optimal steps in compass order
```

#### Key Methods & Capabilities:
- `compute(walls, roots, visited, max_distance)`: Multi-source BFS flood fill from all tiles set in `roots`.
- `compute_to(walls, roots, destinations, visited, max_distance)`: Early-exiting BFS that halts as soon as any destination tile in `destinations` is reached, saving significant Wasm fuel.
- `compute_with_expansion_count(...)` / `compute_to_with_expansion_count(...)`: Returns the exact number of grid cells expanded.
- `next_move_from(pos)`: Returns the optimal direction delta `Vec2` towards the nearest root, or `None` if unreached.
- `next_moves_from(pos)`: Returns all tied optimal steps in compass order (North, North-East, East, South-East, South, South-West, West, North-West).
- `copy_from(source, mask)`: High-speed partial buffer copy masked by a bitboard.

---

## 12. Formal Engine Enums, Bitflags & Constants Reference

### 12.1 Engine Settings Constants (`cambc.constants`)

```python
CAPTURE_TIME: int = 5                        # Rounds to capture an uncontested camp
CAMP_SLEEP_TIME: int = 2                     # Rounds out of range before an awake camp sleeps
RESPAWN_TIME: int = 60                       # Rounds for dead champions to respawn
RECALL_TIME: int = 5                         # Base recall duration in owner turn ends
SUBMIT_GEM_DURATION_MULTIPLIER: float = 0.1  # Rounds per carried gem (1/10)
SUBMIT_GEM_BASE_DURATION: int = 0            # Base duration added to tribute
SUBMIT_GEM_MINIMUM_DURATION: int = 1         # Minimum tribute channel duration
SUBMIT_GEMS_RANGE: int = 1                   # Max Chebyshev distance to altar for tribute
MAX_ROUNDS: int = 2000                       # Match length limit
WINNING_GEMS: int = 1000                     # Global tributed gems for instant win
KILL_GOLD: int = 100                         # Gold awarded to killer champion
ASSIST_GOLD: int = 0                         # Gold awarded for assists
PASSIVE_GOLD: int = 0                        # Passive round upkeep gold
SPAWN_HEALING: float = 1.0                   # Fraction of max HP healed on spawn (100%)
ACTIVE_WARDS: int = 1                        # Max active wards per champion
SHARED_MEMORY_BYTES: int = 8                 # Bytes of team shared memory
DRAFT_MEMORY_BYTES: int = 1024               # Bytes of team draft memory
TILE_REVEAL_ROUNDS: int = 1                  # Rounds a hidden obstacle remains revealed
WARD_COOLDOWN: int = 10                      # Turn ends to recharge 1 ward charge
WARD_LIFETIME: int = -1                      # Ward lifespan (-1 = permanent)
WARD_VISION_RADIUS: float = 6.0              # Vision radius of wards
WARD_PLACEMENT_RADIUS: float = 2.0           # Placement range for wards
ALTAR_LOCK_HITS: int = 5                     # Basic attacks required to destroy an altar lock
TP_CRYSTAL_TIME: int = 3                     # Teleport crystal channel duration in turn ends
```

### 12.2 Champion State Bitflags (`cambc.ChampionState`)

```python
ALIVE                 = 1 << 0   # 1    - Champion is alive (dead if not set)
RECALLING             = 1 << 1   # 2    - Currently channeling a recall
SUBMITTING_GEMS       = 1 << 2   # 4    - Currently channeling a tribute
CAN_MOVE              = 1 << 3   # 8    - Champion has movement allowance remaining
CAN_ATTACK            = 1 << 4   # 16   - Champion has attack allowance remaining
COMPLETED_TURN        = 1 << 5   # 32   - Champion has completed its turn this round
RECALL_STARTED        = 1 << 6   # 64   - Recall channel initiated this turn
SUBMIT_GEMS_STARTED   = 1 << 7   # 128  - Tribute channel initiated this turn
RECALL_CANCELLED      = 1 << 8   # 256  - Recall channel cancelled this turn
SUBMIT_GEMS_CANCELLED = 1 << 9   # 512  - Tribute channel cancelled this turn
CAN_CAST              = 1 << 11  # 2048 - Champion has ability cast allowance remaining
TELEPORTING           = 1 << 12  # 4096 - Currently channeling a teleport crystal
```

### 12.3 Buff Restriction Bitflags (`cambc.BuffRestrictions`)

```python
MOVE       = 1 << 0  # 1  - Movement blocked (e.g., Stun)
ATTACK     = 1 << 1  # 2  - Basic attacks blocked (e.g., Stun)
CAST       = 1 << 2  # 4  - Spell casting blocked (e.g., Stun)
SHOP       = 1 << 3  # 8  - Shopping blocked
CONSUMABLE = 1 << 4  # 16 - Consumable usage blocked
WARD       = 1 << 5  # 32 - Ward placement blocked
```

### 12.4 Ability Target Mask Bitflags (`cambc.AbilityTargetMask`)

```python
CAMPS   = 1 << 0  # 1  - Can target neutral camp monsters
ENEMIES = 1 << 1  # 2  - Can target enemy champions
ALLIES  = 1 << 2  # 4  - Can target allied champions
SELF    = 1 << 3  # 8  - Can target self
GROUND  = 1 << 4  # 16 - Can target ground coordinates
```

### 12.5 Core Enums Reference

```python
class Team(IntEnum):
    ALLY = 0
    ENEMY = 1

class Symmetry(IntEnum):
    HORIZONTAL = 0
    VERTICAL = 1
    ROTATIONAL180 = 2

class CampType(IntEnum):
    WOLF = 0
    ELK = 1
    GEM_CLUSTER = 2
    GOLD_CLUSTER = 3
    MONOLITH = 4
    GOLEM = 5

class CampState(IntEnum):
    DEAD = 0
    ALIVE = 1
    ASLEEP = 2

class AbilityKind(IntEnum):
    ATTACK_RESET = 1
    DAMAGE = 2
    AOE_DAMAGE = 3
    CC = 4
    HEAL = 5
    DASH = 6
    SHIELD = 7

class BuffTypes(IntEnum):
    SHIELD = 0
    STUN = 1
    ENHANCED_ATTACK = 2

class ItemPassive(IntEnum):
    MONSTER = 1
    DURABILITY = 2
    TREASURE = 3
    JUNGLE = 4
    HOME = 5

class PassiveType(IntEnum):
    NONE = 0
    BONUS_GOLD = 1
    REMOTE_SHOP = 2
    GEM_FOCUS = 3
    SPLASH_ATTACK = 4
    HEALTH_STRENGTH = 5
    RESET_COOLDOWNS_ON_KILL = 6
    RETALIATION = 7
    STUN_IMMUNITY = 8
    MISSING_HEALTH_DAMAGE = 10
```

---

## 13. Summary Architecture Diagram

```
                 CAMBRIDGE BATTLECODE 2026 ENGINE ARCHITECTURE
========================================================================================

                 ┌──────────────────────────────────────────────┐
                 │          Draft Phase (10x Fuel)              │
                 │  • 12 Draft Picks / 13 Champions             │
                 │  • Write 1,024 Bytes Draft Memory            │
                 │  • Full Map & Camp Positions Visible         │
                 └──────────────────────┬───────────────────────┘
                                        │
                                        ▼
                 ┌──────────────────────────────────────────────┐
                 │       Round Execution Loop (Rounds 1-2000)   │
                 └──────────────────────┬───────────────────────┘
                                        │
         ┌──────────────────────────────┴──────────────────────────────┐
         ▼                                                             ▼
┌─────────────────────────────────┐                   ┌─────────────────────────────────┐
│   Phase 1: Environment Upkeep   │                   │    Phase 2: Champion Turns      │
│  1. Camp Respawn Resolution     │                   │  • Alternating Teams Order      │
│  2. Lingering Spell & Ward Upd. │                   │  • Priority Queue Scheduling    │
│  3. Camp Capture (5-rnd timer)  │                   │  • Turn Start: Zero-Timers &    │
│  4. Camp AI Turns (Aggro / Atk) │                   │    Channel Exec (Recall/Tribute)│
└─────────────────────────────────┘                   │  • Action Phase:                │
                                                      │    - Move (1 tile)              │
                                                      │    - Attack (STR damage)        │
                                                      │    - Cast Ability (FOC scaling) │
                                                      │    - Ward / Consumables / Shop  │
                                                      │  • Turn End:                    │
                                                      │    - Decrement Timers & CDs     │
                                                      │    - Spawn 100% Healing         │
                                                      └─────────────────────────────────┘
                                                                       │
                                        ┌──────────────────────────────┘
                                        ▼
                 ┌──────────────────────────────────────────────┐
                 │            Victory Resolution                │
                 │  • Instant: 1,000 Global Tributed Gems       │
                 │  • Round 2,000 Tiebreaker Hierarchy:         │
                 │    1. Tributed Gems                          │
                 │    2. Lifetime Gold Earned                   │
                 │    3. Champion Kills                         │
                 │    4. Team B Advantage                       │
                 └──────────────────────────────────────────────┘
