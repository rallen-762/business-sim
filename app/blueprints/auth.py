"""
Login / registration routes.

Edge cases considered:
 1. Unknown game code -> friendly re-prompt, not a 404 (students mistype).
 2. A slot that's already claimed must not be re-registerable -- registering
    redirects to the password-login route instead if is_registered is True.
 3. Students never choose a slot (two picking "Firm 1" at once bounced one of
    them, 2026-12-15). The server gives the next open slot when the form is
    submitted: the World row is locked so sign-ups in one class go one at a
    time, and the slot is claimed with an UPDATE that only matches a still-empty
    row. The number of slots is the teacher's cap; signing up never adds one.
    A double-click (same name and password again) just logs the team in.
 4. Team name collision within the same world is caught explicitly with a
    friendly message before hitting the DB constraint (better error than a
    raw IntegrityError page).
 5. Wrong password -> generic "wrong password" message, doesn't reveal
    whether the team name/slot exists differently than a right one would.
 6. Teacher password is a single global secret (env var), not per-world --
    confirmed as the simplest option for a single teacher running multiple
    class periods; there is no per-world teacher account.
"""

import hmac
import random
import string

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from app.auth import (
    current_firm, current_world, is_teacher, is_viewer, log_in_firm, log_in_teacher, log_out_firm, watch_code,
)
from app.avatars import AVATAR_CHOICES, BADGE_CHOICES, PRODUCT_CHOICES, available_badges
from app.constants import TEAM_NAME_MAX_CHARS
from app.extensions import db
from app.models import Firm, World

bp = Blueprint("auth", __name__)


@bp.app_context_processor
def _viewer_context():
    viewing = is_viewer()
    return {"viewing": viewing, "watch_code": watch_code,
            "current_team_name": current_firm().team_name if viewing else None}


def generate_game_code(length=6):
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(50):
        code = "".join(random.choices(alphabet, k=length))
        if not World.query.filter_by(game_code=code).first():
            return code
    raise RuntimeError("Could not generate a unique game code after 50 attempts")


@bp.route("/")
def index():
    if current_firm():
        return redirect(url_for("firm.dashboard"))
    if is_teacher():
        return redirect(url_for("teacher.dashboard"))
    return redirect(url_for("auth.game_code_entry"))


@bp.route("/login", methods=["GET", "POST"])
def game_code_entry():
    # Same already-logged-in check index() does -- without it, this page
    # (where the browser's address bar actually ends up after a "/" redirect)
    # kept re-prompting for a game code even with a perfectly valid session
    # underneath, if this was the URL revisited/bookmarked instead of "/".
    if current_firm():
        return redirect(url_for("firm.dashboard"))
    # Deliberately does NOT forward a TEACHER session on to the Teacher
    # Dashboard, even though index() does. This is a student-facing page,
    # and firm_login_required() redirects here whenever a student page is
    # hit without a firm session -- so forwarding teachers from here turned
    # "student's session went stale on a student page" into "student is now
    # looking at the Teacher Dashboard with teacher access" (reported bug:
    # clicking Market Dashboard after Round 1 Results logged them in as
    # teacher). A teacher who wants their dashboard still gets forwarded by
    # "/" (index) or can go to /teacher/ directly.
    if request.method == "POST":
        code = request.form.get("game_code", "").strip().upper()
        world = World.query.filter_by(game_code=code).first()
        if not world:
            flash("That game code wasn't found. Double-check with your teacher.")
            return render_template("login_gamecode.html")
        return redirect(url_for("auth.slot_list", world_id=world.id))
    return render_template("login_gamecode.html")


@bp.route("/login/<int:world_id>")
def slot_list(world_id):
    world = World.query.get_or_404(world_id)
    firms = Firm.query.filter_by(world_id=world.id).order_by(Firm.slot_number).all()
    return render_template("login_slots.html", world=world, firms=firms)


@bp.route("/login/<int:world_id>/<int:firm_id>", methods=["GET", "POST"])
def firm_login(world_id, firm_id):
    firm = Firm.query.filter_by(id=firm_id, world_id=world_id).first_or_404()
    if not firm.is_registered:
        return redirect(url_for("auth.register", world_id=world_id))

    if request.method == "POST":
        password = request.form.get("password", "")
        if firm.check_password(password):
            log_in_firm(firm)
            return redirect(url_for("firm.dashboard"))
        flash("Wrong password for that team.")

    return render_template("login_password.html", firm=firm)


GAME_FULL_MESSAGE = "This game is full. Tell your teacher."


def _open_slots(world_id):
    return (Firm.query.filter(Firm.world_id == world_id, Firm.password_hash.is_(None))
            .order_by(Firm.slot_number))


def _claim_open_slot(world_id, team_name, password, **icons):
    """Gives the team the lowest-numbered open slot, or returns None if there
    is none. The UPDATE only matches a row that is still empty, so a slot taken
    a moment earlier is skipped rather than overwritten."""
    password_hash = generate_password_hash(password)
    for firm in _open_slots(world_id).all():
        claimed = (Firm.query.filter(Firm.id == firm.id, Firm.password_hash.is_(None))
                   .update(dict(team_name=team_name, password_hash=password_hash, **icons),
                           synchronize_session=False))
        if claimed:
            db.session.commit()
            db.session.refresh(firm)
            return firm
    return None


