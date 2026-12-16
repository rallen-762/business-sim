"""
Shared query/computation logic for the Market Dashboard and the
Competitive Intelligence Report, used by both the firm-facing routes
(app/blueprints/market.py, scoped to the logged-in firm's own world) and
the teacher-facing routes (app/blueprints/teacher.py, scoped to whichever
world_id the teacher is looking at). Kept in one place so the two call
sites can never drift on what "market share," "cumulative," or "leading
track" means.

Edge cases considered:
 1. Unregistered/unclaimed firm slots never appear anywhere here -- they
    have no RoundResult rows (per the earlier fix excluding them from
    process_round), and cumulative/standings queries only ever look at
    RoundResult, so this is automatic, not a separate filter to remember.
 2. Zero rounds processed yet -- every function here degrades to an empty
    list / None rather than crashing; templates render an explicit
    "no data yet" state for that case.
 3. Market share divides by the round's TOTAL units sold across all firms
    -- guarded against division by zero (a round where literally nobody
    sold anything, e.g. universal extreme overpricing) by returning 0% for
    everyone rather than crashing.
 4. Cumulative Price has no sensible meaning (summing a price across
    rounds is nonsensical) -- cumulative_standings() reports Price as a
    current/latest-round snapshot, while Units Sold/Revenue/Profit are
    true lifetime sums. Confirmed with the user.
 5. Ties in cumulative profit are broken by firm slot_number for a stable,
    deterministic sort -- arbitrary but consistent, not a locked
    requirement.
 6. "Leading Track" per segment needs a track breakdown that RoundResult
    doesn't store directly (it only stores units sold by SEGMENT, not by
    segment+track) -- reconstructed by pairing each firm's per-segment
    units for the round with that same firm's RoundDecision.track for the
    same round, then summing per track. A segment with zero total sales
    that round has no leading track (None), not an arbitrary pick.
 7. The Competitive Intelligence Report deliberately OMITS plant capacity,
    cash balance, and R&D spend from its returned rows entirely (not just
    hidden by the template) -- so a future column added elsewhere can't
    get copy-pasted into this report and leak a number that's supposed to
    stay hidden from rival firms.
 8. The Competitive Intelligence Report's "loan flag" is a boolean (is this
    firm carrying debt at all), never the dollar amount -- matching the
    locked spec's "no dollar amount shown, just a flag."
"""

import math

from app.constants import (
    ROUNDS_PER_WORLD,
    SEGMENT_BUYER_COUNT,
    SEGMENTS,
    TRACKS,
    WEALTHY_CEILING_PRICE,
    segment_label,
    wtp_threshold_r,
)
from app.extensions import db
from app.models import Firm, RoundDecision, RoundResult, SegmentRoundResult

# 10 muted, industrial-palette hues (one per possible firm, MAX_FIRMS) --
# distinguishable enough in a pie legend, but no bright saturated defaults (the old set was
# literally a charting library's stock blue/orange/green/red/purple/cyan/
# yellow/pink). Single source of truth: the pie itself (build_pie_gradient),
# its on-chart percentage labels, and its legend swatches (all in
# market_dashboard.html, via pie_slices() below) use this same tuple -- no
# second hardcoded copy to drift out of sync.
PIE_COLORS = (
    "#6FA8A0",  # accent-primary teal
    "#C9A227",  # muted gold
    "#8FBF8F",  # sage green
    "#B5651D",  # rust orange
    "#7A8FA6",  # steel blue-grey
    "#A85C7A",  # dusty rose
    "#4A5A5E",  # panel-alt slate
    "#D9A05B",  # warm tan
    "#9B8AC4",  # lavender
    "#D8E0DF",  # pale silver
)

# Text color for a label drawn ON TOP of the matching PIE_COLORS entry
# (same index) -- computed once from each color's relative luminance
# (standard 0.2126R+0.7152G+0.0722B sRGB weighting) rather than guessed, so
# every on-chart label stays readable against its own slice regardless of
# whether that slice's color happens to be light or dark.
PIE_TEXT_COLORS = (
    "#14171A",  # on #6FA8A0 (bg-base -- dark text, that teal is fairly light)
    "#14171A",  # on #C9A227
    "#14171A",  # on #8FBF8F
    "#F0F0EC",  # on #B5651D (text-primary -- light text, that rust is darker)
    "#14171A",  # on #7A8FA6
    "#F0F0EC",  # on #A85C7A
    "#F0F0EC",  # on #4A5A5E
    "#14171A",  # on #D9A05B
    "#14171A",  # on #9B8AC4
    "#14171A",  # on #D8E0DF
)


