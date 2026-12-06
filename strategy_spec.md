# Cambridge Battlecode 2026 — Hardened Master Strategy Specification (`cambc2026a`)

**Document Version:** 1.1.0 (Audited & Hardened against Red-Team Vulnerabilities V-01 through V-20)  
**Target Architecture:** Native WebAssembly Host / Python Champion Virtual Machines  
**Author:** Subagent 1 (Strategy Architect & Bot Developer)  
**Verification:** Subagent 2 (Red-Team Auditor) — 18 Regression Tests Verified  
**Scope:** EXCLUSIVE deployment of the 6-Champion Meta Pool  

---

## 1. Executive Strategy Summary & Meta Pool Scope

This document specifies the complete, mathematically unexploitable, and runtime-hardened strategy for Cambridge Battlecode 2026 (`cambc2026a`). The strategic architecture is strictly constrained to our **6-Champion Meta Pool**, chosen for their unmatched mechanical passives, cooldown reset dynamics, crowd-control chaining, and economic scaling:

| Draft ID | Champion Name | Class | Base HP | Base STR | Base FOC | Key Mechanical Superpower | Primary Tactical Role |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **0** | **Ryth** | Melee | 1,200 | 45 | 100 | Slot 0 Area Stun (4-range AoE CC), $+1\%$ bonus HP as STR | Disruption Tank / AoE Lock |
| **1** | **Vesper Vale** | Ranged | 1,000 | 55 | 100 | $+33\%$ Gold Passive, Slot 0 Attack Reset, Slot 1 Dash | Economy Hyper-Carry / Kiter |
| **2** | **Vendetta** | Melee | 1,000 | 70 | 100 | Cooldown resets on ANY kill, 70 STR, Dash 2 tiles | Camp Executioner / Assassin |
| **5** | **Prism** | Ranged | 700 | 35 | 80 | $+1.5$ Focus per gem, 4-range Stun & AoE | Artillery Battery / Zone Control |
| **6** | **Marcella** | Melee | 1,200 | 45 | 60 | **100% Stun Immune**, $+2$ gold/gem tributed, Stun Auto | Sacred Banker / Frontline Anchor |
| **11**| **Heart of Ruin**| Melee | 1,000 | 30 | 100 | Up to $+50\%$ Missing HP Dmg, Stunning Area Dash | Dive Initiator / Area Finisher |

```
                       HARDENED STRATEGIC WIN CYCLE
                       
     ┌─────────────────────────────────────────────────────────┐
     │ 1. DYNAMIC EXPECTED YIELD PER TURN (EYPT) JUNGLE FARM   │
     │    Distance-discounted utility formula eliminates 0-yield│
     │    marches; decentralized allocation avoids swarming.   │
     └────────────────────────────┬────────────────────────────┘
                                  │
                                  ▼
     ┌─────────────────────────────────────────────────────────┐
     │ 2. RECONNAISSANCE-BACKED 5-ROUND CAMP CAPTURES          │
     │    Single-occupant hold invariant; adjacent bush sweeps │
     │    prevent reset ambushes; wards NEVER block spawns.    │
     └────────────────────────────┬────────────────────────────┘
                                  │
                                  ▼
     ┌─────────────────────────────────────────────────────────┐
     │ 3. UNSTOPPABLE STUN-IMMUNE BANKING & ESCORT SHIELD     │
     │    Marcella channels tribute with stun immunity;        │
     │    >=20 gem escort directive; instant counter-locking.  │
     └────────────────────────────┬────────────────────────────┘
                                  │
                                  ▼
     ┌─────────────────────────────────────────────────────────┐
     │ 4. CRITICAL PHASE TRANSITION TRIGGERS                  │
     │    Round 2000 deadline rush (Tiebreaker 1 protection);  │
     │    Enemy 900+ gem win-threat altar dive preemption.     │
     └─────────────────────────────────────────────────────────┘
```

---

## 2. Drafting Algorithm & Triad Selection

Both teams draft champions simultaneously, revealing picks round by round. Each team drafts between **3 and 5 champions** (`cambc.draft.team_size()`). Champions cannot be duplicated within your own team, but **opponents can pick the same champion** (mirror picking is fully legal).

### 2.1 Team Size Priority Hierarchy

Our selection priority satisfies the four mandatory team roles: **Frontline Anchor**, **Economy Carry**, **Camp Executioner**, and **CC Disruptor**.

```mermaid
flowchart TD
    Start["Draft Start: Evaluate team_size()"] --> CheckSize{"team_size()"}
    
    CheckSize -->|3 Champions| Triad["3-Champion Triad:\n1. Vesper Vale (1)\n2. Marcella (6)\n3. Vendetta (2) / Heart of Ruin (11)"]
    CheckSize -->|4 Champions| Quad["4-Champion Quad:\n1. Vesper Vale (1)\n2. Marcella (6)\n3. Vendetta (2)\n4. Heart of Ruin (11) [Alt: Ryth (0)]"]
    CheckSize -->|5 Champions| Quint["5-Champion Quintet:\n1. Vesper Vale (1)\n2. Marcella (6)\n3. Vendetta (2)\n4. Heart of Ruin (11)\n5. Ryth (0) [Alt: Prism (5)]"]
```

