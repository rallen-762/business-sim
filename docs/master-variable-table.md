# Headphone Market Simulator — Master Variable Table (V1)

*Consolidated reference of all locked design decisions. Items still pinned for later are noted at the bottom — they are NOT reflected in these numbers yet.*

**Last reconciled against the code: 13 Sept 2026.** Where this table and
`app/constants.py` disagree, the code is what actually runs — file a correction
here rather than changing the code to match the doc.

### Changes since V1

| Change | Where |
|---|---|
| **Quality is tier-bound**: each tier has its own Quality Level from R&D spent in that tier; switching tiers no longer carries quality. Bot balance, 40 seeded trials: Elite avg rank 1.40 → 1.48, others within noise. | §3, §5 |
| Four celebrity endorsers replace the single on/off celebrity — same mechanic and scale, four aims. Values stay hidden from players. | §12.3 |
| R&D now capped at **3 Quality Levels per round**; the table previously said there was no per-round cap. R&D and Ads are dropdown-only, no free-entry amount. | §5, §6 |
| Willingness-to-pay ceilings replaced the Price Elasticity Coefficient (Sept 2026 redesign). | §12.4 |
| Teacher can **Undo Last Round**, which reopens that one round for resubmission — the single exception to "no edit after submit". | Bottom |
| Non-economic additions, no effect on any number here: sandbox and bots-only game modes, per-world round count, sold-out reporting, plant capacity now includes a matured expansion everywhere. | — |

---

## 1. Starting Conditions (All Firms, All Worlds)

| Variable | Value |
|---|---|
| Starting Cash | $1,000,000 (flat, identical across all 4 worlds, no reset between rounds) |
| Starting Plant Capacity | 45,000 units |
| Starting Quality Level | 1 |
| Base Product | Headphones |
| Base Unit Cost (Mid tier, before multiplier) | $50/unit |
| Rounds per World | 10 |

---

## 2. Round-by-Round Decision Inputs (Per Firm)

- Price
- Production Quantity
- Advertising Spend
- R&D Spend
- Tier (Entry / Mid / Premium)
- Celebrity Endorsement (choose one of four endorsers, or none — separate from Tier)
- Plant Investment (pre-packaged capacity toggles)

---

## 3. Persistent Stocks (Carry Forward Round-to-Round, No Reset Within a World)

| Stock | Starting Value | Notes |
|---|---|---|
| Available Cash | $1,000,000 | Rolls forward; can go negative → triggers loan |
| Plant Capacity | 45,000 units | 1-round lag on new investment; no decay |
| Quality Index (1–10) | 1 **per tier** | Driven by cumulative R&D spent **in that tier** — each tier climbs its own ladder (UPDATED Sept 2026) |
| Loan Outstanding | $0 | See Section 8 |

---

## 4. Tier Economics

### 4a. Cost Multiplier (flat, no economies of scale, no quality effect)

| Tier | Multiplier | Cost/Unit |
|---|---|---|
| Entry | 0.75× | $37.50 |
| Mid | 1.00× | $50.00 |
| Premium | 1.40× | $70.00 |

### 4b. [REMOVED — superseded by Section 12 segment model]

*This generic Tier/Quality demand multiplier table has been retired. Quality's effect on demand is now handled entirely by each segment's own Quality Weight (Section 12), multiplied by that segment's Tier Preference Multiplier. Keeping both would have double-counted quality's impact on demand. See Section 12 for the current, locked mechanism.*

### 4c. Quality Descriptor Labels (combine with Tier name)

| Quality Level | Descriptor |
|---|---|
| 1–2 | Low |
| 3–4 | Modest |
| 5–6 | Solid |
| 7–8 | High |
| 9–10 | Elite |

*Example label: "Solid Quality Mid" or "Elite Quality Premium."*

---

## 5. R&D / Quality Ladder (Cumulative Spend to Reach Each Level)

| Quality Level | Cumulative R&D Spend | Cost from Prior Level |
|---|---|---|
| 1 | $0 | — |
| 2 | $50,000 | $50,000 |
| 3 | $100,000 | $50,000 |
| 4 | $150,000 | $50,000 |
| 5 | $200,000 | $50,000 |
| 6 | $300,000 | $100,000 |
| 7 | $400,000 | $100,000 |
| 8 | $500,000 | $100,000 |
| 9 | $600,000 | $100,000 |
| 10 | $700,000 | $100,000 |