def affordability_breakdown(decision, result, wtp_multiplier=1.0):
    """Per-segment "could these buyers afford you?" feedback for one firm's
    own round, for the student's Round Results screen.

    Why this exists: price is far and away the biggest lever in this game --
    simulation put a $15 pricing error at roughly a $12M swing over 10
    rounds -- but the willingness-to-pay ceilings are hidden, so the penalty
    for overpricing arrives as a cliff with no warning and no explanation. A
    team could see "you sold 3,955 units" and have no idea WHY. This turns
    that into "you were priced above 71% of this segment's buyers", which is
    the actual lesson.

    Deliberately derived, not stored: priced_out_pct is recomputed from the
    firm's OWN submitted price/tier via constants.wtp_threshold_r, so it
    needs no new column and can never disagree with what the engine did.
    Returns [] when the firm has no decision/result for the round.

    Note this is feedback on a team's own decision, not a peek at the
    ceiling table itself, and never mentions any rival."""
    if decision is None or result is None:
        return []

    units_by_segment = result.units_sold_by_segment or {}
    rows = []
    for seg in SEGMENTS:
        # The Wealthy hard cutoff is an outright exclusion, not a ceiling --
        # mirror engine.py Step 4b rather than letting the curve speak for it.
        if seg == "Wealthy" and decision.price > WEALTHY_CEILING_PRICE:
            priced_out_pct = 100.0
        else:
            r = wtp_threshold_r(seg, decision.track, decision.price, wtp_multiplier)
            priced_out_pct = max(0.0, min(1.0, r)) * 100
        rows.append({
            "name": seg,
            "display_name": segment_label(seg),
            "units_sold": units_by_segment.get(seg, 0),
            "priced_out_pct": priced_out_pct,
            "reachable_pct": 100 - priced_out_pct,
        })
    return rows


# Per-segment accent + glyph for the Market Dashboard's Customer Segments
# cards, which were five identical grey boxes. Colours are drawn from the
# existing PIE_COLORS palette so the dashboard stays on one set of hues
# (Wealthy gets the gold, Low Income the muted slate, etc.). Purely
# presentational -- nothing here feeds the model.
# Keyed by the INTERNAL segment key, not the display label -- the keys are
# what the model and the database use (see constants.SEGMENT_DISPLAY_NAMES);
# the glyphs match what each segment is now CALLED.
SEGMENT_ACCENTS = {
    "Low Income":     {"color": "#7A8FA6", "icon": "\U0001FA99"},  # Budget Shoppers -- coin
    "NBA Fans":       {"color": "#B5651D", "icon": "\U0001F3B5"},  # Music Enthusiasts -- musical note
    "Athletes":       {"color": "#8FBF8F", "icon": "\U0001F4AA"},  # Fitness/Active -- flexed arm
    "Wealthy":        {"color": "#C9A227", "icon": "\U0001F451"},  # crown
    "Casual/Fashion": {"color": "#A85C7A", "icon": "\U0001F576"},  # Style-Conscious -- sunglasses
}
SEGMENT_ACCENT_FALLBACK = {"color": "#4A5A5E", "icon": "\U0001F3A7"}

# "What they care about" -- the QUALITATIVE translation of the locked
# per-segment constants, for the Customer Segments cards. Static and
# universal: these describe who a segment IS, never what happened in a
# round, so the cards render them with no round caption, exactly like the
# segment's name and icon.
#
# Bucketed from the live constants, NOT from master-variable-table.md's
# Section 12 verbatim -- that section still names a "Price Elasticity
# Coefficient" which no longer exists in code (the Sept 2026 buyer-model
# redesign replaced ELASTICITY_COEFFICIENT entirely with WTP_CEILING_CENTER;
# see the note above that constant). The tiers below were checked against
# what the model actually uses today:
#   price sensitivity <- WTP_CEILING_CENTER   (lower ceilings = more sensitive)
#   quality focus     <- QUALITY_WEIGHT_ENDPOINTS range (Q1 -> Q10 steepness)
#   brand pull        <- CELEBRITY_MULTIPLIER
# The coefficients themselves stay hidden -- competitive intel the sim
# deliberately withholds (see COMPETITIVE_INTEL_HIDDEN_FIELDS). Only the
# 1-3 tier and its label are ever sent to a browser.
#
# Keyed by INTERNAL segment key, same as SEGMENT_ACCENTS above.
SEGMENT_TRAIT_LABELS = {3: "High", 2: "Medium", 1: "Low"}
SEGMENT_TRAIT_DOTS = 3

SEGMENT_TRAITS = {
    "Low Income":     {"price_sensitivity": 3, "quality_focus": 1, "brand_pull": 1},
    "NBA Fans":       {"price_sensitivity": 1, "quality_focus": 2, "brand_pull": 3},
    "Athletes":       {"price_sensitivity": 2, "quality_focus": 3, "brand_pull": 1},
    "Wealthy":        {"price_sensitivity": 1, "quality_focus": 2, "brand_pull": 2},
    "Casual/Fashion": {"price_sensitivity": 2, "quality_focus": 1, "brand_pull": 1},
}

# Row order and display names, kept here so the template doesn't hardcode
# them and every card renders the three rows in the same order.
SEGMENT_TRAIT_ROWS = (
    ("price_sensitivity", "Price sensitivity"),
    ("quality_focus", "Quality focus"),
    ("brand_pull", "Brand pull"),
)


def segment_traits(segment: str):
    """[(row_label, level_int, level_word), ...] for one segment's "What they
    care about" rows, or [] for an unknown segment (same "render nothing
    rather than raise" posture the accent fallback takes -- a missing segment
    must never 500 a dashboard mid-class)."""
    traits = SEGMENT_TRAITS.get(segment)
    if not traits:
        return []
    return [
        (label, traits[key], SEGMENT_TRAIT_LABELS[traits[key]])
        for key, label in SEGMENT_TRAIT_ROWS
    ]

