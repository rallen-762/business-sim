import os
from datetime import timedelta

import click
import sqlalchemy as sa
from flask import Flask, request

from app.extensions import db


def _normalized_database_url():
    """Some hosts (Render, Heroku) hand out the legacy 'postgres://' scheme,
    which SQLAlchemy's psycopg2 dialect rejects outright (it requires
    'postgresql://'). Flagging this here rather than letting it surface as a
    cryptic deploy-time crash -- this is a real infra constraint, not a
    style choice."""
    url = os.environ.get("DATABASE_URL", "sqlite:///dev.db")
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    # Name the driver explicitly. A bare "postgresql://" lets SQLAlchemy pick,
    # and in 2.1 it changed that pick from psycopg2 to psycopg (v3). Nothing in
    # this repo changed, but requirements.txt pins psycopg2-binary and does not
    # pin SQLAlchemy, so the next deploy resolved 2.1 and every deploy
    # died on "ModuleNotFoundError: No module named 'psycopg'" before the app
    # could even build an engine. Being explicit means no future default moves
    # this again; switching to psycopg3 is now a deliberate one-line change.
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = _normalized_database_url()
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    # Single global teacher password (not per-World) -- confirmed as the
    # simplest option for one teacher running several class periods.
    app.config["TEACHER_PASSWORD"] = os.environ.get("TEACHER_PASSWORD", "dev-teacher-change-me")
    # True only when running locally: production always injects a real DATABASE_URL
    # (see _normalized_database_url above), so this is never true in production
    # regardless of what TEACHER_PASSWORD happens to be set to. Used to skip
    # the teacher password gate entirely for local dev -- confirmed with the
    # user that repeatedly re-entering it while iterating locally was pure
    # friction with no one else on the machine to gate out.
    app.config["IS_LOCAL_DEV"] = "DATABASE_URL" not in os.environ
    # Flask's session cookie is non-permanent by default (no Expires/Max-Age
    # at all) -- some browsers, Chromebooks especially, treat that as safe
    # to drop when a tab is discarded/backgrounded for memory, which reads
    # to the user as "got logged out just from switching windows." Making
    # the session permanent with an explicit lifetime gives the cookie a
    # real expiry the browser is supposed to honor and keep around.
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
    # Set both explicitly rather than inheriting browser defaults. Lax still
    # sends the cookie on ordinary top-level navigation (which is all this
    # app does) while refusing it on cross-site POSTs. Secure is conditional:
    # Production always serves HTTPS, but local dev runs on plain http, where a
    # Secure cookie would simply never be sent and would look exactly like
    # "logged out on every page."
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SECURE"] = "DATABASE_URL" in os.environ

    if config_overrides:
        app.config.update(config_overrides)

    # In production (a real DATABASE_URL), refuse to start on the placeholder
    # secrets above. They are public in this repo, so a live site running on
    # them would let anyone forge a login cookie or guess the teacher password.
    # Failing loudly at startup beats running quietly and insecurely.
    if "DATABASE_URL" in os.environ and not app.config.get("TESTING"):
        missing = [name for name, default in (("SECRET_KEY", "dev-secret-change-me"),
                                              ("TEACHER_PASSWORD", "dev-teacher-change-me"))
                   if os.environ.get(name, default) == default]
        if missing:
            raise RuntimeError(
                "Set " + " and ".join(missing) + " in the host's environment settings "
                "(not the placeholder defaults) before running with a real DATABASE_URL.")

    # Postgres in production sits behind a serverless host and a database that
    # sleeps when idle (Neon): connections go stale between requests, so check
    # one before using it, and keep the pool small -- every serverless instance
    # holds its own.
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("postgresql"):
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {
            "pool_pre_ping": True, "pool_size": 2, "max_overflow": 2, "pool_recycle": 240,
        })

    # The test suite creates the app via config_overrides without ever
    # setting a real DATABASE_URL env var, so env-based IS_LOCAL_DEV
    # detection alone would silently bypass the password check under
    # pytest too -- forcing it off under TESTING keeps tests exercising
    # the real password flow regardless of the host machine's env.
    if app.config.get("TESTING"):
        app.config["IS_LOCAL_DEV"] = False

    db.init_app(app)

    with app.app_context():
        from app import models  # noqa: F401  -- registers models on db.metadata

        from app.blueprints import auth, firm, market, sandbox, teacher
        app.register_blueprint(auth.bp)
        app.register_blueprint(firm.bp)
        app.register_blueprint(market.bp)
        app.register_blueprint(teacher.bp)
        # Imports from teacher.py, so it must register after it.
        app.register_blueprint(sandbox.bp)

    from app.avatars import badge_colour
    from app.market_data import MALL_TIMING, mall_per_row
    app.jinja_env.globals["badge_colour"] = badge_colour
    # One source for the walk-in's timing, read by present.html's four routes
    # alike (LESSONS_LEARNED #17), so none of them can run a different clock.
    app.jinja_env.globals["mall_timing"] = MALL_TIMING
    app.jinja_env.globals["mall_per_row"] = mall_per_row
    from app.constants import TEAM_NAME_MAX_CHARS
    app.jinja_env.globals["team_name_max"] = TEAM_NAME_MAX_CHARS

    def money(value):
        """Whole dollars with the sign in front of the $: -$13,121, not
        $-13,121 (which is what "${:,.0f}".format gives a loss)."""
        whole = round(value)
        return ("-" if whole < 0 else "") + "${:,.0f}".format(abs(whole))
    app.jinja_env.filters["money"] = money

    @app.after_request
    def _no_store_dynamic_pages(response):
        """Stop browsers caching logged-in pages.

        The app sent no Cache-Control at all, so a browser was free to cache
        HTML heuristically -- iOS Safari does, aggressively. Reported live:
        an iPad kept showing a stale Market Dashboard nav for a deploy it
        had already received, while a desktop showed the new one.

        The bigger reason, though, is shared classroom devices. Every page
        here is scoped to whoever is signed in; a cached copy can be
        re-displayed to the NEXT person on that iPad or Chromebook -- after
        a logout, or via the back button -- showing them a team's or the
        teacher's screen. Vary: Cookie alone doesn't reliably prevent that.

        Static assets keep caching normally; they're identical for everyone
        and re-fetching them on a classroom wifi would be a real cost.
        """
        if request.endpoint == "static":
            return response
        response.headers.setdefault("Cache-Control", "no-store, max-age=0, must-revalidate")
        return response

    # A brand-new production database (e.g. a fresh Neon project) has no tables.
    # On Vercel there is no "pre-deploy command" to run `flask init-db`, so the
    # first request into an EMPTY database creates the tables itself. Only the
    # empty case: it checks for one table and does nothing once it exists, so it
    # costs a single cheap query per cold start. It never alters existing
    # tables -- future column additions still go through `flask init-db`.
    if "DATABASE_URL" in os.environ and not app.config.get("TESTING"):
        schema_checked = {"done": False}

        @app.before_request
        def _create_tables_in_an_empty_database():
            if schema_checked["done"] or request.endpoint == "static":
                return
            try:
                if not sa.inspect(db.engine).has_table("worlds"):
                    db.create_all()
            except Exception:
                # Two instances waking at once can both try to create the
                # tables; the loser's "already exists" error is harmless. Look
                # again next request rather than failing this one.
                db.session.rollback()
                return
            schema_checked["done"] = True

    @app.cli.command("init-db")
    def init_db_command():
        """Creates any missing tables (db.create_all() -- safe to run
        repeatedly, only adds tables that don't exist yet, never alters or
        drops existing ones) PLUS targeted, hand-written ADD COLUMN checks
        (firms.bot_profile, firms.badge) for additive schema changes that
        create_all() can't handle on its own, since it only creates missing
        TABLES, never adds a column to a table that already exists. Still
        no general migration tool (e.g. Alembic); this isn't trying to
        become one -- a FUTURE schema change needs its own one-off addition
        here, following this same pattern, not a reusable system. Safe to
        run repeatedly: guarded by an inspector check, so it's a no-op once
        a column exists. Run by hand against Neon (Vercel has no pre-deploy step) after a deploy that changes a column; it was run once per deploy via Render's old
        Pre-Deploy Command, not on every gunicorn worker boot -- running it
        from every worker at once could race on the very first deploy.

        Also carries the one-time data rewrite for the Headphone Company
        Simulator reskin (confirmed with the user: labels only, no
        numbers/math changed) -- old Track/segment values already
        persisted from BEFORE the rename (e.g. this world's live Round
        1-7 history) are rewritten to the new names, everywhere they're
        stored: firms.last_track, round_decisions.track,
        segment_round_results.segment, and the segment keys inside
        round_results.units_sold_by_segment (a JSON column, so that one
        is rewritten in Python, not SQL). Without this, a firm that
        doesn't resubmit after the rename would carry forward an old
        last_track value ("Standard") that no longer exists in
        constants.TRACK_COST_MULTIPLIER, crashing
        synthesize_non_submission_decision(). Idempotent: once no row
        still has an old value, every UPDATE/rewrite here is a no-op."""
        with app.app_context():
            db.create_all()
            inspector = sa.inspect(db.engine)
            if "firms" in inspector.get_table_names():
                existing_columns = {c["name"] for c in inspector.get_columns("firms")}
                if "bot_profile" not in existing_columns:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE firms ADD COLUMN bot_profile VARCHAR(20)"))
                        conn.commit()
                    print("Added firms.bot_profile column.")
                if "badge" not in existing_columns:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE firms ADD COLUMN badge VARCHAR(120)"))
                        conn.commit()
                    print("Added firms.badge column.")
                if "product_icon" not in existing_columns:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE firms ADD COLUMN product_icon VARCHAR(120)"))
                        conn.commit()
                    print("Added firms.product_icon column.")

            # Sandbox/bots-only modes. Both backfill every pre-existing world
            # to exactly its current behaviour: mode "classroom" (so it keeps
            # showing on the Teacher Dashboard, which filters on this) and
            # rounds 10 (ROUNDS_PER_WORLD, what the round logic used to have
            # hardcoded). NOT NULL to match the model, which SELECTs both on
            # every World query.
            if "worlds" in inspector.get_table_names():
                world_cols = {c["name"] for c in inspector.get_columns("worlds")}
                if "mode" not in world_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text(
                            "ALTER TABLE worlds ADD COLUMN mode VARCHAR(20) "
                            "NOT NULL DEFAULT 'classroom'"
                        ))
                        conn.commit()
                    print("Added worlds.mode column.")
                if "rounds" not in world_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text(
                            "ALTER TABLE worlds ADD COLUMN rounds INTEGER NOT NULL DEFAULT 10"
                        ))
                        conn.commit()
                    print("Added worlds.rounds column.")
                # Market Shifts scripted events. Defaults to off/0, so every
                # world that already exists -- classroom and sandbox alike --
                # keeps playing with no events, which is what it played under.
                if "events_enabled" not in world_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text(
                            # DEFAULT false, not 0: SQLite treats booleans as
                            # integers and accepts either, but Postgres rejects an
                            # integer default on a boolean column outright, which
                            # failed the deploy. Matches the working
                            # show_standings_to_students migration below.
                            "ALTER TABLE worlds ADD COLUMN events_enabled BOOLEAN "
                            "NOT NULL DEFAULT false"
                        ))
                        conn.commit()
                    print("Added worlds.events_enabled column.")

            # Undo Last Round's reopen window. Nullable with no default --
            # NULL simply means "no round is reopened", which is the correct
            # reading for every world that existed before this shipped.
            if "worlds" in inspector.get_table_names():
                world_columns = {c["name"] for c in inspector.get_columns("worlds")}
                if "reopened_round" not in world_columns:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE worlds ADD COLUMN reopened_round INTEGER"))
                        conn.commit()
                    print("Added worlds.reopened_round column.")

            # Which celebrity a round picked. Nullable with no default --
            # NULL is meaningful here, not missing data: it marks a round
            # played before the four-endorser roster existed, which
            # constants.celebrity_multiplier() scores with the original
            # single-celebrity numbers. Backfilling a name would silently
            # rewrite what those rounds were actually scored with.
            if "round_decisions" in inspector.get_table_names():
                decision_cols = {c["name"] for c in inspector.get_columns("round_decisions")}
                if "celebrity" not in decision_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE round_decisions ADD COLUMN celebrity VARCHAR(20)"))
                        conn.commit()
                    print("Added round_decisions.celebrity column.")

            # Sold-out reporting. Both DEFAULT 0 and NOT NULL: rounds played
            # before these columns existed backfill to 0, which reads as
            # "didn't sell out" and simply leaves the banner hidden, rather
            # than inventing a shortfall for history we can't reconstruct.
            # NOT NULL matters -- models.RoundResult declares them non-nullable,
            # and SQLAlchemy SELECTs every column on every RoundResult query.
            if "round_results" in inspector.get_table_names():
                result_columns = {c["name"] for c in inspector.get_columns("round_results")}
                for col in ("units_demanded_total", "units_lost_to_capacity"):
                    if col not in result_columns:
                        with db.engine.connect() as conn:
                            conn.execute(sa.text(
                                f"ALTER TABLE round_results ADD COLUMN {col} "
                                "FLOAT NOT NULL DEFAULT 0"
                            ))
                            conn.commit()
                        print(f"Added round_results.{col} column.")

            # Tier-bound quality. firms.rd_spend_by_track is nullable with no
            # default on purpose: NULL marks "not yet rebuilt", and the
            # backfill at the end of this command fills exactly those rows.
            # worlds.show_standings_to_students is NOT NULL DEFAULT true -- ON
            # for every classroom game unless the teacher turns it off
            # (confirmed with Robert; it first shipped defaulting to off).
            if "firms" in inspector.get_table_names():
                firm_cols = {c["name"] for c in inspector.get_columns("firms")}
                if "rd_spend_by_track" not in firm_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text("ALTER TABLE firms ADD COLUMN rd_spend_by_track JSON"))
                        conn.commit()
                    print("Added firms.rd_spend_by_track column.")
            if "worlds" in inspector.get_table_names():
                world_cols = {c["name"]: c for c in inspector.get_columns("worlds")}
                if "show_standings_to_students" not in world_cols:
                    with db.engine.connect() as conn:
                        conn.execute(sa.text(
                            "ALTER TABLE worlds ADD COLUMN show_standings_to_students "
                            "BOOLEAN NOT NULL DEFAULT true"
                        ))
                        conn.commit()
                    print("Added worlds.show_standings_to_students column.")
                elif (
                    db.engine.dialect.name == "postgresql"
                    and "false" in str(world_cols["show_standings_to_students"].get("default")).lower()
                ):
                    # One-time flip for a database that got the column while it
                    # still defaulted to off (production did). The column's own
                    # DEFAULT is the marker: once it reads true this never runs
                    # again, so a teacher who later turns a game OFF stays off
                    # across deploys. Postgres only -- SQLite can't alter a
                    # column default, and it's local dev data.
                    with db.engine.connect() as conn:
                        conn.execute(sa.text(
                            "ALTER TABLE worlds ALTER COLUMN show_standings_to_students SET DEFAULT true"
                        ))
                        r = conn.execute(sa.text("UPDATE worlds SET show_standings_to_students = true"))
                        conn.commit()
                    print(f"Turned standings on team screens ON for {r.rowcount} existing world(s).")

            # Old track value -> new tier value, everywhere a track string
            # is stored. "Premium" is unchanged so it's omitted.
            track_rename = {"Budget": "Entry", "Standard": "Mid"}
            with db.engine.connect() as conn:
                for old, new in track_rename.items():
                    r1 = conn.execute(sa.text("UPDATE firms SET last_track = :new WHERE last_track = :old"), {"old": old, "new": new})
                    r2 = conn.execute(sa.text("UPDATE round_decisions SET track = :new WHERE track = :old"), {"old": old, "new": new})
                    conn.commit()
                    if r1.rowcount or r2.rowcount:
                        print(f"Renamed track {old!r} -> {new!r}: {r1.rowcount} firms.last_track, {r2.rowcount} round_decisions.track row(s).")

                r3 = conn.execute(sa.text(
                    "UPDATE segment_round_results SET segment = 'Athletes' WHERE segment = 'Basketball Players'"
                ))
                conn.commit()
                if r3.rowcount:
                    print(f"Renamed segment 'Basketball Players' -> 'Athletes': {r3.rowcount} segment_round_results row(s).")

            # Icon self-heal: a firm whose avatar/badge names a file that no
            # longer ships renders as a broken <img>, not as "no icon". That
            # is exactly what the Headphone Company Simulator asset swap did
            # to every firm registered before it -- their avatars still name
            # the old Kenney building set (building-k.png, detail-tank-*),
            # which was deleted with the swap. Remap anything not in the
            # current pools, picking from the firm's own id so a given firm
            # keeps the same icon across re-runs instead of churning on every
            # deploy. Registered firms only: an unclaimed slot's NULL avatar
            # is correct, and the templates already guard for it.
            from app.avatars import AVATAR_CHOICES, BADGE_CHOICES, PRODUCT_CHOICES
            from app.models import Firm, RoundResult

            fixed_icons = 0
            for firm in Firm.query.all():
                if not firm.is_registered:
                    continue
                if firm.avatar not in AVATAR_CHOICES:
                    firm.avatar = AVATAR_CHOICES[firm.id % len(AVATAR_CHOICES)]
                    fixed_icons += 1
                if firm.badge not in BADGE_CHOICES:
                    # x7/x3 so a firm's three icons don't all track the same
                    # index (both coprime with 10, so each still covers its
                    # whole pool) -- otherwise every firm gets a matching
                    # set and the rosters look duplicated.
                    firm.badge = BADGE_CHOICES[(firm.id * 7) % len(BADGE_CHOICES)]
                    fixed_icons += 1
                if firm.product_icon not in PRODUCT_CHOICES:
                    firm.product_icon = PRODUCT_CHOICES[(firm.id * 3) % len(PRODUCT_CHOICES)]
                    fixed_icons += 1
            if fixed_icons:
                db.session.commit()
                print(f"Repaired {fixed_icons} missing/stale firm icon reference(s).")

            renamed_json_rows = 0
            for result in RoundResult.query.all():
                seg_units = result.units_sold_by_segment
                if seg_units and "Basketball Players" in seg_units:
                    # Build a NEW dict rather than mutate-in-place-then-
                    # reassign -- reassigning the SAME dict object SQLAlchemy
                    # already has loaded doesn't reliably mark a plain JSON
                    # column as dirty (no MutableDict wrapper on this
                    # column), so an in-place .pop()/assignment silently
                    # fails to persist. A genuinely new object always
                    # triggers change tracking on attribute assignment.
                    new_seg_units = {k: v for k, v in seg_units.items() if k != "Basketball Players"}
                    new_seg_units["Athletes"] = seg_units["Basketball Players"]
                    result.units_sold_by_segment = new_seg_units
                    renamed_json_rows += 1
            if renamed_json_rows:
                db.session.commit()
                print(f"Renamed segment 'Basketball Players' -> 'Athletes' in {renamed_json_rows} round_results.units_sold_by_segment row(s).")

            # Tier-bound quality backfill (confirmed with Robert: rebuild
            # from history, not grandfather). Each processed round's R&D is
            # credited to the tier that round sold. Runs AFTER the track
            # rename above, so history is already in current tier names.
            # Only NULL rows, so it happens once per firm; new firms start at
            # {} and are never touched. A team that switched tiers mid-game
            # can see its current tier's quality drop -- that is the rule
            # now, applied to history, not a bug.
            from app.blueprints.teacher import rebuild_rd_spend_by_track

            rebuilt = 0
            for firm in Firm.query.filter(Firm.rd_spend_by_track.is_(None)).all():
                by_track = rebuild_rd_spend_by_track(firm.id)
                firm.rd_spend_by_track = by_track
                rebuilt += 1
                # Should always agree with the stored total; a mismatch means
                # history and the running total diverged somewhere, which is
                # worth seeing in the deploy log rather than hiding.
                if abs(sum(by_track.values()) - (firm.cumulative_rd_spend or 0)) > 1:
                    print(
                        f"WARNING: firm {firm.id} R&D history sums to "
                        f"${sum(by_track.values()):,.0f} but cumulative_rd_spend is "
                        f"${firm.cumulative_rd_spend or 0:,.0f}."
                    )
            if rebuilt:
                db.session.commit()
                print(f"Rebuilt per-tier R&D from round history for {rebuilt} firm(s).")
        print("Database tables created (or already existed).")

    @app.cli.command("simulate-bots")
    @click.option("--trials", default=10, show_default=True, help="Number of independent trials to run.")
    @click.option("--seed", default=0, show_default=True, help="Base random seed (trial i uses seed+i).")
    def simulate_bots_command(trials, seed):
        """Runs N headless ROUNDS_PER_WORLD-round trials (one firm per bot
        profile) using the real engine/round-processing code, against a
        throwaway in-memory DB -- NEVER this command invocation's own
        configured database (dev.db or the production Postgres), regardless of
        what DATABASE_URL happens to be set to. Prints each profile's
        average finishing rank/stdev and average cumulative revenue/profit
        across all trials -- a balance/testing tool, not a classroom
        feature."""
        from app.bots import BOT_PROFILES
        from app.bot_sim import run_many_trials, summarize

        sim_app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "TESTING": True})
        with sim_app.app_context():
            db.create_all()
            summary = summarize(run_many_trials(trials, base_seed=seed))

        click.echo(f"\n{trials} trial(s), base seed={seed}\n")
        header = f"{'Profile':<14}{'Avg Rank':>10}{'Rank StDev':>12}{'Avg Cum Revenue':>20}{'Avg Cum Profit':>20}"
        click.echo(header)
        click.echo("-" * len(header))
        for profile, label in BOT_PROFILES.items():
            s = summary[profile]
            click.echo(
                f"{label:<14}{s['avg_rank']:>10.2f}{s['stdev_rank']:>12.2f}"
                f"{'$' + format(s['avg_cum_revenue'], ',.0f'):>20}"
                f"{'$' + format(s['avg_cum_profit'], ',.0f'):>20}"
            )

    return app