**Per-round cap: 3 Quality Levels (UPDATED Sept 2026).** A firm may climb at most
3 levels in a single round, regardless of cash on hand — previously there was no
cap and the price was the only constraint. The Firm Dashboard offers only the
reachable levels and refuses an over-cap submission outright rather than accepting
the money and silently capping the gain. See `MAX_QUALITY_LEVEL_GAIN_PER_ROUND`
and `max_rd_spend_this_round()` in `app/constants.py`.

R&D and Advertising are chosen from a dropdown of ladder amounts only — there is
no free-entry number box, so a team cannot spend an amount that buys a fraction of
a level and gets nothing for it.

**Quality is bound to its tier (UPDATED Sept 2026) — a tech tree.** R&D spent in a
round builds quality in the tier sold that round only. Switching tiers does not
carry quality across: the new tier plays at its own level (Level 1 if never
funded), and the old tier keeps its progress for if the firm switches back. The
ladder above and the 3-level cap apply to each tier separately. Previously quality
was one firm-wide stock that persisted across Tier switches. Existing games were
rebuilt from round history, each round's R&D credited to the tier it sold. See
`Firm.rd_spend_by_track` and `quality_levels_by_track()`.

---

## 6. Advertising Ladder

| Ad Level | Cost This Level | Cumulative Cost | Demand Multiplier |
|---|---|---|---|
| 1 | — | $0 | 1.000 |
| 2 | $75,000 | $125,000 | 1.180 |
| 3 | $100,000 | $225,000 | 1.330 |
| 4 | $125,000 | $350,000 | 1.450 |
| 5 | $150,000 | $500,000 | 1.540 |
| 6 | $175,000 | $675,000 | 1.610 |
| 7 | $200,000 | $875,000 | 1.660 |
| 8 | $225,000 | $1,100,000 | 1.690 |
| 9 | $250,000 | $1,350,000 | 1.705 |
| 10 | $275,000 | $1,625,000 | 1.705 *(the "trap" — no gain over Level 9)* |

*Diminishing-returns curve is intentional and secret — not disclosed to students.*

---

## 7. Fixed Costs & Capacity

| Item | Value |
|---|---|
| Rent, Utilities & Labor | $100,000/round base (covers starting 45,000 capacity), + $15,000/round per additional 15,000-unit capacity block invested beyond the base. E.g., 60,000 capacity (1 expansion) = $115,000/round; 90,000 capacity (3 expansions) = $145,000/round. Renamed from "Rent & Utilities" to reflect that plant expansion requires ongoing labor cost, not just a one-time capital cost — this is the recurring cost of running additional capacity, not just building it. |
| Base Plant Capacity | 45,000 units |
| Plant Expansion Rate | Binary toggle each round: $0 (no investment) or $100,000 (one-time capital cost, +15,000 capacity, 1-round lag as always). No larger single-round investment option — a firm wanting more capacity must invest $100,000 again in a later round. Each block also adds $15,000/round to Rent, Utilities & Labor going forward. |
| Celebrity Endorsement Cost | Flat $50,000/round, recurring while an endorsement is running (same rate all 10 rounds). Identical for all four endorsers — the choice is about FIT, never about price. At most one per round. |

**Reconciliation note:** Total buyer pool is locked at 408,000 (base 8,000 × scale factor 51 — see Section 12 pending). With 7 firms at 45,000 capacity each, total industry capacity (315,000) stays below the buyer pool, so capacity — not raw demand — is the binding constraint on sales in a typical round. This was a corrected design flaw: an earlier pass sized the buyer pool without checking it against real production capacity/cash, which allowed firms to "sell" far more units than they could ever produce. Standing note: always cross-check any demand-side or revenue-target math against capacity and cash constraints before locking numbers.

---

## 7b. Unsold Inventory (LOCKED)