# One colour per product tier, so scanning the Leading Tier row shows the
# tier mix at a glance. Entry/Mid/Premium read as slate -> sage green -> gold (blue to green to
# yellow, a natural ladder; Mid was the teal that is also the UI's accent, 2026-12-06),
# i.e. the same "steps up" ordering the tiers themselves have.
TIER_ACCENTS = {"Entry": "#7A8FA6", "Mid": "#8FBF8F", "Premium": "#C9A227"}

# What a tier IS, shown under its name on the tier cards (Robert's wording,
# 2026-12-05). Deliberately about what goes into the product -- it explains
# why each costs more to make -- and never about a use, style or audience:
# product flavour ("earbuds", "noise-cancelling") would steer students
# toward customer groups the willingness-to-pay model doesn't match.
TIER_DESCRIPTIONS = {
    "Entry": "Budget parts and build",
    "Mid": "Average parts and build",
    "Premium": "Premium parts and build",
}


def affordability_curve(step=5, low=20, high=280):
    """{tier: [[price, pct_of_all_buyers_who_could_afford_you], ...]} across a
    coarse price grid, for the Firm Dashboard's live "who can afford this
    price?" readout while a team types.

    Aggregate on purpose. Per-SEGMENT reach is the genuinely strategic
    secret (which segment pays what); this only answers "roughly how much of
    the whole market is within reach at this price on this tier", which is
    the lesson the sim exists to teach. Computed here rather than
    reimplementing wtp_threshold_r in JavaScript, so the browser never
    receives WTP_CEILING_CENTER itself -- but note the curve's SHAPE is
    inherently discoverable from the readout, which is the point of the
    feature and a deliberate trade against the docs' "ceilings stay secret"
    line. Flagged to the user.

    Mirrors engine.py Step 4b, including the Wealthy hard cutoff, so the
    number a team sees can't disagree with what the round actually does."""
    total_buyers = sum(SEGMENT_BUYER_COUNT.values())
    curve = {}
    for tier in TRACKS:
        points = []
        for price in range(low, high + 1, step):
            reachable = 0.0
            for seg in SEGMENTS:
                if seg == "Wealthy" and price > WEALTHY_CEILING_PRICE:
                    continue  # excluded outright, not a ceiling -- see engine Step 4b
                r = wtp_threshold_r(seg, tier, float(price))
                reachable += SEGMENT_BUYER_COUNT[seg] * (1 - max(0.0, min(1.0, r)))
            points.append([price, round(reachable / total_buyers * 100, 1)])
        curve[tier] = points
    return curve


def standings_with_rank_delta(world):
    """cumulative_standings() plus `rank` and `rank_delta` -- how many places
    each firm has moved since the END of the previous round. Positive means
    climbed. None when there's no previous round to compare against.

    Rank movement is the most motivating number on any leaderboard and the
    app showed none; this is what the projector view leads with."""
    rows = cumulative_standings(world)
    latest = latest_processed_round(world)
    for i, row in enumerate(rows, start=1):
        row["rank"] = i

    if not rows or latest is None or latest < 2:
        for row in rows:
            row["rank_delta"] = None
            row["prior_profit"] = None
        return rows

    prior_totals = (
        db.session.query(
            RoundResult.firm_id,
            db.func.sum(RoundResult.profit).label("cum_profit"),
        )
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number <= latest - 1)
        .group_by(RoundResult.firm_id)
        .all()
    )
    # Same ordering rule cumulative_standings uses, so a delta of 0 really
    # means "didn't move" rather than "sorted differently".
    firms_by_id = {f.id: f for f in Firm.query.filter_by(world_id=world.id).all()}
    prior_sorted = sorted(
        (r for r in prior_totals if firms_by_id.get(r.firm_id) and firms_by_id[r.firm_id].is_registered),
        key=lambda r: (-(r.cum_profit or 0), firms_by_id[r.firm_id].slot_number),
    )
    prior_rank = {r.firm_id: i for i, r in enumerate(prior_sorted, start=1)}
    prior_profit = {r.firm_id: float(r.cum_profit or 0) for r in prior_sorted}

    for row in rows:
        was = prior_rank.get(row["firm"].id)
        row["rank_delta"] = (was - row["rank"]) if was else None
        # Where this firm's total stood before the round: the board animates
        # from it (rows start in last round's order, bars and figures grow
        # from these numbers) -- the Kahoot-style move. None = no history.
        row["prior_profit"] = prior_profit.get(row["firm"].id) if was else None
    return rows


def latest_processed_round(world):
    """The highest round_number with at least one RoundResult in this
    world, or None if no round has been processed yet."""
    return (
        db.session.query(db.func.max(RoundResult.round_number))
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id)
        .scalar()
    )


def latest_round_results(world):
    """Returns (results, round_shown) for the most recently processed
    round. round_shown is None (results []) if none processed yet."""
    round_shown = latest_processed_round(world)
    if round_shown is None:
        return [], None
    results = (
        RoundResult.query
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number == round_shown)
        .all()
    )
    return results, round_shown