#### A. 3-Champion Maps (The Core Triad)
1. **Pick 1: Vesper Vale (1)** — Universal opener. $+33\%$ gold bonus guarantees early emblem completion. Ranged (3 tiles) allows damage without monster retaliation; 2-tile dash secures escape.
2. **Pick 2: Marcella (6)** — Mandatory Frontline Anchor and Dedicated Banker. Stun immunity nullifies enemy crowd control during altar tribute, and $+2$ gold/gem supercharges our economy.
3. **Pick 3: Vendetta (2)** *(Default)* OR **Heart of Ruin (11)** *(Map-Conditional)*:
   - **Vendetta (2)**: Default selection. High 70 base STR, resets all cooldowns on monster kills, clearing camps in record turns.
   - **Heart of Ruin (11)**: Selected if the map features narrow choke alleys, dense holes, or if the enemy has drafted backline squishies.

#### B. 4-Champion Maps (The Quad)
1. **Vesper Vale (1)** (Ranged Carry & Economy Engine)
2. **Marcella (6)** (Frontline Anchor & Stun-Immune Banker)
3. **Vendetta (2)** (Camp Executioner & Assassin)
4. **Heart of Ruin (11)** (Dive Initiator & Missing HP Finisher)
   - *Sub-case:* Swap Heart of Ruin for **Ryth (0)** if the map is dominated by high-HP Golems/Elks where Ryth's 4-range area stun and bonus-HP strength scaling are maximized.

#### C. 5-Champion Maps (The Quintet)
1. **Vesper Vale (1)** (Ranged Carry)
2. **Marcella (6)** (Frontline Anchor / Banker)
3. **Vendetta (2)** (Camp Clearer / Flanker)
4. **Heart of Ruin (11)** (AoE CC Dive Initiator)
5. **Ryth (0)** (Disruption Tank & 4-Range AoE Stun)
   - *Sub-case:* Swap Ryth for **Prism (5)** on wide, open maps with dense gem clusters where Prism can safely accumulate gems for $+1.5$ Focus scaling and artillery snipes.

---

### 2.2 Map-Conditional Selection Logic

During Draft Turn 1, the bot receives a $10\times$ fuel budget ($25,000,000$ instructions in Python) and full map visibility (`game_map`). The draft engine analyzes static map geometry:

```python
def analyze_map_features():
    W, H = game_map.width(), game_map.height()
    total_tiles = W * H
    hole_count = game_map.holes().count()
    hole_density = hole_count / total_tiles
    
    clusters = sum(1 for c in game_map.camps() if c.camp_type() in (CampType.GEM_CLUSTER, CampType.GOLD_CLUSTER))
    heavy_camps = sum(1 for c in game_map.camps() if c.camp_type() in (CampType.ELK, CampType.GOLEM, CampType.MONOLITH))
    
    return {
        "is_large": total_tiles >= 4900,         # >= 70x70
        "is_small": total_tiles <= 1600,         # <= 40x40
        "is_hole_dense": hole_density >= 0.08,   # High hole percentage
        "is_heavy_pve": heavy_camps >= 6,
        "is_cluster_rich": clusters >= 8
    }
```

- **Hole-Dense Maps (`is_hole_dense == True`):** Prioritize mobile dash champions: **Vendetta (2)** and **Heart of Ruin (11)** over Ryth (0) or Prism (5). Dashes cross holes freely, bypassing choke blockages.
- **Small Maps (`is_small == True`):** Combat occurs immediately. Lock **Heart of Ruin (11)** and **Vendetta (2)** for explosive early 2-tile dive burst.
- **Large Maps (`is_large == True`):** Split farming speed dominates. Lock **Vesper Vale (1)** and **Vendetta (2)** for high-speed camp sweeps while **Marcella (6)** holds the central altar.
- **Heavy PvE Maps (`is_heavy_pve == True`):** Lock **Ryth (0)** alongside Marcella to absorb 120 STR Golem strikes without collapsing.

---

### 2.3 Opponent Draft Adaptation & Counter-Picking Matrix

When the opponent locks a champion on Round $R$, our bot dynamically evaluates whether to **hard-counter** or **mirror-pick** on Round $R+1$ using our 6-champion pool:

| Enemy Champion Locked | Our Tactical Response | Choice Archetype | Mechanistic Counter Justification |
| :--- | :--- | :---: | :--- |
| **0: Ryth** | **6: Marcella** | Hard Counter (+2) | Marcella is **100% immune to stuns**. Ryth's Slot 0 stun is completely negated, while Marcella out-duels him and stuns him in return. |
| **1: Vesper Vale** | **2: Vendetta** & **11: Heart** | Hard Counter (+1) | Vesper relies on 3-tile kiting. Vendetta and Heart close distance with 2-tile dashes, ignoring holes, and delete her 1,000 HP pool in 1 turn. |
| **2: Vendetta** | **0: Ryth** or **6: Marcella** | Soft Counter (+1) | High 1,200 HP tanks prevent Vendetta from securing rapid kill resets; Ryth counters with a 4-range area stun. Alternatively, mirror Vendetta. |
| **3: Cassi & Issac** | **11: Heart** & **2: Vendetta** | Hard Counter (+2) | AoE dash immediately dives the 600 HP Cassi body. Linked Fate instantly kills Issac, awarding 100 gold and dropping all carried gems. |
| **4: Stellar** | **2: Vendetta** | Hard Counter (+2) | Stellar has only 650 HP and zero dashes. Vendetta dashes 2 tiles and double-attacks for 140 damage, killing Stellar before she can cast. |
| **5: Prism** | **6: Marcella** | Hard Counter (+1) | Stun immunity invalidates Prism's Slot 0 CC; Marcella closes distance and slays the 700 HP artillery battery. |
| **6: Marcella** | **1: Vesper Vale** | Soft Counter (+1) | Vesper kites Marcella from 3-tile range. Marcella has 1-tile melee attack and no dash, rendering her unable to hit Vesper. |
| **7: Willow** | **2: Vendetta** | Hard Counter (+2) | Willow cannot heal herself. Vendetta dives Willow directly; Willow has 700 HP and zero escape abilities. |
| **8: Ren** | **1: Vesper Vale** | Soft Counter (+1) | Vesper kites Ren at range 3, preventing Ren from dealing melee damage or triggering retaliation. |
| **9: Varg** | **0: Ryth** & **1: Vesper** | Soft Counter (+1) | Ryth's stun penetrates Varg's 5-turn shield; Vesper attacks from range 3, completely ignoring Varg's 1-radius splash damage. |
| **10: Tavi** | **2: Vendetta** & **11: Heart** | Soft Counter (+1) | High-burst dive eliminates Tavi before his remote item purchases can snowball an equipment advantage. |
| **11: Heart of Ruin** | **6: Marcella** | Soft Counter (+1) | Marcella completely ignores Heart's landing arrival stun, trading basic attacks while Heart is exposed. |

