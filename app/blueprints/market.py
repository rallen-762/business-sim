"""
Market Dashboard and Competitive Intelligence Report (firm-facing), scoped
to the logged-in firm's own World. See app/market_data.py for the shared
query/computation logic and app/blueprints/teacher.py for the teacher-
facing equivalents (same templates, different world lookup).
"""

from flask import Blueprint, render_template, request

from app.auth import current_firm, current_world, firm_login_required
from app.avatars import TIER_ICONS
from app.market_data import (
    PIE_COLORS,
    SEGMENT_ACCENTS,
    SEGMENT_ACCENT_FALLBACK,
    SEGMENT_TRAIT_DOTS,
    TIER_ACCENTS,
    build_pie_gradient,
    competitive_intel_rows,
    cumulative_standings,
    demand_curve_data,
    latest_processed_round,
    market_shares_for_round,
    pie_slices,
    price_history_chart,
    round_totals,
    segment_overview,
)

bp = Blueprint("market", __name__)


@bp.route("/market")
@firm_login_required
def dashboard():
    world = current_world()
    latest_round = latest_processed_round(world)

    standings = cumulative_standings(world)

    selected_round = request.args.get("round", type=int)
    if latest_round is not None:
        selected_round = max(1, min(selected_round or latest_round, latest_round))
    totals_for_round = round_totals(world, selected_round) if latest_round else []

    shares = market_shares_for_round(world, latest_round) if latest_round else []
    pie_gradient = build_pie_gradient(shares)

    segments = segment_overview(world, latest_round)

    return render_template(
        "market_dashboard.html", world=world, latest_round=latest_round,
        standings=standings,
        selected_round=selected_round, totals_for_round=totals_for_round,
        shares=shares, pie_gradient=pie_gradient, pie_colors=PIE_COLORS,
        pie_slices=pie_slices(shares), segments=segments, tier_icons=TIER_ICONS,
        segment_accents=SEGMENT_ACCENTS, segment_accent_fallback=SEGMENT_ACCENT_FALLBACK,
        trait_dots=SEGMENT_TRAIT_DOTS,
        tier_accents=TIER_ACCENTS,
        # This is the FIRM's own view -- see the nav block in the template.
        teacher_view=False,
        firm_name=current_firm().team_name if current_firm() else None,
        firm_id=current_firm().id if current_firm() else None,
    )


@bp.route("/market/intel")
@firm_login_required
def intel():
    world = current_world()
    latest_round = latest_processed_round(world)
    rows = competitive_intel_rows(world, latest_round) if latest_round else []
    firm = current_firm()
    return render_template(
        "competitive_intel.html", world=world, latest_round=latest_round, rows=rows,
        price_chart=price_history_chart(world, highlight_firm_id=firm.id if firm else None),
        demand_curve=demand_curve_data(world),
    )