def cumulative_standings(world):
    """Returns a list of dicts, one per REGISTERED firm that has played at
    least one round, sorted by cumulative profit descending (ties broken
    by slot_number). Each dict: firm, latest_price, latest_track (the tier
    that price was for -- a price means little without it), cum_units, cum_revenue,
    cum_profit, bar_pct (0-100, this firm's |cum_profit| as a percentage of
    the largest |cum_profit| across all firms -- for the Market Dashboard's
    animated standings bar chart; 0 for every firm if the whole field is at
    exactly $0). Empty list if no round has been processed yet."""
    latest_round = latest_processed_round(world)
    if latest_round is None:
        return []

    cumulative_rows = (
        db.session.query(
            RoundResult.firm_id,
            db.func.sum(RoundResult.units_sold_total).label("cum_units"),
            db.func.sum(RoundResult.revenue).label("cum_revenue"),
            db.func.sum(RoundResult.profit).label("cum_profit"),
        )
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id)
        .group_by(RoundResult.firm_id)
        .all()
    )
    cumulative_by_firm = {row.firm_id: row for row in cumulative_rows}

    # "Latest price" is that firm's most recent submitted/auto decision,
    # not necessarily from the same round for every firm (a firm could be
    # bankrupt and frozen while others keep playing) -- so it's looked up
    # per-firm as "their own most recent decision," not "the world's
    # current round's decision."
    latest_decision_by_firm = {}
    for firm_id in cumulative_by_firm:
        d = (
            RoundDecision.query.filter_by(firm_id=firm_id)
            .order_by(RoundDecision.round_number.desc())
            .first()
        )
        if d:
            latest_decision_by_firm[firm_id] = d

    firms_by_id = {f.id: f for f in Firm.query.filter_by(world_id=world.id).all()}

    rows = []
    for firm_id, c in cumulative_by_firm.items():
        firm = firms_by_id.get(firm_id)
        if firm is None or not firm.is_registered:
            continue
        d = latest_decision_by_firm.get(firm_id)
        rows.append({
            "firm": firm,
            "latest_price": d.price if d else None,
            "latest_track": d.track if d else None,
            "cum_units": c.cum_units or 0,
            "cum_revenue": c.cum_revenue or 0,
            "cum_profit": c.cum_profit or 0,
        })

    rows.sort(key=lambda row: (-row["cum_profit"], row["firm"].slot_number))

    max_abs_profit = max((abs(row["cum_profit"]) for row in rows), default=0)
    for row in rows:
        row["bar_pct"] = (abs(row["cum_profit"]) / max_abs_profit * 100) if max_abs_profit > 0 else 0

    return rows


def round_totals(world, round_number):
    """Returns a list of dicts, one per registered firm with a RoundResult
    for this specific round, sorted by THAT round's profit descending.
    Each dict: firm, price, track, units, revenue, profit."""
    results = (
        RoundResult.query
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number == round_number)
        .all()
    )
    decisions_by_firm = {
        d.firm_id: d
        for d in RoundDecision.query.join(Firm)
        .filter(Firm.world_id == world.id, RoundDecision.round_number == round_number)
    }

    rows = []
    for r in results:
        if not r.firm.is_registered:
            continue
        d = decisions_by_firm.get(r.firm_id)
        rows.append({
            "firm": r.firm,
            "price": d.price if d else None,
            "track": d.track if d else None,
            "units": r.units_sold_total,
            "revenue": r.revenue,
            "profit": r.profit,
        })

    rows.sort(key=lambda row: (-row["profit"], row["firm"].slot_number))
    return rows


def market_shares_for_round(world, round_number):
    """Returns a list of dicts (firm, units, share_pct) for firms with a
    result in this round, share_pct out of the round's total units sold
    across all (registered) firms. All-zero (nobody sold anything) yields
    0% for everyone rather than dividing by zero."""
    results = (
        RoundResult.query
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number == round_number)
        .all()
    )
    registered = [r for r in results if r.firm.is_registered]
    total_units = sum(r.units_sold_total for r in registered)

    rows = []
    for r in registered:
        share_pct = (r.units_sold_total / total_units * 100) if total_units > 0 else 0
        rows.append({"firm": r.firm, "units": r.units_sold_total, "share_pct": share_pct})

    rows.sort(key=lambda row: (-row["share_pct"], row["firm"].slot_number))
    return rows


def build_pie_gradient(shares):
    """Takes [{"share_pct": float, ...}] (as produced by
    market_shares_for_round) and returns a CSS conic-gradient() string,
    cycling PIE_COLORS if there are more firms than colors. Returns a flat
    neutral gradient if every share is 0 (nobody sold anything)."""
    total_pct = sum(row["share_pct"] for row in shares)
    if not shares or total_pct <= 0:
        return "conic-gradient(#4A5A5E 0% 100%)"  # --panel-alt -- was a light-theme grey, unreadable on the dark theme

    stops = []
    cursor = 0.0
    for i, row in enumerate(shares):
        color = PIE_COLORS[i % len(PIE_COLORS)]
        start = cursor
        cursor += row["share_pct"]
        stops.append(f"{color} {start:.4f}% {cursor:.4f}%")
    return "conic-gradient(" + ", ".join(stops) + ")"