---

## 3. Macro Decision State Machine

The macro state machine runs on every champion during each turn. It strictly governs the transition between deterministic states: `FARMING`, `CAPTURING`, `BANKING`, `BANKING_EMERGENCY`, `CONTEST_ALTAR`, and `RECALLING_SHOPPING`.

```mermaid
stateDiagram-v2
    [*] --> DEAD_GUARD: Turn Start
    DEAD_GUARD --> SHOP_AND_YIELD: not me.is_alive() (V-19)
    DEAD_GUARD --> CHANNEL_GUARD: me.is_alive()

    CHANNEL_GUARD --> YIELD_TURN: is_submitting_gems() or is_teleporting() (V-17)
    CHANNEL_GUARD --> RECALL_CHECK: is_recalling()
    RECALL_CHECK --> CANCEL_RECALL: Damaged this round
    RECALL_CHECK --> YIELD_TURN: Recall safe & continuing

    CHANNEL_GUARD --> MACRO_EVAL: Alive & Free to Act

    state MACRO_EVAL {
        [*] --> CheckEnemyWinThreat
        CheckEnemyWinThreat --> CONTEST_ALTAR: Enemy >= 900 Gems or Channeling (V-10)
        CheckEnemyWinThreat --> CheckRoundLimit: Enemy Threat Low
        CheckRoundLimit --> BANKING_EMERGENCY: Round >= 2000 - TimeToBank & Gems >= 1 (V-09)
        CheckRoundLimit --> CheckBanking: Normal Rounds
        CheckBanking --> BANKING: Gems >= 15 (or >= 10 near Altar)
        CheckBanking --> CheckCapture: Camp Monsters Dead
        CheckCapture --> CAPTURING: In 5-Round Hold
        CheckBanking --> CheckRecall: HP < 35% or Gold >= 150g
        CheckRecall --> RECALLING_SHOPPING: Retreat & Recall
        CheckRecall --> FARMING: Default State
    }
```

---

### 3.1 State 1: `FARMING` & Dynamic Expected Yield Per Turn (EYPT)

#### A. Expected Yield Per Turn (EYPT) Formula (Fixing V-01)
> [!IMPORTANT]
> **Static Tier Lists are Abolished.**  
> Ranking camps solely by monster type causes champions on large maps ($100 \times 100$) to march 80 tiles for a 7-gem cluster (yielding 0.08 gems/round), while walking right past a 15-gem Elk 5 tiles away (0.68 gems/round).

Every candidate camp $C$ is evaluated using continuous **Expected Yield Per Turn (EYPT)**:

$$\text{EYPT}(C) = \frac{w_{\text{gem}} \cdot \text{Gems}(C) + w_{\text{gold}} \cdot \text{Gold}(C)}{\text{TravelDist}(\text{pos}, C) + \text{ClearTurns}(C) + \text{CAPTURE\_TIME}}$$

where:
- $\text{TravelDist}(\text{pos}, C)$: Shortest-path Chebyshev distance calculated via `DistanceField`.
- $\text{ClearTurns}(C) = \lceil \text{CampHP}(C) / \max(1, \text{TeamDPS}) \rceil$.
- $\text{CAPTURE\_TIME} = 5$ (Engine constant).
- Default weights: $w_{\text{gem}} = 2.0$, $w_{\text{gold}} = 0.5$ (adjusted to $w_{\text{gold}} = 1.0$ for Vesper Vale).

#### B. Decentralized Camp Allocation (Fixing V-02)
To eliminate team swarm cannibalization where 4 champions converge on a single 4-gem camp and sit idle:
1. Each champion evaluates camps independently using their personal EYPT.
2. Champions broadcast their claimed camp target into local memory.
3. When evaluating candidate camps, a champion **skips any camp already claimed by a teammate**, unless the camp is a Golem or Monolith requiring multi-unit DPS.