@bp.route("/register/<int:world_id>", methods=["GET", "POST"])
# The old per-slot address still works (a page left open, a bookmark); the slot
# number in it is ignored.
@bp.route("/register/<int:world_id>/<int:firm_id>", methods=["GET", "POST"])
def register(world_id, firm_id=None):
    World.query.get_or_404(world_id)
    if request.method == "GET" and _open_slots(world_id).first() is None:
        flash(GAME_FULL_MESSAGE)
        return redirect(url_for("auth.slot_list", world_id=world_id))

    if request.method == "POST":
        team_name = request.form.get("team_name", "").strip()
        password = request.form.get("password", "")
        avatar = request.form.get("avatar", "")
        badge = request.form.get("badge", "")
        product_icon = request.form.get("product_icon", "")

        # One sign-up at a time per class (Postgres row lock, released at
        # commit), then re-read what is free: two teams registering at once both
        # loaded a picker showing the same badge as available.
        World.query.filter_by(id=world_id).with_for_update().first()
        existing = Firm.query.filter_by(world_id=world_id, team_name=team_name).first() if team_name else None
        if existing is not None and existing.check_password(password) and not existing.bot_profile:
            log_in_firm(existing)
            return redirect(url_for("firm.dashboard"))
        free_badges = available_badges(world_id)

        error = None
        if not team_name or not password:
            error = "Product name and password are both required."
        elif len(team_name) > TEAM_NAME_MAX_CHARS:
            error = f"Product name can be at most {TEAM_NAME_MAX_CHARS} characters."
        elif avatar not in AVATAR_CHOICES:
            error = "Please pick a factory."
        elif badge not in BADGE_CHOICES:
            error = "Please pick a brand logo."
        elif badge not in free_badges:
            error = "Another team just took that brand logo -- pick a different one."
        elif product_icon not in PRODUCT_CHOICES:
            error = "Please pick a product."
        elif existing is not None:
            error = "That team name is already taken in this class -- pick another."
        elif _open_slots(world_id).first() is None:
            error = GAME_FULL_MESSAGE

        if error:
            db.session.rollback()  # let the next sign-up through
            flash(error)
            return render_template("register.html", avatars=AVATAR_CHOICES,
                                   badges=available_badges(world_id), products=PRODUCT_CHOICES)

        # All three icons are the team's own choice (badge and product_icon
        # were each auto-assigned at random before their pickers existed) --
        # bots still get random ones, since nobody is there to pick for
        # them. See models.py edge case 17.
        firm = _claim_open_slot(world_id, team_name, password,
                                avatar=avatar, badge=badge, product_icon=product_icon)
        if firm is None:
            db.session.rollback()
            flash(GAME_FULL_MESSAGE)
            return redirect(url_for("auth.slot_list", world_id=world_id))
        log_in_firm(firm)
        return redirect(url_for("firm.dashboard"))

    return render_template("register.html", avatars=AVATAR_CHOICES,
                           badges=available_badges(world_id), products=PRODUCT_CHOICES)


@bp.route("/watch/<int:world_id>/<int:firm_id>", methods=["GET", "POST"])
def watch(world_id, firm_id):
    """Sign in as a viewer of a team, with the team's watch code."""
    firm = Firm.query.filter_by(id=firm_id, world_id=world_id).first_or_404()
    if not firm.is_registered or firm.bot_profile or firm.world.mode != "classroom":
        return redirect(url_for("auth.slot_list", world_id=world_id))

    if request.method == "POST":
        typed = "".join(ch for ch in request.form.get("code", "") if ch.isdigit())
        if hmac.compare_digest(typed, watch_code(firm)):
            log_in_firm(firm, viewer=True)
            return redirect(url_for("firm.dashboard"))
        flash("That watch code isn't right. Ask someone on the team to read it to you.")

    return render_template("watch.html", firm=firm)


@bp.route("/logout")
def logout():
    log_out_firm()
    return redirect(url_for("auth.game_code_entry"))


@bp.route("/teacher/login", methods=["GET", "POST"])
def teacher_login():
    if is_teacher():
        return redirect(url_for("teacher.dashboard"))

    # Local dev only (never true in production -- see IS_LOCAL_DEV in
    # create_app): skip the password gate rather than ask for it every time
    # this page is hit -- BUT never silently when a team is logged in on
    # this browser. log_in_teacher() calls session.clear(), so an auto-login
    # here destroys that student's session and hands the browser teacher
    # access. Every teacher_login_required view redirects here on a miss, so
    # one stray /teacher/* hit (another tab, a bookmark, the back button)
    # was enough to trigger it -- the reported "student clicked Market
    # Dashboard and got logged in as teacher" bug. Switching roles out from
    # under a logged-in team now takes a deliberate ?force=1, never a bare
    # GET. A real password POST below is deliberate by definition, so it is
    # never gated this way.
    if current_app.config["IS_LOCAL_DEV"] and request.method == "GET":
        if current_firm() is None or request.args.get("force") == "1":
            log_in_teacher()
            return redirect(url_for("teacher.dashboard"))
        return render_template("teacher_login.html", logged_in_firm=current_firm())

    if request.method == "POST":
        password = request.form.get("password", "")
        if password and password == current_app.config["TEACHER_PASSWORD"]:
            log_in_teacher()
            return redirect(url_for("teacher.dashboard"))
        flash("Wrong teacher password.")
    return render_template("teacher_login.html")