def pie_slices(shares):
    """Takes the same [{"firm":.., "share_pct":..}, ...] as
    build_pie_gradient/market_shares_for_round and returns one dict per
    slice with everything the template needs to draw an on-chart
    percentage label directly on top of the pie (not just in the separate
    legend list) -- color/text_color (paired for contrast, see
    PIE_TEXT_COLORS), and mid_deg: the angle, in degrees clockwise from 12
    o'clock, at this slice's midpoint. A label is positioned at that angle
    with a single CSS transform -- rotate(mid_deg) translate(0, -R)
    rotate(-mid_deg) -- rotate to the angle, push outward along it, rotate
    back so the text itself stays upright; no trig needed in the template.
    Skips slices under min_pct (default 4%) entirely -- a label crammed
    into a sliver a few px wide is illegible clutter, not information; that
    firm is still fully represented in the external legend list."""
    slices = []
    cursor = 0.0
    for i, row in enumerate(shares):
        start = cursor
        cursor += row["share_pct"]
        if row["share_pct"] >= 4:
            slices.append({
                "firm": row.get("firm"),
                "share_pct": row["share_pct"],
                "color": PIE_COLORS[i % len(PIE_COLORS)],
                "text_color": PIE_TEXT_COLORS[i % len(PIE_TEXT_COLORS)],
                "mid_deg": (start + row["share_pct"] / 2) / 100 * 360,
            })
    return slices


def segment_profiles():
    """The static, round-independent part of each Customer Segments card --
    who the segment is (name, "What they care about" dots, relative size) --
    for the Firm Dashboard, which shows it before any round has been played.
    No DB access: none of this depends on a world or a round."""
    total_buyers = sum(SEGMENT_BUYER_COUNT.values())
    return [
        {
            "name": seg,
            "display_name": segment_label(seg),
            "traits": segment_traits(seg),
            "relative_size_pct": SEGMENT_BUYER_COUNT[seg] / total_buyers * 100,
        }
        for seg in SEGMENTS
    ]


def segment_overview(world, round_number):
    """Returns a list of dicts, one per SEGMENTS entry (in SEGMENTS order):
    name, relative_size_pct (static -- a segment's fixed share of the total
    buyer pool, unrelated to any round), units_sold_this_round (summed
    across all firms), leading_track (whichever of Budget/Standard/Premium
    captured the most units in that segment this round, or None if the
    segment had zero sales this round), avg_consumer_surplus and
    unsold_buyers_pct (from the willingness-to-pay sweep -- see
    consumer_surplus_by_segment; merged in here so the Market Dashboard's
    existing Customer Segments card can show it without a second query at
    each call site -- None/0 if that round's segment stats aren't
    available for any reason)."""
    total_buyers = sum(SEGMENT_BUYER_COUNT.values())
    surplus_by_name = {row["name"]: row for row in consumer_surplus_by_segment(world, round_number)}

    overview = []
    if round_number is None:
        for seg in SEGMENTS:
            overview.append({
                "name": seg,
                "display_name": segment_label(seg),
                "traits": segment_traits(seg),
                "relative_size_pct": SEGMENT_BUYER_COUNT[seg] / total_buyers * 100,
                "units_sold_this_round": 0,
                "leading_track": None,
                "avg_consumer_surplus": None,
                "unsold_buyers_pct": 0,
            })
        return overview

    results = (
        RoundResult.query
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number == round_number)
        .all()
    )
    decisions_by_firm = {
        d.firm_id: d
        for d in RoundDecision.query.join(Firm)
        .filter(Firm.world_id == world.id, RoundDecision.round_number == round_number)
    }

    for seg in SEGMENTS:
        units_by_track = {t: 0.0 for t in TRACKS}
        total_units = 0.0
        for r in results:
            if not r.firm.is_registered:
                continue
            seg_units = (r.units_sold_by_segment or {}).get(seg, 0)
            total_units += seg_units
            d = decisions_by_firm.get(r.firm_id)
            if d and d.track in units_by_track:
                units_by_track[d.track] += seg_units

        leading_track = None
        best = max(units_by_track.values()) if units_by_track else 0
        if best > 0:
            for track in TRACKS:  # deterministic tie-break order
                if units_by_track[track] == best:
                    leading_track = track
                    break

        surplus_row = surplus_by_name.get(seg)
        overview.append({
            "name": seg,
            "display_name": segment_label(seg),
            "traits": segment_traits(seg),
            "relative_size_pct": SEGMENT_BUYER_COUNT[seg] / total_buyers * 100,
            "units_sold_this_round": total_units,
            "leading_track": leading_track,
            "avg_consumer_surplus": surplus_row["avg_consumer_surplus"] if surplus_row else None,
            "unsold_buyers_pct": surplus_row["unsold_buyers_pct"] if surplus_row else 0,
        })

    return overview


def consumer_surplus_by_segment(world, round_number):
    """Returns a list of dicts (in SEGMENTS order), one per segment, for the
    Teacher Dashboard's Average Consumer Surplus by Segment card: name,
    avg_consumer_surplus (None if nobody in that segment could afford
    anyone that round -- see engine.SegmentDemandStats), unsold_buyers
    (fractional headcount), unsold_buyers_pct. Returns [] (same "nothing to
    show yet" convention as build_scouting_report) if round_number is None
    or that round simply hasn't been processed/persisted yet -- the caller
    doesn't need to check latest_processed_round() separately."""
    if round_number is None:
        return []

    rows_by_segment = {
        row.segment: row
        for row in SegmentRoundResult.query.filter_by(world_id=world.id, round_number=round_number)
    }
    if not rows_by_segment:
        return []

    return [
        {
            "name": seg,
            "display_name": segment_label(seg),
            "avg_consumer_surplus": rows_by_segment[seg].avg_consumer_surplus if seg in rows_by_segment else None,
            "unsold_buyers": rows_by_segment[seg].unsold_buyers if seg in rows_by_segment else 0,
            "unsold_buyers_pct": rows_by_segment[seg].unsold_buyers_pct if seg in rows_by_segment else 0,
        }
        for seg in SEGMENTS
    ]