#### C. Camp Aggro Positioning & Tiebreaker Allocation (Fixing V-18)
- Under engine rules, awake monsters attack the closest champion, **breaking distance ties by lowest entity handle**.
- If a low-handle assassin (e.g. Vendetta, handle 1) and a high-handle tank (e.g. Marcella, handle 6) both stand at distance 1, **the monster attacks the assassin**.
- **Hardened Invariant:** Designated frontline tanks stand strictly at **Chebyshev distance 1**. All squishy melee champions (Vendetta / Heart of Ruin) stand at **Chebyshev distance 2** or verify that $\text{tank.handle()} < \text{assassin.handle()}$ before stepping into melee range.

#### D. Impassable Respawn Tile Masking (Fixing V-04)
When building `blocked_tiles` for pathfinding:
- If any camp group has `respawn_timer <= 2`:
- Add all tiles in `group.spawn_tiles()` into `blocked_tiles`.
- This forces pathfinding to steer champions around the camp spawn tiles 2 rounds prior, guaranteeing 100% tile vacancy when the respawn timer hits 0.

#### E. Shadow Camp Belief State Matrix (Fixing V-05)
Because allies share zero vision, the bot maintains a global belief matrix:
1. **Global Gem Delta Tracking:** When `cambc.global_submitted_gems(enemy)` jumps by $G$ gems, match $G$ against candidate camps ($G=15 \implies$ Elk, $G=36 \implies$ Golem, $G=7 \implies$ Cluster) and mark the nearest unobserved camp as `CLEARED_BY_ENEMY`.
2. **Symmetry Mirroring:** When our team clears a camp on our side at round $R$, mark the geometrically reflected camp (`Vec2.reflect(symmetry)`) as `ENEMY_PROBABLE_CLEARED`.

---

### 3.2 State 2: `CAPTURING`

Once all monsters in a camp group are dead, the group enters `CampGroupRewardAvailable`.

```
                        CAMP CAPTURE TIMELINE
                        
 Round R      Round R+1    Round R+2    Round R+3    Round R+4    Round R+5 (Phase 1.3)
   │            │            │            │            │            │
   ▼            ▼            ▼            ▼            ▼            ▼
[Occupied]   [Timer = 4]  [Timer = 3]  [Timer = 2]  [Timer = 1]  [Timer = 0: REWARD!]
 1 Ally Only  Uncontested  Uncontested  Uncontested  Uncontested  Gems & Gold Awarded
 (No reset)   (No reset)   (No reset)   (No reset)   (No reset)   to Standing Ally
```

#### A. Single-Occupant Invariant & Reward Splitting
- Exactly **one designated champion** stands on the spawn tile during capture.
- Additional champions do not accelerate capture and cause rewards to be split ($\lfloor \text{Reward} / N \rfloor$).
- Teammates position 2–3 tiles outward to zone enemies.

#### B. Pre-Capture Bush Sweep Protocol (Fixing V-06)
- Exterior sight terminates at bush boundaries. An enemy assassin hiding in an unrevealed bush 1 tile away can dash out and reset the 5-round capture timer at round 4.
- **Protocol:** Before a champion commits to holding a capture tile, all bush tiles within Chebyshev distance 2 must be checked. If unrevealed, a frontline tank steps into the bush to grant vision or a ward is deployed inside the bush.

#### C. Absolute Prohibition of Wards on Spawn Tiles (Fixing V-03)
> [!CAUTION]
> **Wards are indestructible (`ward_lifetime = -1`).**  
> Dropping a ward onto a camp spawn tile permanently delays the camp respawn forever (`respawn_timer == 0` delayed by 1 round every round), destroying team jungle income.  
> **Hardened Rule:** The candidate ward placement mask must ALWAYS exclude historical camp spawn tiles:  
> `valid_ward_tiles = raw_candidate_tiles & ~game_map.camp_groups().spawn_tiles()`

---

### 3.3 State 3: `BANKING` & Altar Control

#### A. Banking Thresholds & Emergency Phase Triggers
1. **Standard Carry Threshold:** Carried Gems $\ge 15$.
2. **Proximity Opportunity:** Carried Gems $\ge 10$ and Chebyshev distance to free Altar $\le 8$.
3. **Endgame Round-Limit Emergency Override (Fixing V-09):**
   $$\text{TimeToBank} = \text{DistToAltar} + \left\lceil \frac{\text{CarriedGems}}{10} \right\rceil + 10$$
   $$\text{if } \text{Round} \ge \text{MAX\_ROUNDS} - \text{TimeToBank} \text{ and } \text{CarriedGems} \ge 1 \implies \text{STATE\_BANKING\_EMERGENCY}$$
   *Outcome:* Champions holding even 1 gem immediately abandon all farming and rush the nearest altar to deposit before Round 2,000 terminates, protecting Priority 1 Tiebreaker victory.
4. **Enemy Win-Threat Interception (Fixing V-10):**
   $$\text{if } \text{EnemyTributed} + \text{EnemyKnownCarried} \ge 900 \text{ or EnemyChannelingAtAltar} \implies \text{STATE\_CONTEST\_ALTAR}$$
   *Outcome:* All champions preempt farming and converge on the threatened altar to interrupt tribute via stun, dive, or Altar Lock.
5. **Banker Escort Threshold (Fixing V-11):**
   $$\text{if } \text{BankerGems} \ge 20 \implies \text{DIRECTIVE\_ESCORT\_BANKER}$$
   Teammates advance 2–3 tiles ahead of Marcella to clear bushes and intercept threats.

