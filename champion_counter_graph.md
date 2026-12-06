# Cambridge Battlecode 2026 — Champion Counter Graph & Draft Decision Matrix

This document provides the complete $12 \times 12$ analytical matchup matrix, counter graph, and draft opportunity cost model for Cambridge Battlecode 2026 (`cambc2026a`).

---

## 1. Champion Labeling & Numerical Index (0 to 11)

All draft options correspond to engine Draft IDs:

| ID | Champion | Class | Base HP | Base STR | Base FOC | Key Mechanistic Feature |
| :-: | :--- | :-: | :-: | :-: | :-: | :--- |
| **0** | **Ryth** | Melee | 1,200 | 45 | 100 | AoE Stun (Slot 0, 4 range), Attack Reset (Slot 1), $+1\%$ bonus HP as STR |
| **1** | **Vesper Vale** | Ranged | 1,000 | 55 | 100 | $+33\%$ Gold Passive, Attack Reset (Slot 0), Dash 2 tiles (Slot 1) |
| **2** | **Vendetta** | Melee | 1,000 | 70 | 100 | Cooldown resets on kill (monsters/heroes), Attack Reset, Dash 2 tiles |
| **3** | **Cassi & Issac** | Mixed | 600 / 900 | 30 / 40 | 70 / 100 | 2 bodies on map. **Linked Fate**: If either dies, both die & drop all gems |
| **4** | **Stellar** | Ranged | 650 | 30 | 70 | $2.0\times$ Focus single burst, $1.4\times$ Focus AoE. Low HP, no dash |
| **5** | **Prism** | Ranged | 700 | 35 | 80 | $+1.5$ Focus per carried gem, $1.5\times$ FOC + Stun, $1.0\times$ FOC AoE |
| **6** | **Marcella** | Melee | 1,200 | 45 | 60 | **100% Stun Immune**, $+2$ gold per tributed gem, enhanced stun attack |
| **7** | **Willow** | Ranged | 700 | 55 | 120 | $3.0\times$ Focus ally heal (cannot heal self), Attack Reset. Support kit |
| **8** | **Ren** | Melee | 900 | 35 | 100 | $0.2\times$ Focus retaliation on hit (even on death), 4-range Stun, Dash |
| **9** | **Varg** | Melee | 1,000 | 40 | 100 | Splash attack in radius 1, $2.5\times$ Focus Self-Shield (5 turns) |
| **10**| **Tavi** | Ranged | 900 | 45 | 110 | Remote shard shop anywhere, 100% spawn refund, 4-range Stun |
| **11**| **Heart of Ruin**| Melee | 1,000 | 30 | 100 | Up to $+50\%$ damage low HP, Self-Shield, Stunning Area Dash (2 tiles) |

---

## 2. Complete 12x12 Counter Payoff Matrix

Values represent the matchup advantage of **Row Champion** against **Column Champion**:
* **+2**: Hard counter (mechanically invalidates the opponent).
* **+1**: Soft counter (favored in trading, mobility, or range).
* **0**: Neutral / even trade.
* **-1**: Disfavored.
* **-2**: Hard countered.