def competitive_intel_rows(world, round_number):
    """Returns a list of dicts, one per registered firm with a result in
    this round -- ONLY the fields the locked spec says are visible:
    team_name, price, track, quality_level, ad_spend, units_sold,
    market_share_pct, carrying_debt (bool). Plant capacity, cash balance,
    and R&D spend are never included in this dict at all -- deliberately,
    not just left out of a template."""
    shares = market_shares_for_round(world, round_number)
    share_by_firm = {row["firm"].id: row["share_pct"] for row in shares}

    results = (
        RoundResult.query
        .join(Firm, Firm.id == RoundResult.firm_id)
        .filter(Firm.world_id == world.id, RoundResult.round_number == round_number)
        .all()
    )
    decisions_by_firm = {
        d.firm_id: d
        for d in RoundDecision.query.join(Firm)
        .filter(Firm.world_id == world.id, RoundDecision.round_number == round_number)
    }

    rows = []
    for r in results:
        if not r.firm.is_registered:
            continue
        d = decisions_by_firm.get(r.firm_id)
        rows.append({
            "team_name": r.firm.team_name,
            "price": d.price if d else None,
            "track": d.track if d else None,
            "quality_level": r.quality_level,
            "ad_spend": d.ad_spend if d else None,
            "units_sold": r.units_sold_total,
            "market_share_pct": share_by_firm.get(r.firm_id, 0),
            "carrying_debt": r.loan_outstanding_after > 0,
        })

    rows.sort(key=lambda row: -row["market_share_pct"])
    return rows


def price_history_chart(world, highlight_firm_id=None, width=720, height=340):
    """Geometry for the Competitive Intelligence Report's price line chart:
    one line per firm, price over rounds, each stretch coloured by the TIER
    the firm sold -- so a firm on Mid for three rounds that drops to Entry
    shows a Mid-coloured line through round 3 that turns Entry-coloured
    into round 4. A price is only readable next to its tier; this shows
    both, and every switch, at a glance.

    Computed here rather than in the template so the maths is testable and
    the template just draws. Returns None before any round is processed.

    Visibility: only each firm's price and tier per PROCESSED round -- the
    same facts the Market Dashboard's Round Totals table already shows every
    firm. Nothing from a round still being collected, so a submission can't
    leak before the round is scored.

    A segment from round r to r+1 takes round r+1's tier colour (the tier
    the line is heading into). A missing round (bankrupt, frozen) breaks
    the line rather than drawing a bridge through a round nobody played.
    `highlight_firm_id` draws the viewing team's own line heavier."""
    latest = latest_processed_round(world)
    if latest is None:
        return None
    rounds = max(world.rounds or ROUNDS_PER_WORLD, 2)

    rows = (
        db.session.query(RoundDecision, Firm)
        .join(Firm, Firm.id == RoundDecision.firm_id)
        .join(RoundResult, db.and_(
            RoundResult.firm_id == RoundDecision.firm_id,
            RoundResult.round_number == RoundDecision.round_number,
        ))
        .filter(Firm.world_id == world.id)
        .order_by(Firm.slot_number, RoundDecision.round_number)
        .all()
    )
    series_by_firm = {}
    for decision, firm in rows:
        if not firm.is_registered:
            continue
        s = series_by_firm.setdefault(firm.id, {"firm": firm, "points": []})
        s["points"].append({"round": decision.round_number, "price": decision.price, "track": decision.track})
    if not series_by_firm:
        return None

    left, right, top, bottom = 58, 150, 16, 40
    plot_w, plot_h = width - left - right, height - top - bottom

    # Round the axis up to a clean step so tick labels are whole dollars.
    max_price = max(p["price"] for s in series_by_firm.values() for p in s["points"])
    step = max(10, math.ceil(max_price * 1.1 / 4 / 10) * 10)
    y_max = step * 4

    def x_at(round_number):
        return left + (round_number - 1) / (rounds - 1) * plot_w

    def y_at(price):
        return top + plot_h - (max(0.0, price) / y_max) * plot_h

    def colour(track):
        return TIER_ACCENTS.get(track, "#9AA5A8")

    series = []
    for firm_id, s in series_by_firm.items():
        mine = firm_id == highlight_firm_id
        pts = s["points"]
        segments = [
            {"x1": x_at(a["round"]), "y1": y_at(a["price"]), "x2": x_at(b["round"]), "y2": y_at(b["price"]),
             "color": colour(b["track"])}
            for a, b in zip(pts, pts[1:]) if b["round"] == a["round"] + 1
        ]
        markers = [
            {"x": x_at(p["round"]), "y": y_at(p["price"]), "color": colour(p["track"]),
             "title": f"{s['firm'].team_name} -- Round {p['round']}: ${p['price']:,.2f} ({p['track']})"}
            for p in pts
        ]
        series.append({
            "name": s["firm"].team_name, "mine": mine, "segments": segments, "markers": markers,
            "label_x": markers[-1]["x"] + 10, "label_y": markers[-1]["y"],
        })

    # Name labels sit at each line's last point; spread any that would
    # overlap so every firm stays identifiable when prices are close.
    min_gap = 14
    ordered = sorted(series, key=lambda s: s["label_y"])
    for prev, cur in zip(ordered, ordered[1:]):
        if abs(cur["label_x"] - prev["label_x"]) < 1 and cur["label_y"] - prev["label_y"] < min_gap:
            cur["label_y"] = prev["label_y"] + min_gap
    # Own line drawn last so it sits on top of the others.
    series.sort(key=lambda s: s["mine"])

    return {
        "width": width, "height": height,
        "plot": {"left": left, "right": left + plot_w, "top": top, "bottom": top + plot_h},
        "y_ticks": [{"y": y_at(step * i), "label": f"${step * i:,}"} for i in range(5)],
        "x_ticks": [{"x": x_at(r), "label": str(r)} for r in range(1, rounds + 1)],
        "series": series,
        "legend": [{"track": t, "color": colour(t)} for t in TRACKS],
        "latest_round": latest,
    }