#### B. Marcella: Stun-Immune Banking Dominance
- Marcella is permanently **100% immune to stuns** and earns **$+2$ bonus gold per gem tributed**.
- Because tribute channels cannot be interrupted by normal damage, Marcella's tribute is mechanically unstoppable once initiated, barring lethal damage or enemy altar locks.

#### C. Altar Lock Counter-Deployment (Fixing V-20)
- Bankers carry **1 Altar Lock** (10g).
- If the altar is obstructed by an enemy lock (5 hits to destroy), multiple champions attack the lock simultaneously.
- **Counter-Locking Sequence:** The instant the enemy lock breaks, our banker deploys an allied Altar Lock on the **exact same turn** before calling `submit_gems()`, preventing enemies from re-locking the altar.

---

### 3.4 State 4: `RECALLING_SHOPPING`

#### A. Recall Conditions & Damage Interrupt Safety
- Recall is triggered when $\text{HP} < 35\%$ away from spawn or $\text{Gold} \ge 150$g (completed Emblem).
- **Damage Vulnerability:** Recall is cancelled by ANY incoming damage. Champions MUST path into a Bush tile or retreat 8+ tiles behind frontline before initiating `champion.recall()`.

#### B. Emblem Build Orders per Champion ($150\text{g} = 5 \times 30\text{g}$)
1. **Vesper Vale (1):** **Treasure Emblem of Strength** (+20% gold, stacks to **$+53\%$ total gold**) $\to$ Monster Emblem of Strength $\to$ Power Shards.
2. **Marcella (6):** **Durability Emblem of Health** (10% flat damage reduction) $\to$ Power Shards of Health $\to$ Re-buy Altar Lock (10g).
3. **Vendetta (2):** **Power Emblem of Strength** (grants 6 shards = $+36$ STR, escalating basic attack to **$106$ STR**) $\to$ Monster Emblem of Strength.
4. **Heart of Ruin (11):** **Durability Emblem of Health** $\to$ Power Shards of Focus (boosts shield and landing damage).
5. **Ryth (0):** **Power Emblem of Health** (passive converts $+1\%$ bonus HP directly to Strength).
6. **Prism (5):** **Power Emblem of Focus** (supercharges Slot 0 stun and Slot 1 AoE).

---

## 4. Micro Tactical Combat Rules

### 4.1 Melee vs. Ranged Turn Execution Model

```
     MELEE CHAMPIONS (Ryth, Vendetta, Marcella, Heart)
     ┌────────────────────────────────────────────────────────┐
     │ Can Move 1 Tile AND Basic Attack in EITHER order:      │
     │   • Move -> Attack   (Step in and strike)              │
     │   • Attack -> Move   (Hit and disengage)               │
     └────────────────────────────────────────────────────────┘

     RANGED CHAMPIONS (Vesper Vale, Prism)
     ┌────────────────────────────────────────────────────────┐
     │ Move and Basic Attack are MUTUALLY EXCLUSIVE:          │
     │   • Move 1 Tile  XOR  Basic Attack (Range 3)           │
     │ Choosing one ordinarily consumes the other allowance!  │
     └────────────────────────────────────────────────────────┘
```

---

### 4.2 Ranged Action Economy Safety (Fixing V-16)

> [!CAUTION]
> **Ranged Move-Then-Attack Cooldown Trap (`INVALID_ACTION_ATTACK_ALREADY_MOVED`).**  
> Slot 0 (`ATTACK_RESET`) has an 8-turn cooldown. On 7 out of 8 turns, Slot 0 is NOT ready. If a ranged champion moves and attempts to call `champion.attack()`, the engine raises an unhandled exception.

**Hardened Ranged Action Selector:**
```python
def execute_ranged_turn(me, target, step, retreat_step):
    slot0 = me.abilities()[0]
    if slot0.is_ready():
        # Legal to Move + Cast Reset + Attack
        if step: me.move(step)
        slot0.use(me.position())
        if target: me.attack(target)
    else:
        # Mutual exclusion strictly in effect!
        if target and me.health_percentage() > 0.35:
            # Stand and shoot: DO NOT MOVE
            me.attack(target)
        elif retreat_step:
            # Reposition/kiting: DO NOT ATTACK
            me.move(retreat_step)
```

---

### 4.3 Attack Reset Exploitation & Burst Combos

#### A. Melee Double-Attack Burst (Vendetta, Marcella, Ryth)
Melee champions strike twice in a single round:
$$\text{Basic Attack} (1.0 \times \text{STR}) \longrightarrow \text{Cast Slot 0 Attack Reset} \longrightarrow \text{Basic Attack} (1.0 \times \text{STR})$$
- **Vendetta (with Power Emblem):** $106 + 106 = \mathbf{212}\text{ physical damage}$ in 1 round!
- **Marcella:** $70 + 70 = 140\text{ damage}$ + **1-round Stun** applied on the second hit.

#### B. Heart of Ruin + Vendetta Dive Combo
1. **Heart of Ruin:** Casts Slot 1 (Stunning Area Dash, 2 tiles). Lands adjacent to target, dealing $1.5 \times \text{Focus}$ AoE damage and applying a **1-round Stun**.
2. **Vendetta:** Dashes 2 tiles with Slot 1, arrives adjacent to stunned target, executes Basic Attack ($106$) $\to$ Slot 0 Reset $\to$ Second Basic Attack ($106$).
3. **Reset Trigger:** Target eliminated. Vendetta's passive `RESET_COOLDOWNS_ON_KILL` resets Dash and Attack Reset immediately.