| Row vs Col | 0: Ryth | 1: Vesper | 2: Vendetta | 3: C & I | 4: Stellar | 5: Prism | 6: Marcella | 7: Willow | 8: Ren | 9: Varg | 10: Tavi | 11: Heart |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **0: Ryth** | 0 | -1 | +1 | +2 | +1 | +1 | **-2** | +1 | 0 | +1 | 0 | 0 |
| **1: Vesper Vale** | +1 | 0 | -1 | +1 | +1 | +1 | +1 | +2 | +1 | +1 | 0 | -1 |
| **2: Vendetta** | -1 | +1 | 0 | +2 | +2 | +1 | -1 | +2 | -1 | 0 | +1 | 0 |
| **3: Cassi & Issac**| -2 | -1 | -2 | 0 | +1 | 0 | -1 | 0 | -1 | -2 | -1 | -2 |
| **4: Stellar** | -1 | -1 | -2 | -1 | 0 | 0 | -1 | +1 | -1 | +1 | -1 | -2 |
| **5: Prism** | -1 | -1 | -1 | 0 | 0 | 0 | -1 | +1 | 0 | +1 | 0 | -1 |
| **6: Marcella** | **+2** | -1 | +1 | +1 | +1 | +1 | 0 | +1 | +1 | +1 | +1 | +1 |
| **7: Willow** | -1 | -2 | -2 | 0 | -1 | -1 | -1 | 0 | -1 | -1 | -1 | -2 |
| **8: Ren** | 0 | -1 | +1 | +1 | +1 | 0 | -1 | +1 | 0 | +1 | 0 | 0 |
| **9: Varg** | -1 | -1 | 0 | +2 | -1 | -1 | -1 | +1 | -1 | 0 | -1 | -1 |
| **10: Tavi** | 0 | 0 | -1 | +1 | +1 | 0 | -1 | +1 | 0 | +1 | 0 | -1 |
| **11: Heart of Ruin**| 0 | +1 | 0 | +2 | +2 | +1 | -1 | +2 | 0 | +1 | +1 | 0 |

---

## 3. Key Mechanical Counter Justifications

1. **Marcella (+2) vs Ryth (-2)**:
   - Ryth's primary identity is his 4-range Area Stun.
   - Marcella is **100% immune to stuns**. Ryth's Slot 0 is reduced to low damage ($100$ dmg), while Marcella stuns Ryth with her enhanced attack and nukes him for $2.0 \times \text{FOC} = 120$ damage.
2. **Vendetta (+2) & Heart of Ruin (+2) vs Stellar (-2) & Prism (-1)**:
   - Stellar (650 HP) and Prism (700 HP) are fragile backline mages without dashes.
   - Vendetta and Heart of Ruin both have **2-tile dashes** that ignore holes and close distance instantly.
   - Heart of Ruin's dash stuns them on arrival and deals AoE damage; Vendetta dashes, attacks, resets attack, and executes, triggering full cooldown refreshes.
3. **Everyone vs Cassi & Issac (Linked Fate Penalty)**:
   - Cassi has only 600 HP (the lowest in the game).
   - Because of Linked Fate, an assassin or AoE champion (Vendetta, Heart of Ruin, Varg, Ryth) can simply target Cassi, instantly killing Issac as well and collecting double dropped gems + 100 gold.
4. **Vesper Vale (+1) vs Tanks (Ryth, Marcella, Varg)**:
   - Vesper Vale has 3 attack range and a 2-tile dash. Tanks without long dashes are kited indefinitely while Vesper builds a massive gold lead (+33% to +53%).

---

## 4. Mermaid Counter Network

```mermaid
flowchart TD
    subgraph Stun_Tanks ["Stun & Disruption Tanks"]
        Ryth["0: Ryth"]
        Ren["8: Ren"]
    end

    subgraph Anti_CC ["Stun Immunity"]
        Marcella["6: Marcella\n(Immune to Stuns)"]
    end

    subgraph Mobile_Assassins ["Gap-Closing Assassins"]
        Vendetta["2: Vendetta\n(Kill Resets)"]
        Heart["11: Heart of Ruin\n(Stun Dash & Execute)"]
    end

    subgraph Squishy_Artillery ["Squishy Artillery Mages"]
        Stellar["4: Stellar"]
        Prism["5: Prism"]
        Cassi["3: Cassi & Issac"]
    end

    subgraph Eco_Carries ["Economy & Scaling Carries"]
        Vesper["1: Vesper Vale\n(+33% Gold)"]
        Tavi["10: Tavi\n(Remote Shop)"]
    end

    %% Counter Edges
    Marcella -->|Hard Counters| Ryth
    Marcella -->|Negates Stun| Ren
    Ryth -->|Stun-Locks| Mobile_Assassins
    Mobile_Assassins -->|Dashes & Deletes| Squishy_Artillery
    Mobile_Assassins -->|Bursts Down| Vesper
    Eco_Carries -->|Out-Scales & Kites| Stun_Tanks
    Eco_Carries -->|Kites| Marcella
    Squishy_Artillery -->|Zone Control / Range| Stun_Tanks
```