def demand_curve_data(world):
    """What the Competitive Intelligence Report's demand-curve chart draws.

    One point per (price charged, units bought) from every registered firm in
    every PROCESSED round so far, with the units split by customer segment.
    The browser turns them into "units bought at this price or higher" (the
    bold aggregate curve, all tiers pooled, plus one curve per segment) and
    smooths it. Rounds are pooled, not shown one by one.

    Built from sales that really happened, never from the buyers'
    willingness-to-pay constants, which stay hidden
    (COMPETITIVE_INTEL_HIDDEN_FIELDS). Points carry no firm name or round,
    and firms that charged the same price are merged, so the chart adds no
    per-company fact beyond the price and units the report's table already
    shows. Only processed rounds: nothing from a round still being collected.
    Returns None before any round is processed."""
    latest = latest_processed_round(world)
    if latest is None:
        return None
    rows = (
        db.session.query(RoundDecision.price, RoundResult.units_sold_by_segment)
        .join(Firm, Firm.id == RoundDecision.firm_id)
        .join(RoundResult, db.and_(
            RoundResult.firm_id == RoundDecision.firm_id,
            RoundResult.round_number == RoundDecision.round_number,
        ))
        .filter(Firm.world_id == world.id, Firm.password_hash.isnot(None))
        .all()
    )
    merged = {}
    for price, by_segment in rows:
        if price is None or not by_segment:
            continue
        slot = merged.setdefault(round(price, 2), {seg: 0.0 for seg in SEGMENTS})
        for seg in SEGMENTS:
            slot[seg] += float(by_segment.get(seg, 0) or 0)
    if not merged:
        return None
    return {
        "latest_round": latest,
        "segments": [
            {"key": seg, "label": segment_label(seg),
             "color": SEGMENT_ACCENTS.get(seg, SEGMENT_ACCENT_FALLBACK)["color"]}
            for seg in SEGMENTS
        ],
        # [price, [units per segment, in the order above]] -- cheapest first.
        "points": [[price, [round(u[seg], 1) for seg in SEGMENTS]] for price, u in sorted(merged.items())],
    }


# --------------------------------------------------------------------------- #
# Mall scene: storefronts and proportional foot traffic
# --------------------------------------------------------------------------- #

# The storefront walk-in (Robert, 2026-12-05; from the storefront handoff,
# Graphic Tiles and Images/.../v2/storefront-handoff/HANDOFF.md). People are
# drawn by static/js/storefront.js; the counts, winners and timing are all
# decided here so the page only draws what the server says happened.
MALL_SHOPPER_SCALE = 11    # the top seller gets 2 x this, in pairs
MALL_MAX_SHOPPERS = 2 * MALL_SHOPPER_SCALE   # 22 figures at the busiest store
MALL_SHOPPER_TYPES = 2     # img/storefront/walker-1.png, walker-2.png