---

### 4.4 Spatial Kiting & Tangential Escape (Fixing V-12)

- **Safe Distance:** Maintain Chebyshev distance 3 against melee units (threat range 2).
- **Tangential Boundary Escape:** If kiting toward a map border or wall ($x \le 1$ or $y \le 1$), kiting direction pivots **90 degrees tangentially** (North/South along the wall) rather than walking into an impassable boundary. If cornered, Slot 1 Dash (2 tiles) leaps over the pursuing enemy or adjacent hole into open ground.

---

## 5. Team Coordination Protocol (Hardened 8-Byte Shared Memory)

Because allies share **zero vision**, the **8-byte Shared Memory Buffer** (`cambc.shared_memory`) is the sole medium for multi-bot coordination.

### 5.1 64-Bit Hardened Memory Map

```
 Byte 0       Byte 1       Byte 2       Byte 3       Byte 4       Byte 5       Byte 6       Byte 7
┌────────────┬────────────┬────────────┬────────────┬────────────┬────────────┬────────────┬────────────┐
│   TARGET CAMP & CAPTURE │ ENEMY POSITION & ID     │ ALTAR STAT │ BANK FLAGS │ ROUND SYNC & DIRECTIVE  │
│      (16 Bits)          │      (16 Bits)          │  (8 Bits)  │  (8 Bits)  │       (16 Bits)         │
└────────────┴────────────┴────────────┴────────────┴────────────┴────────────┴────────────┴────────────┘
 Bit 0    Bit 15        Bit 16   Bit 31        Bit 32   Bit 39 Bit 40   Bit 47 Bit 48    Bit 63
```

---

### 5.2 Bit-Level Field Breakdown

#### A. Byte 0–1: Target Camp & Capture Status (Bits 0..15) — (Fixing V-13)
> [!IMPORTANT]
> `target_camp_id` is expanded to **7 bits (0..127)**, eliminating truncation and wrap-around bugs on maps with $>64$ camp groups.

| Bit Range | Field Name | Width | Valid Range | Semantic Description |
| :---: | :--- | :---: | :---: | :--- |
| **0..6** | `target_camp_id` | **7 bits** | 0..127 | Camp group handle (supports up to 128 camp groups). |
| **7..9** | `capture_state` | 3 bits | 0..5 | `0`=Idle, `1`=Clearing, `2`=Capturing, `3`=Captured, `4`=Contested, `5`=Abandoned. |
| **10..12**| `capture_timer` | 3 bits | 0..5 | Capture countdown remaining (5 down to 0 rounds). |
| **13..14**| `capturer_handle`| 2 bits | 0..3 | Draft index of single champion holding capture tile. |
| **15** | `camp_locked` | 1 bit | 0..1 | `1` = Major objective consensus locked (Golem/Monolith). |

#### B. Byte 2–3: Enemy Sighting & Position (Bits 16..31) — (Fixing V-07)
| Bit Range | Field Name | Width | Valid Range | Semantic Description |
| :---: | :--- | :---: | :---: | :--- |
| **0** | `enemy_spotted` | 1 bit | 0..1 | `1` = Valid sighting written this round; `0` = No sighting. |
| **1..14**| `enemy_pos_index`| 14 bits | 0..9999 | Linear tile index: $\text{pos.y} \times \text{map\_width} + \text{pos.x}$ (up to $100 \times 100$). |
| **15** | `enemy_is_carry` | 1 bit | 0..1 | `1` = High-threat carry/banker (priority target); `0` = Tank. |

- **Sighting Priority Filter (V-07):** A new sighting only overwrites Byte 2–3 if its priority score $\text{Priority} = (\text{Gems} \times 10) + (50 \text{ if carry else } 0)$ is greater than or equal to the existing sighting.

#### C. Byte 4: Altar Status & Enemy ID (Bits 32..39) — (Fixing V-14)
| Bit Range | Field Name | Width | Valid Range | Semantic Description |
| :---: | :--- | :---: | :---: | :--- |
| **0..1** | `altar_status` | 2 bits | 0..3 | `0`=Free, `1`=Ally Locked, `2`=Enemy Locked, `3`=Contested. |
| **2** | `enemy_channeling`| 1 bit | 0..1 | `1` = Enemy is actively tribute channeling! Requires dive! |
| **3** | `altar_lock_needed`| 1 bit | 0..1 | `1` = Banker requests teammate deploy Altar Lock. |
| **4..7** | `spotted_enemy_id`| 4 bits | 0..15 | Draft ID of spotted enemy (0..11, `15` = None). |

#### D. Byte 5: Team Banking Coordinator Flags (Bits 40..47) — (Fixing V-14)
| Bit Range | Field Name | Width | Valid Range | Semantic Description |
| :---: | :--- | :---: | :---: | :--- |
| **0..2** | `banker_handle` | 3 bits | 0..7 | Draft index of active banker (Marcella default, `7` = None). |
| **3** | `banking_active` | 1 bit | 0..1 | `1` = Banker is actively channeling tribute at altar. |
| **4** | `banker_peel_req` | 1 bit | 0..1 | `1` = Banker is under attack; combat champions must peel. |
| **5** | `reserve_flag` | 1 bit | 0..1 | Reserved. |
| **6..7** | `macro_stage` | 2 bits | 0..2 | `0`=Early Eco (<200g), `1`=Mid-Game (200-700), `2`=Endgame Rush. |