---

## 5. The "Larger Picture": Draft Roles & Opportunity Costs

Drafting is not simply picking 1v1 counters. It is a constrained team-building optimization problem across **3 to 5 slots**.

### The 4 Mandatory Team Roles:
A mathematically winning team composition must satisfy:
1. **Frontline / Anchor (Min 1)**: Must be able to take camp aggro, absorb enemy burst, and contest altars.  
   *Options: Ryth (0), Marcella (6), Heart of Ruin (11), Ren (8).*
2. **Economy / Sustained DPS Carry (Min 1)**: Must have high basic attack damage and fast camp clearing.  
   *Options: Vesper Vale (1), Vendetta (2), Tavi (10).*
3. **Objective Disruptor / Finisher (Min 1)**: Must be able to interrupt enemy tribute channels (stun, displacement, or burst).  
   *Options: Marcella (6), Ryth (0), Heart of Ruin (11), Prism (5).*
4. **Utility / Wave Clear (Optional 4th/5th)**: Fast cluster clearing or support healing.  
   *Options: Varg (9), Willow (7), Stellar (4).*

### Opportunity Cost Rules:
* **The "One-and-Done" Rule**: When your team picks Champion $X$, you cannot pick $X$ again.
* **The "Niche Trap"**: Never pick a specialized counter (like Marcella) as your first pick. If opponent has not picked stuns yet, your counter value is wasted.
* **The "Universal Openers"**: Safe First Picks that fit any composition and have positive value against $>80\%$ of the roster:
  1. **Vesper Vale (1)**: Top economy, high DPS, mobile dash.
  2. **Vendetta (2)**: High base strength (70), kill resets on camps, dash mobility.
  3. **Ryth (0)**: Solid frontline (1,200 HP), scaling strength, 4-range area stun.

---

## 6. Draft Response Lookup Table

When opponent locks Pick $X$, select from these top 3 prioritized responses:

| Enemy Locks | Primary Counter | Secondary Synergy | Tactical Reasoning |
| :--- | :--- | :--- | :--- |
| **0: Ryth** | **6: Marcella** | **1: Vesper Vale** | Marcella completely neutralizes Ryth's stun; Vesper kites Ryth's 1-range melee. |
| **1: Vesper Vale** | **2: Vendetta** | **11: Heart of Ruin** | Vendetta/Heart dash 2 tiles, jump past Vesper's range, and burst her down. |
| **2: Vendetta** | **0: Ryth** | **8: Ren** | High HP tanks prevent Vendetta from getting quick kill resets; Ren retaliates. |
| **3: Cassi & Issac**| **11: Heart of Ruin** | **2: Vendetta** | AoE dive immediately kills 600 HP Cassi, killing Issac for free. |
| **4: Stellar** | **2: Vendetta** | **11: Heart of Ruin** | Stellar has 650 HP and no escape; gap closers eliminate her in 1 turn. |
| **5: Prism** | **6: Marcella** | **2: Vendetta** | Stun immunity ignores Prism's CC; assassin burst prevents gem accumulation. |
| **6: Marcella** | **1: Vesper Vale** | **10: Tavi** | Ranged mobility out-kites Marcella; Marcella cannot stun from range. |
| **7: Willow** | **2: Vendetta** | **1: Vesper Vale** | Willow cannot heal herself; dive Willow directly or out-DPS her healing. |
| **8: Ren** | **1: Vesper Vale** | **6: Marcella** | Ranged combat prevents Ren from using his melee attacks. |
| **9: Varg** | **0: Ryth** | **1: Vesper Vale** | Ryth stuns Varg through shield; Vesper kites Varg outside radius 1 splash. |
| **10: Tavi** | **2: Vendetta** | **11: Heart of Ruin** | Burst gap-close eliminates Tavi before his remote item advantage accumulates. |
| **11: Heart of Ruin**| **6: Marcella** | **0: Ryth** | Marcella ignores Heart's landing stun; Ryth locks down Heart before low-HP boost. |