def mall_scene(world, round_number=None):
    """One entry per firm for the mall: its bay, its badge, and how many
    shopper figures walk in.

    Figure count is RELATIVE, not a unit count. It is scaled against the
    best-selling firm of the round, so the leader always shows the full
    crowd and everyone else reads as a fraction of it. Scaling against a
    fixed units-per-figure instead would make a whole class look identical
    in a slow round and identically mobbed in a fast one -- the comparison
    between firms is the thing this has to show.

    A firm that sold anything gets at least one figure, so "sold a little"
    and "sold nothing" stay visibly different: an empty shopfront means zero
    sales, and it should be unmistakable.
    """
    if round_number is None:
        round_number = latest_processed_round(world)

    # Only companies that exist: an unclaimed slot is an empty seat, not a
    # shop, and the standings beside the mall leave it out too.
    firms = [
        f for f in Firm.query.filter_by(world_id=world.id).order_by(Firm.slot_number).all()
        if f.is_registered
    ]
    results = {}
    if round_number:
        for r in (
            RoundResult.query.join(Firm)
            .filter(Firm.world_id == world.id, RoundResult.round_number == round_number)
            .all()
        ):
            results[r.firm_id] = r.units_sold_total or 0.0

    best = max(results.values(), default=0.0)
    scene = []
    for index, firm in enumerate(firms):
        sold = results.get(firm.id, 0.0)
        if not sold or best <= 0:
            shoppers = 0
        else:
            # pairs, so the side-to-side approach stays balanced; the handoff's scale
            shoppers = 2 * max(1, round(MALL_SHOPPER_SCALE * sold / best))
        scene.append({
            "firm": firm,
            "badge": firm.badge,
            "units_sold": sold,
            "shoppers": shoppers,
            # The round's top seller(s): their sign lights amber once the
            # traffic is done. Ties light every joint winner; a round where
            # nobody sold lights none.
            "winner": bool(sold) and best > 0 and sold == best,
            # A different walker per FIGURE, not per bay, offset by bay index
            # so neighbouring shops don't march in step (the handoff's rule).
            "shopper_types": [
                ((i + i // 3 + index) % MALL_SHOPPER_TYPES) + 1 for i in range(shoppers)
            ],
        })
    return scene


def mall_bay_width_css(bay_count):
    """CSS width for one mall bay, sized so the whole row fills the board.

    A fixed width cannot work for both class sizes: set it for ten firms and
    a six-firm mall is a small strip in the middle of the wall; set it for
    six and ten firms overflow. So the bay is a share of the viewport
    divided by however many bays there are -- a four-firm mall gets big
    buildings, a ten-firm mall gets smaller ones, and both span the board.

    This is the projector view, which is the one place in the app that sizes
    in vw on purpose (see present.html and the CLAUDE.md note on per-view
    sizing) -- it is read from across a room, not at desk distance. The
    upper bound stops a two-firm mall rendering as two enormous shopfronts.
    """
    per_row = mall_per_row(bay_count)
    rows = -(-max(1, bay_count or 1) // per_row)
    # Storefronts are portrait (941 x 1382), so the row count decides the
    # height cap: the scene's rows must fit in ~72% of the screen together,
    # leaving the board's title and the caption on screen.
    return f"min({round(94 / per_row, 2)}vw, {round(0.681 * 72 / rows, 1)}vh, 420px)"


def mall_per_row(bay_count):
    """Shops per row: up to five in one row, six or more in two even rows
    (the storefronts are tall, so a single row of up to five fits the board).
    present.html batches the bays by this, so a row never comes out 4 + 1."""
    count = max(1, bay_count or 1)
    return count if count <= 5 else -(-count // 2)


ROW_STAGGER_MS = 220            # must match the per-row delay in present.html
ROW_REVEAL_SECONDS = 0.6
# How long 1st place sits on the scoreboard before the finale takes over.
# Was 2.0: the winner (revealed last) was on screen for barely a moment.
STANDINGS_READ_SECONDS = 3.0

# --- The walk-in's clock --------------------------------------------------
# One source for the scene's timing, read by present.html (the mall_timing
# template global) and handed to static/js/storefront.js. The scene's length
# is derived from the LAST possible arrival -- ten shops, the top seller's
# full crowd, the slowest pace -- so nobody is ever cut off mid-walk (the
# final round used to fold while shoppers were still outside).
MALL_STORE_LAG = 0.06           # s each shop starts after the one before
MALL_ARRIVAL_SPREAD = 3.2       # s over which the top seller's crowd sets off
MALL_WALK_SECONDS = 2.3         # quickest walk to the door
MALL_WALK_SPREAD = 0.12         # each of three paces adds this
MALL_WINNER_SECONDS = 1.0       # the winning sign lights up
MALL_FADE_AT = 0.9              # share of the scene before it folds away; must
                                # match the 90% step in @keyframes mall-stage
MALL_LAST_ARRIVAL = round(MALL_STORE_LAG * 9 + MALL_ARRIVAL_SPREAD
                          + MALL_WALK_SECONDS + 2 * MALL_WALK_SPREAD, 2)
MALL_HOLD_SECONDS = 0.9           # the lit winner stays on screen this long before the
                                # fold (0.4 until Robert asked for half a second more, 2026-12-06)
# everyone is in, the winner lights, a beat to read it -- then the fold starts
MALL_INTRO_SECONDS = round((MALL_LAST_ARRIVAL + MALL_WINNER_SECONDS + MALL_HOLD_SECONDS) / MALL_FADE_AT, 1)
MALL_TIMING = {
    "lag": MALL_STORE_LAG, "spread": MALL_ARRIVAL_SPREAD, "walk": MALL_WALK_SECONDS,
    "pace": MALL_WALK_SPREAD, "winner_at": MALL_LAST_ARRIVAL,
    "winner": MALL_WINNER_SECONDS, "intro": MALL_INTRO_SECONDS,
}


def finale_delay_seconds(standings_count, mall_intro):
    """When the end-game skyline should take the board, in seconds.

    Derived from the sequence in front of it rather than guessed: the mall
    interstitial (if it plays), then the staggered standings reveal, then a
    beat. Hard-coding one number would drift out of step the moment a class
    had a different number of firms -- an eight-firm reveal runs almost half
    a second longer than a four-firm one.

    This used to land at 13.3s and read as "the finale never happens": for
    thirteen seconds nothing moved and nothing signalled that anything was
    coming, so people stopped watching before it fired. The final round now
    runs a shorter mall and a two-second beat instead of a four-second one.
    """
    # the standings start rising as the mall folds away, not after it
    intro = MALL_INTRO_SECONDS * MALL_FADE_AT if mall_intro else 0.0
    reveal = (max(0, standings_count - 1) * ROW_STAGGER_MS) / 1000.0
    return round(intro + reveal + ROW_REVEAL_SECONDS + STANDINGS_READ_SECONDS, 2)