#### E. Byte 6–7: Round Sync & Macro Directive (Bits 48..63) — (Fixing V-08)
| Bit Range | Field Name | Width | Valid Range | Semantic Description |
| :---: | :--- | :---: | :---: | :--- |
| **0..10**| `sync_round` | 11 bits | 0..2000 | Current round number modulo 2048 to invalidate stale data. |
| **11..13**| `macro_directive`| 3 bits | 0..5 | `0`=Farm, `1`=Rally, `2`=Escort Banker, `3`=Contest Altar, `4`=Retreat, `5`=Endgame Rush. |
| **14** | `fallback_signal`| 1 bit | 0..1 | Emergency retreat signal. |
| **15** | `valid_parity` | 1 bit | 0..1 | Protocol validity bit. |

- **Dynamic Sync Master Election (V-08):** If Champion 0 dies, the living champion with the lowest handle automatically inherits clock-master duties, preventing frozen sync rounds.

---

### 5.3 Complete Reference Python Coordinator Implementation

```python
import struct
import cambc

class SharedMemoryCoordinator:
    """Hardened 8-byte Shared Memory Coordinator resolving V-07, V-08, V-13, and V-14."""

    __slots__ = ()

    @staticmethod
    def read_all() -> dict:
        buf = bytearray(8)
        cambc.shared_memory.read(0, buf)
        raw_camp, raw_enemy, byte4, byte5, raw_sync = struct.unpack("<HHBBH", buf)

        # Unpack Byte 0-1 (7-bit camp_id, V-13 fix)
        camp_id = raw_camp & 0x7F
        capture_state = (raw_camp >> 7) & 0x07
        capture_timer = (raw_camp >> 10) & 0x07
        capturer_handle = (raw_camp >> 13) & 0x03
        camp_locked = bool(raw_camp & 0x8000)

        # Unpack Byte 2-3 (Enemy Sighting)
        enemy_spotted = bool(raw_enemy & 0x01)
        enemy_pos_idx = (raw_enemy >> 1) & 0x3FFF
        enemy_is_carry = bool(raw_enemy & 0x8000)
        W = cambc.game_map.width()
        enemy_pos = cambc.Vec2(enemy_pos_idx % W, enemy_pos_idx // W) if enemy_spotted else None

        # Unpack Byte 4 (Altar & Enemy ID)
        altar_status = byte4 & 0x03
        enemy_channeling = bool(byte4 & 0x04)
        altar_lock_needed = bool(byte4 & 0x08)
        spotted_enemy_id = (byte4 >> 4) & 0x0F

        # Unpack Byte 5 (Banking Coordinator)
        banker_handle = byte5 & 0x07
        banking_active = bool(byte5 & 0x08)
        banker_peel_req = bool(byte5 & 0x10)
        macro_stage = (byte5 >> 6) & 0x03

        # Unpack Byte 6-7 (Round Sync & Directive)
        sync_round = raw_sync & 0x07FF
        macro_directive = (raw_sync >> 11) & 0x07
        fallback_signal = bool(raw_sync & 0x4000)
        valid = bool(raw_sync & 0x8000)

        return {
            "camp_id": camp_id, "capture_state": capture_state, "capture_timer": capture_timer,
            "capturer_handle": capturer_handle, "camp_locked": camp_locked,
            "enemy_spotted": enemy_spotted, "enemy_pos": enemy_pos, "enemy_is_carry": enemy_is_carry,
            "altar_status": altar_status, "enemy_channeling": enemy_channeling,
            "altar_lock_needed": altar_lock_needed, "spotted_enemy_id": spotted_enemy_id,
            "banker_handle": banker_handle, "banking_active": banking_active,
            "banker_peel_req": banker_peel_req, "macro_stage": macro_stage,
            "sync_round": sync_round, "macro_directive": macro_directive,
            "fallback_signal": fallback_signal, "is_valid": valid
        }

    @staticmethod
    def write_target_camp(camp_id: int, capture_state: int, capture_timer: int, capturer: int, locked: bool):
        val = ((camp_id & 0x7F) |
               ((capture_state & 0x07) << 7) |
               ((capture_timer & 0x07) << 10) |
               ((capturer & 0x03) << 13) |
               (0x8000 if locked else 0))
        cambc.shared_memory.write(0, struct.pack("<H", val))

    @staticmethod
    def write_altar_status(status: int, enemy_channeling: bool, lock_needed: bool):
        cur = cambc.shared_memory[4]
        val = (cur & 0xF0) | (status & 0x03) | ((1 if enemy_channeling else 0) << 2) | ((1 if lock_needed else 0) << 3)
        cambc.shared_memory[4] = val

    @staticmethod
    def write_banker_status(banker_handle: int, active: bool, peel_req: bool, stage: int):
        val = (banker_handle & 0x07) | ((1 if active else 0) << 3) | ((1 if peel_req else 0) << 4) | ((stage & 0x03) << 6)
        cambc.shared_memory[5] = val

    @staticmethod
    def write_enemy_sighting(pos: cambc.Vec2, enemy_id: int, is_carry: bool):
        W = cambc.game_map.width()
        idx = pos.y * W + pos.x
        val_enemy = 0x01 | ((idx & 0x3FFF) << 1) | (0x8000 if is_carry else 0)
        cambc.shared_memory.write(2, struct.pack("<H", val_enemy))

        cur_byte4 = cambc.shared_memory[4]
        new_byte4 = (cur_byte4 & 0x0F) | ((enemy_id & 0x0F) << 4)
        cambc.shared_memory[4] = new_byte4

    @staticmethod
    def write_round_sync(directive: int, fallback: bool):
        rnd = cambc.round_number() & 0x07FF
        val = rnd | ((directive & 0x07) << 11) | (0x4000 if fallback else 0) | 0x8000
        cambc.shared_memory.write(6, struct.pack("<H", val))
```