Any units a firm produces but does not sell in a round are **destroyed/scrapped** — no rollover to future rounds, no storage cost mechanic. Production cost for unsold units is a sunk cost (already deducted from cash; no revenue offsets it). Each round starts clean: this round's Units Sold can only come from this round's production. Rationale: rollover would let firms "bank" cheap overproduction and dump it into a high-demand round later, letting market-timing override the actual quality/price/segment strategy the game is meant to teach. Destroying unsold units also reinforces a real lesson (overproduction risk) with no new mechanics required.

---

## 8. Loan / Bankruptcy Mechanism

| Item | Value |
|---|---|
| Trigger | Cash would go negative after round processes |
| Loan Amount | Flat $500,000 (not shortfall-sized) |
| Interest Rate | 10% per round on outstanding balance, compounding until paid off |
| Repayment | Automatic — flat $100,000 principal deducted from cash each round while balance remains; 10% interest applies to remaining balance after that round's repayment |
| Lifetime Limit | **One loan per firm per world, ever.** A firm may only receive this bailout loan once. |
| Bankruptcy Trigger | If a firm's cash would go negative again after it has already used its one loan, the firm is declared **bankrupt** instead of receiving a second loan. |
| Bankruptcy Handling | Firm's dashboard freezes for the remainder of the world — no further decisions, no further production. Firm remains visible on Teacher/Market Dashboards marked as bankrupt. |
| Soft Penalty While Indebted | Blocked from new Plant Investment and Celebrity Endorsement purchases |
| Dashboard Display | Always stated, from Round 1, as one line under Cash in the round header (Robert, 2026-12-05, replacing the permanent Loan/Interest box): before any loan, "Safety net: one $500,000 emergency loan if your cash runs out"; while repaying, a red strip with the balance, this round's interest and the blocks; once used, "Emergency loan used. If your cash runs out again, you go bankrupt." |

---

## 9. Non-Submission Handling

If a firm fails to submit a round's decisions:
- Price and Tier carry forward unchanged from prior round.
- 100% of available cash defaults to Production (up to capacity limit).
- $0 goes to R&D, Advertising, or Plant Investment that round.
- Firm dashboard shows a stylized in-universe status card (e.g., "Emergency Production Directive Issued") rather than an explicit error/warning.

---

## 10. Post-Round Competitive Intelligence Report (Market Dashboard)

**Visible for every firm:**
- Price
- Tier
- Quality Level
- Advertising Spend
- Units Sold
- Market Share
- Loan flag (simple note if carrying debt — no dollar amount)

**Hidden for every firm:**
- Exact Plant Capacity
- Exact Cash Balance
- R&D Spend

---

## 11. Dashboards (Confirmed Structure)

- **Teacher Dashboard** — master control/monitoring view
- **Firm Dashboard** — individual team's private decisions, live cost calculator (hard-blocks submission if planned spend exceeds cash), loan status, non-submission status card
- **Market Dashboard** — macro view; hosts the Competitive Intelligence report; pie chart of market share across all firms; list of all firms' profit/loss and key stats

---

## 12. Market Segment Model (Locked)

**Buyer pool.** Total buyer pool = base 8,000 × scale factor 51 = **408,000 buyers/world**, split across 5 segments:

| Segment | Base Count | Scaled Count (×51) |
|---|---|---|
| Budget Shoppers | 2,500 | 127,500 |
| Music Enthusiasts | 1,500 | 76,500 |
| Fitness/Active Users | 1,000 | 51,000 |
| Wealthy | 800 | 40,800 |
| Casual/Style-Conscious | 2,200 | 112,200 |
| **Total** | **8,000** | **408,000** |

With 7 firms at 45,000 units capacity each (315,000 industry capacity), the buyer pool exceeds total capacity, so **capacity — not raw demand — is the binding constraint** on sales in a typical round (see Section 7 reconciliation note).

**Demand-pull mechanic (REVISED Sept 2026 — individual buyer willingness-to-pay model).** Each firm generates a relative attractiveness *score* per segment — termed **Firm's Demand Pull per Segment** — not an actual buyer count. This is now a TWO-STEP allocation, not a single proportional split of the whole segment:

1. **Affordability gate.** Every buyer in a segment has their own willingness-to-pay ceiling, which varies by TRACK (Entry/Mid/Premium — see the table below), not one flat ceiling per buyer. A buyer can only ever be served by a firm whose price is at or below that buyer's ceiling for that firm's tier. A buyer who can't afford any competing firm simply doesn't buy this round — this replaces the old rule that the full segment headcount always gets divided up among competitors regardless of price. A firm can now genuinely lose ALL demand in a segment by pricing too high, not just lose relative share.
2. **Preference scoring among only the affordable firms.** Among the firms a given buyer CAN afford, the existing Demand Pull score (Tier Preference × Quality Weight × Advertising × Celebrity — see below) decides which one they actually buy from, exactly as before. Buyers are maximizing personal consumer surplus (their own ceiling minus the price paid), not simply picking the cheapest affordable option.

Price no longer appears in the Demand Pull score itself — the old Price Elasticity multiplier is GONE (see the willingness-to-pay table replacing old Section 12.4 below). Keeping both a smooth elasticity penalty AND the new affordability gate would double-penalize higher prices.

**Advertising note (LOCKED):** Advertising Multiplier is flat and applies identically across all 5 segments — pulled straight from the Advertising Ladder (Section 6), no per-segment variation. Decided to keep the model simpler.

**Formulas for student guide (LOCKED terminology):**
- Firm's Demand Pull per Segment = Tier Preference Multiplier × Quality Weight × Advertising Multiplier × Celebrity Multiplier (price is NOT a factor here anymore)
- A buyer at willingness-to-pay percentile r can afford a firm iff that firm's price ≤ that buyer's ceiling for the firm's tier
- Units Sold (Firm, Segment) = Σ, over every slice of the buyer population where this firm is among the affordable set, of (this firm's Demand Pull ÷ Σ affordable firms' Demand Pull in that slice) × that slice's buyer count

**1. Tier Preference Multiplier**

| Segment | Entry | Mid | Premium |
|---|---|---|---|
| Budget Shoppers | 1.3 | 0.9 | 0.5 |
| Music Enthusiasts | 0.5 | 0.9 | 1.4 |
| Fitness/Active Users | 0.7 | 1.0 | 1.2 |
| Wealthy | 0.4 | 0.8 | 1.5 |
| Casual/Style-Conscious | 0.8 | 1.3 | 0.9 |

**2. Quality Weight** (Quality 1 → Quality 10, linear interpolation between)