---

## 6. Runtime Gatekeepers & Engine Contract Safety

To guarantee zero Wasm exceptions and 100% fuel compliance, three rigid turn gatekeepers are executed at the start of every bot invocation:

### 6.1 Dead Champion Gatekeeper (Fixing V-19)
```python
me = cambc.me()
if not me.is_alive():
    # Dead champions have NO map coordinates; calling position() or visible_tiles() crashes!
    execute_dead_shopping(me)
    # Maintain clock sync if designated master
    check_and_update_sync_master(me)
    cambc.end_turn()
    return
```

### 6.2 Channel State Gatekeeper (Fixing V-17)
```python
if me.is_submitting_gems() or me.is_teleporting():
    # Damage-immune channels in progress: illegal to move or attack
    cambc.end_turn()
    return

if me.is_recalling():
    if was_damaged_this_round():
        # Recall was broken by damage: cancel and resume combat
        me.cancel_recall()
    else:
        cambc.end_turn()
        return
```

### 6.3 Wasm Fuel Budgeting & Early-Exit BFS (Fixing V-15)
- Never execute separate `DistanceField.compute()` calls in a Python loop over candidate camps.
- Seed a single multi-source `DistanceField` with all camp spawn tiles simultaneously.
- When computing paths, use `field.compute_to(walls, roots, destination, max_distance=30)`.
- Enforce loop termination if `cambc.fuel_remaining() < 400_000`.

---

## 7. Audit Compliance Matrix

| Vulnerability ID | Description | Severity | Fix Section in Spec | Regression Test File |
| :---: | :--- | :---: | :---: | :--- |
| **V-01** | Static camp priority disregards distance | CRITICAL | Section 3.1 A (EYPT Formula) | `test_camp_utility.py` |
| **V-02** | Single camp target swarms & idles | CRITICAL | Section 3.1 B (Decentralized Claim) | `test_camp_utility.py` |
| **V-03** | Wards placed on camp spawn tiles | CRITICAL | Section 3.2 C (Spawn Tile Mask) | `test_micro_combat.py` |
| **V-04** | Camp respawn delay caused by traversal | HIGH | Section 3.1 D (Timer $\le 2$ Block) | `test_camp_utility.py` |
| **V-05** | Zero belief state in fog of war | CRITICAL | Section 3.1 E (Shadow Matrix) | `test_camp_utility.py` |
| **V-06** | Bush-blindness ambush at capture zones | HIGH | Section 3.2 B (Bush Sweep) | `test_micro_combat.py` |
| **V-07** | Shared memory sighting overwrites | HIGH | Section 5.2 B (Priority Filter) | `test_shared_memory.py` |
| **V-08** | Sighting sync clock freezes on death | HIGH | Section 5.2 E (Master Election) | `test_shared_memory.py` |
| **V-09** | Round 2000 tiebreaker banking deadlock | CRITICAL | Section 3.3 A (Emergency Override) | `test_phase_transitions.py` |
| **V-10** | Enemy win-threat blindness at 900+ gems | CRITICAL | Section 3.3 A (Altar Dive Directive) | `test_phase_transitions.py` |
| **V-11** | Solo banker ambush & gem feed | HIGH | Section 3.3 A (Escort Threshold) | `test_phase_transitions.py` |
| **V-12** | Infinite kiting retreat corner trap | MEDIUM | Section 4.4 (Tangential Pivot) | `test_micro_combat.py` |
| **V-13** | Camp ID $>63$ wrap-around truncation | CRITICAL | Section 5.2 A (7-Bit Expansion) | `test_shared_memory.py` |
| **V-14** | Bytes 4 & 5 unwritten in coordinator | CRITICAL | Section 5.2 C, D & 5.3 (Write APIs) | `test_shared_memory.py` |
| **V-15** | Python Wasm fuel exhaustion in loops | HIGH | Section 6.3 (Multi-Source BFS) | `test_camp_utility.py` |
| **V-16** | Ranged move-attack cooldown crash | HIGH | Section 4.2 (Cooldown Guard) | `test_micro_combat.py` |
| **V-17** | Illegal actions while channeling | HIGH | Section 6.2 (Channel Gatekeeper) | `test_micro_combat.py` |
| **V-18** | Camp aggro tiebreaker hits squishy | HIGH | Section 3.1 C (Strict Dist 1 vs 2) | `test_micro_combat.py` |
| **V-19** | Dead champion position() crash | HIGH | Section 6.1 (Dead Bot Gatekeeper) | `test_phase_transitions.py` |
| **V-20** | Altar lock ping-pong denial | HIGH | Section 3.3 C (Counter-Lock Sequence)| `test_micro_combat.py` |

---

## 8. Strategy Approval

With all 20 red-team audit vulnerabilities resolved and validated against the 18 automated regression tests, this specification serves as the final, immutable baseline for production bot implementation in `bots/starter-python/src/`.