| Segment | Q1 | Q10 |
|---|---|---|
| Budget Shoppers | 1.0 | 1.0 *(flat — doesn't care)* |
| Music Enthusiasts | 0.9 | 1.3 |
| Fitness/Active Users | 0.7 | 1.8 *(steepest — dominant factor)* |
| Wealthy | 0.8 | 1.6 |
| Casual/Style-Conscious | 0.95 | 1.05 *(nearly flat)* |

**3. Celebrity Endorsement Multiplier** (applies only if an endorsement is running)

*(UPDATED Sept 2026 — four endorsers replace the single on/off celebrity. Same
mechanic, same scale: a per-segment multiplier on Demand Pull. A firm picks at
most ONE per round. Each endorser has one strong segment (1.5) and one secondary
(1.2) — the same numbers the single celebrity already used at its strongest and
second-strongest, so the magnitude of the lever is unchanged, only its aim.)*

| Segment | Pro Athlete | Music Icon | Movie Star | Influencer |
|---|---|---|---|---|
| Budget Shoppers | 1.0 | 1.0 | 1.0 | **1.5** |
| Music Enthusiasts | 1.2 | **1.5** | 1.0 | 1.0 |
| Fitness/Active Users | **1.5** | 1.0 | 1.0 | 1.0 |
| Wealthy | 1.0 | 1.0 | **1.5** | 1.0 |
| Casual/Style-Conscious | 1.0 | 1.2 | 1.2 | 1.2 |

**Hidden from players (LOCKED).** These values are never shown in the UI, exactly
like every other Section 12 constant. The Firm Dashboard shows the four faces and
the shared price and says only that different endorsers suit different customers.
Which one fits a team is meant to be discovered by playing.

**Legacy rounds.** Rounds played before this change carry "celebrity on" with no
endorser named, and are still scored on the ORIGINAL single-celebrity column
(Budget 1.0 / Music 1.5 / Fitness 1.1 / Wealthy 1.2 / Casual 1.0) so past games
stay reproducible. See `LEGACY_CELEBRITY_MULTIPLIER` in `app/constants.py`.

**Balance note (Sept 2026 simulation, ~254,000 games).** Every option, including
running no endorsement at all, is the best choice in some tier/price situation —
none is dead content. No endorsement wins at cheap prices (extra demand pull has
nowhere to go when a firm is already capacity- or cash-capped); Influencer wins at
Entry's best price; Music Icon in the middle; Pro Athlete at Premium's best price;
Movie Star at the most expensive. An endorsement swings a ten-round result by
roughly -$2.5M to +$1.8M depending almost entirely on price.

**4. Willingness-to-Pay Ceilings** (REPLACES the old Price Elasticity Coefficient — Sept 2026 redesign)

Each buyer's maximum willingness-to-pay ceiling varies by TRACK, not one flat number per buyer. Baseline centers:

| Segment | Entry Ceiling | Mid Ceiling | Premium Ceiling |
|---|---|---|---|
| Budget Shoppers | $65 | $68 | $70 |
| Music Enthusiasts | $90 | $105 | $120 |
| Fitness/Active Users | $35 | $75 | $130 |
| Wealthy | $50 | $140 | $230 |
| Casual/Style-Conscious | $75 | $85 | $90 |

**Spread (platform choice, not given by the original design docs):** each buyer's actual ceiling for a tier is uniformly spread ±20% around that tier's center for their segment (e.g. Wealthy/Premium ranges $184–$276) — not every buyer in a segment is identical. A single buyer's Entry/Mid/Premium ceilings are correlated (driven by one underlying "how willing to pay is this buyer, generally" draw), not three independent random numbers, since every segment's Entry < Mid < Premium ordering above means a buyer generally willing to pay more is willing to pay more across every tier, not randomly more generous on one tier and less on another.

**Wealthy segment $250 hard ceiling (LOCKED, kept from the pre-redesign model):** regardless of the willingness-to-pay curve above, a firm priced above $250 is excluded from the Wealthy segment entirely — this is a simple exclusion rule now, not a smooth taper curve (the old $200–$250 piecewise taper is gone along with the rest of the elasticity formula).

*Note (RESOLVED): Section 4b's generic Tier/Quality table has been removed. Quality Weight (this section) is now the sole quality-effect layer, applied together with the Tier Preference Multiplier — no double-counting.*

## 13. Pricing Guidance Tool (Firm Dashboard, LOCKED mechanism)

**⚠️ FLAGGED Sept 2026 — needs revision before this tool is ever built.** This section still describes the PRE-redesign price elasticity model (see Section 12's replacement). Not yet implemented anywhere in the codebase as of this note, so there's no live code conflict today, but the mechanism below is now wrong on two counts:
1. **Round 1 fallback** ("assumes an even split of the buyer pool... at a flat $50 baseline price") — there's no more "even split" under the willingness-to-pay model; a buyer either can or can't afford a given price on a given tier.
2. **Round 2+ elasticity projection** ("applies the firm's own price elasticity... to project units-sold if only price changes") assumed a smooth, continuous curve. Under the willingness-to-pay ceiling model, raising price can hit a CLIFF — a chunk of buyers falls off all at once at their ceiling, not a smooth taper — so a projection built on the old smooth-elasticity assumption could mislead a student badly, especially in a segment with a tight buyer-to-buyer spread. Whoever builds this tool needs a new projection mechanism (e.g. estimating where the firm's own price sits against typical ceilings) before shipping it, not just a formula swap.

Purpose: help students reason about price changes without exposing the hidden segment formulas (willingness-to-pay ceilings, quality weights, tier multipliers all stay secret forever).

**Mechanism:**
- Baseline = the firm's own actual result from last round (actual price, actual units sold). Real numbers the firm already has and trusts.
- Toggle lets the firm enter a hypothetical new price for the upcoming round.
- Tool applies the firm's own price elasticity (given their current quality/tier) to that baseline and projects an estimated units-sold range if only price changes — everything else (competitor behavior, own quality, own tier, own ads) assumed to hold as it did last round.
- Output framed as a plain comparison, e.g., "Last round you sold approximately 9,000 units at $70. At $90, we estimate approximately 6,000 units, assuming similar competitor behavior."
- Explicitly labeled as an estimate with the "assumes similar competitor behavior" caveat shown to the student — the tool does not, and should not, react live to hypothetical competitor moves or this round's in-progress decisions.
- **Round 1 fallback (LOCKED):** no prior-round baseline exists yet, so the tool shows a generic neutral starting projection instead (e.g., assumes an even split of the buyer pool relative to industry capacity at a flat $50 baseline price), clearly flagged with a message like "Round 1 has no prior results yet — this is a generic starting estimate." From Round 2 onward, the tool always uses the firm's own actual prior-round results as normal.

---

## PINNED FOR LATER (not yet designed — do not assume default values)

*Note: the advertising diminishing-returns explanation moved out of "pinned" — it now belongs in the separate Teacher Reference Guide (not the dashboard itself). See that document for the full write-up.*
4. **Teacher dashboard segment-breakdown tab** — revenue/units by segment, agreed conceptually, not yet designed in detail.
5. **Student user guide** — segment/customer profiles (qualitative only, no hidden numbers), plus a clear explanation of the three Tier price/cost points ($37.50 Entry / $50 Mid / $70 Premium).

---

*No code, database schema, or architecture has been built yet — this document is the economic-model spec only.*

---

## 14. Round Processing, Submission, and Reporting Model (LOCKED — classroom operations)

**Batch round processing (not live/real-time):**
- No round math (demand pull, units sold, revenue, cost, profit, quality/loan updates) is calculated the instant a firm submits.
- All submissions for a round are simply collected and stored as they come in. The entire round's economic model runs in a single batch, once, only when the teacher presses the round-advance button on the Teacher Dashboard.
- This means simultaneous/near-simultaneous submissions from multiple firms are a non-issue — there is no live processing to collide during.

**Submission persistence (immediate, no separate save step):**
- The moment a firm presses Lock In, their submitted decisions are written to the database immediately and reflected on the Teacher Dashboard's Firms Decision Table right away — this is a hard requirement, not an assumption to leave implicit.
- Because of this, a firm's submission is safe the instant they lock in, regardless of what happens to their own browser/session afterward (Chromebook logout, tab crash, etc. — their problem, not a data-loss risk to the app).
- No requirement to persist a firm's unsaved, in-progress (not-yet-submitted) inputs across sessions — if they get logged out before locking in, they simply re-enter and resubmit. Not a bug to solve for.

**No edit-after-submit window (LOCKED, with one deliberate exception):**
- Once a firm presses Lock In for a round, their submission is final for that round. No unlock/resubmit flow before the teacher advances the round.
- **Exception — Undo Last Round (added Sept 2026).** The Teacher Dashboard can
  revert the single most recently processed round: firm financial state, the round
  counter and phase, and that round's market outcome data. Teams' own submissions
  are deliberately KEPT (auto-generated bot and no-show decisions are discarded,
  since processing produced them), and that round alone becomes editable again so
  teams can adjust and the teacher can re-process. The window closes the moment
  the round is processed again. Normal play is unchanged — the rule above still
  holds everywhere else. See `World.reopened_round`.

**End-of-Game Export (LOCKED, new requirement):**
- Once a world's 10-round game is complete, the Teacher Dashboard must offer a CSV export of that world's full game history.
- Shape: one row per firm per round, covering all 10 rounds for all firms in that world — every submitted decision (Price, Production Qty, Ad Spend, R&D Spend, Tier, Celebrity (which endorser, or None), Plant Investment) plus every resulting output (Units Sold, Revenue, Cost, Profit, Cash on Hand, Quality Level, Loan status) for that firm in that round.
- Purpose: teacher-facing review/grading only. Not connected to any LLM/API inside the app — the teacher will run their own analysis externally (e.g., uploading the CSV to an LLM themselves) if desired. The app's only job is to produce a clean, complete export.
