# business-sim — Headphone Market Simulator

Classroom economics simulator. Student teams run competing headphone companies over 10 rounds;
the teacher controls pacing from a Teacher Dashboard. Users are high-school students on school
devices — Chromebooks and iPads, small screens, shared between classes, and students working
fast. Clarity beats cleverness in the UI.

- Live: https://business-sim-chi.vercel.app (Vercel free plan, auto-deploys from `main`; data in a Neon
  Postgres free project). Moved off Render on 2026-12-06 because Render costs money; the old Render
  service is suspended and unused. Settings (`DATABASE_URL`, `SECRET_KEY`, `TEACHER_PASSWORD`) live in
  the Vercel dashboard, never in the repo. See "Hosting" below.
- Repo: `rallen-762/business-sim`

## Stack

Flask + SQLAlchemy. Postgres in production, SQLite `dev.db` locally. gunicorn via `Procfile`
(`web: gunicorn "app:create_app()"`). App factory in `app/__init__.py`. No Alembic. No LLM/API
calls anywhere — the simulation is deterministic and self-contained. Keep it that way.

## Commands

```bash
# local dev server
FLASK_APP="app:create_app" ./venv/Scripts/flask run

# tests (368 of them; run before saying anything works)
./venv/Scripts/python -m pytest tests/ -q

# migrations + one-time data repairs
FLASK_APP="app:create_app" ./venv/Scripts/flask init-db

# drive the bot firms through a simulated game
FLASK_APP="app:create_app" ./venv/Scripts/flask simulate-bots
```

Windows notes: MSYS `mv` fails with "Device or resource busy" on this tree — use PowerShell
`Move-Item`. `TaskStop` doesn't kill a running flask; find it with
`netstat -ano | grep ":5000" | grep LISTENING` then `taskkill //F //PID <pid>`. Without `--debug`,
**template edits need a server restart** — a stale-looking page is usually this, not a bug.

## Architecture

**Models** (`app/models.py`): `World` (one class period; holds current round + phase) → `Firm`
(a team, or a bot) → `RoundDecision` (what a firm submitted this round) → `RoundResult` and
`SegmentRoundResult` (what the engine produced).

**Round processing is a batch.** Nothing resolves when a student submits. The teacher advances the
round, which runs `app/blueprints/teacher.py::_process_current_round` → `app/engine.py::process_round`.
Firms that didn't submit get a synthesized decision. One call resolves the whole world at once.

**`app/engine.py` is a pure function library** — no DB, no Flask imports, deterministic. Economic
changes belong here and are testable in isolation. Don't reach into the DB from it.

**Demand model:** willingness-to-pay. Each of five segments has a WTP distribution; a firm's
price and quality determine which share of each segment can and will buy it, then supply is
allocated. Demand is pulled by segment fit, not pushed by a fixed share. `wtp_threshold_r()`
is the core; Wealthy has a hard $250 cutoff.

**`flask init-db` is self-healing and load-bearing.** No Alembic, so it uses `sa.inspect()` column
checks plus `ALTER TABLE ADD COLUMN`, plus one-time data rewrites. **Vercel has no pre-deploy step**, so
nothing runs it automatically any more (Render used to). A brand-new EMPTY database gets its tables
from the first request (`create_app` runs `create_all()` once if `worlds` is missing), but **any deploy
that adds a column must (1) add the matching step to `init_db_command` and (2) have `flask init-db` run
against Neon BEFORE or right after the deploy** — SQLAlchemy selects every column on every `Firm` query,
so a missed migration 500s the entire site. Run it with `DATABASE_URL` set to the Neon pooled string (plus
any non-default `SECRET_KEY` / `TEACHER_PASSWORD`, which the production start-up check demands) in that
one PowerShell session; never commit the string.

## Hosting (Vercel + Neon)

- `index.py` is Vercel's entry point (calls `create_app()`); `vercel.json` sets function limits.
- Pictures, styles and scripts are served by Vercel's file network from `public/static`, a COPY of
  `app/static`. After changing anything in `app/static` run `venv/Scripts/python tools/sync_static.py`;
  `tests/test_vercel.py` fails if they drift. (Serving them through Flask would count every image as a
  metered function call.)
- Free-plan fit (Robert's use: two 36-student periods a day): about 308,000 requests a month against
  1,000,000, roughly 4-10 ms of server work per page. The teacher-waiting page refreshes every 15 s,
  the main cost driver. Neon: ~11 KB per game against 1 GB. Vercel Hobby is non-commercial use only.
- A live site refuses to start on the placeholder `SECRET_KEY` / `TEACHER_PASSWORD`.
- **Region (2026-12-06):** the Neon project is in AWS US East 2 (Ohio, `aws-us-east-2`), fixed at creation.
  `vercel.json` sets `"regions": ["cle1"]` (Cleveland = us-east-2) so the app runs beside the database; the
  default, `iad1` (Washington DC, us-east-1), adds roughly 12-16 ms to every database round trip. Hobby allows
  one region. Confirm after a deploy: the `X-Vercel-Id` response header should name `cle1`.
- **Database connection:** `DATABASE_URL` must be Neon's **pooled** string (the host contains `-pooler`).
  `create_app` gives Postgres a small pool (`pool_size=2`, `max_overflow=2`) with `pool_pre_ping=True` and
  `pool_recycle=240`, because serverless instances start and stop often and Neon sleeps when idle.
- No secrets in the repo: `DATABASE_URL`, `SECRET_KEY` and `TEACHER_PASSWORD` live only in the Vercel dashboard
  (Settings, Environment Variables). A leftover private-file pattern, `*.secret`, is git-ignored.

## Gotchas

- **JSON columns:** never mutate-then-reassign the same object (e.g. `d["k"]=v; row.col=d`).
  SQLAlchemy won't mark a plain JSON column dirty. Always construct a new object.
- **Passwords are one-way hashed and stay that way.** Reset generates a new password, shows it once,
  and the plaintext lives only in the teacher's Flask session — never in the DB.
- **Two roles share one signed cookie.** Session keys are scoped per role (`FIRM_SESSION_KEYS`,
  `TEACHER_SESSION_KEYS`, `SANDBOX_SESSION_KEYS` in `app/auth.py`); logging out one role must not call `session.clear()`.
  A teacher and a student may be signed in at once — the firm dashboard shows a warning banner
  with one-click teacher sign-out, because on a shared classroom device silent teacher access is
  a real security problem.
- **Quality is tier-bound.** Quality Level comes from `Firm.rd_spend_by_track`
  (`{tier: R&D}`), not `cumulative_rd_spend` (now just the all-tier total). Read it
  through `quality_levels_by_track()` / `rd_spend_in_track()`. The column is
  `JSON(none_as_null=True)` so init-db's `IS NULL` backfill can find unbuilt rows.
- `IS_LOCAL_DEV = "DATABASE_URL" not in os.environ`, forced False under TESTING. Local dev skips
  the teacher login gate; production does not.

## Visual identity

Established look — match it rather than introducing a parallel style. All
tokens live in `app/static/css/style.css`; read them there rather than
hardcoding a colour.

- **Skyline** (Robert chose it 2026-12-04 from three mockups in `docs/mockups/`). It is a SHADING
  treatment -- boxes and cells as lit glass -- **not a picture**; never swap or edit the banner or
  wallpaper art in its name (Robert, 2026-12-06, after exactly that mistake):
  the banner's night city sits behind every page (scaled to the window, its
  painted title hidden behind the top bar), and panels are **lit glass** over
  it: `--panel` is translucent night teal with a 1px `--glass-line` border and
  a soft night shadow (`--shadow-hard` now holds that glass shadow). Hero
  numbers glow `--glow`. Customer cards are lit in their segment colour (top
  edge, wash, name, lit-window meters, size bar). It is one block at the END
  of `style.css` ("SKYLINE"), so it overrides cleanly; read it before
  restyling anything.
- **Muted teal accent** `--accent-primary` #6FA8A0 for primary actions and
  highlights. Spend boldness here and keep everything around it quiet.
- **Semantic colour is separate from the accent**: `--accent-positive` #39FF14
  for cash-up/wins, `--accent-danger` #FF3355 for negative cash and loans.
  These are meant to pop; don't reuse them decoratively.
- **Pixel font for the game's name only** (`--font-title`, "Press Start 2P",
  used by `.topbar .brand`). Robert, 2026-12-04, after Winter Crisis: on every
  heading and button it fought the art and was hard to read. Headings, hero
  numbers and button labels use `--font-display`, which now points at the
  readable sans in bold; button labels are uppercase with letter-spacing.
- **Legibility floor:** body text `--fs-body` (16px), nothing on a student
  screen below `--fs-small` (15px). Use the tokens, not a smaller rem. The
  projector and mall scenes (`vw` sizing) are the only exception.
- **Art direction:** every image matches the login banner. The style guide and
  ChatGPT prompts are in `docs/art-direction.md`; read it before adding or
  replacing art.
- **Square corners everywhere.** The chunky offset shadow (`4px 4px 0`) stays
  on **buttons and pickers** (the press); panels float on the soft glass
  shadow instead. No rounded cards.
- **Per-segment and per-tier accents** (`SEGMENT_ACCENTS`, `TIER_ACCENTS` in
  `app/market_data.py`) come from one palette — extend it rather than picking
  new hues.
- Controls that are a choice look like buttons (see `.celeb-choice`,
  `.avatar-choice`): radios styled as buttons, so the browser enforces the
  single selection and it works without JS.

## Restyling the whole site: do ALL of it (standing rule, Robert 2026-12-06)

**What went wrong.** On 2026-12-04 Robert said "apply skyline to the whole site." I restyled it page by page,
with CSS overrides added at the end of the stylesheet that covered only the kinds of box I happened to be
looking at. Buttons, the teacher pages, the title and setup screens, status markers, bars and the celebrity
boxes stayed in the old look, so over the next two days Robert had to find and report about twenty leftovers
one at a time (full list: `docs/LESSONS_LEARNED.md` #20). Separately, I read "Skyline" as a picture and edited
the wallpaper (#19). Neither was a one-off slip; the method was wrong.

**Why the whole site was not updated:** (a) I patched pages instead of changing the shared base styles (`.btn`,
`.card`); (b) nothing forced me to list every page and component type, so I could not know what was missing;
(c) some pages had their own classes or `#id` rules that the global rule skipped; (d) my "visual audit" checked
layout and overflow, not "does this use the new look"; (e) I reported "applied" when I meant "applied to the
pages I opened".

**Do this on any look change (1-3):**
1. **Inventory first.** List every page/template and every component type (box, button, tile, bar, chip,
   banner, marker, table, input, heading) before writing CSS. The checklist is in `docs/STYLE_GUIDE.md`.
2. **Change the shared base styles** so everything inherits the new look, then hunt the exceptions
   (`#id` rules, one-off classes, inline styles, `:not(...)` exclusions). Don't patch page by page.
3. **Verify every page, not a sample.** Screenshot all of them at 1366 wide and iPad width, scan for leftover
   old-style fills, and give Robert a page-by-page and component-by-component status list. Never say "the whole
   site" until that list is complete. And a styling request never changes a picture.

**Sizing is per-view, not global.** The app is read on student devices at
normal screen distance and sizes in rem/px. The ONE exception is the projector
view (`present.html`), which is the only thing shown on a wall and the only
place that uses `vw` units — every `.present-*` rule scales to the viewport so
standings are legible across a room. Don't apply wall-scale sizing anywhere
else, and don't shrink the projector view to match the rest. The same board
also shows on student screens (sandbox, and classroom when the teacher enables
`show_standings_to_students`), so its controls use `clamp()` with a rem floor —
see `.present-exit`.

**What this replaced, and don't drift back to it.** The original look was a
conventional dashboard — generic semantic tokens (`--bg`, `--surface`,
`--primary`, `--danger`), rounded corners, soft shadows, no display face.
Robert didn't like it, and the Sept 2026 overhaul replaced it wholesale: hence
`--radius: 0` set site-wide in one place, and the hard offset shadows. The old
token names survive only as **aliases** to the new ones so existing inline
styles pick up the theme automatically — they are not a second palette, and
nothing new should be written against them.

If a change starts reintroducing rounded cards, soft shadows on buttons, or
plain opaque grey panels, that is drift back toward the rejected design, not a
neutral choice. (Soft shadows on glass PANELS are Skyline and intended; the
pixel font on headings was retired on purpose, 2026-12-04.)

## Art and animation

All sprite art is **sliced from delivered sheets by script, from the alpha
channel** — never cut by hand. Redelivered art is a re-run, not an afternoon.

- `app/static/img/factories/` — `factory-NN-L{1,2,3}.png`, the capacity tiers
  (30,000 / 45,000 / 60,000). Keyed to `Firm.avatar`, shown on the Firm
  Dashboard only; the flat avatar stays the team's identity mark everywhere
  else, where an icon that changed mid-game would stop identifying a team.
- `app/static/img/storefront/` — the projector's storefront walk-in (Robert,
  2026-12-05, from the ChatGPT handoff in `Graphic Tiles and Images/Business
  Sim Graphics/v2/storefront-handoff/`). `bay.jpg` is ONE storefront, tiled
  once per company with that company's badge and name on its sign;
  `walker-1/2.png` are 4-frame x 3-angle atlases (94x166 frames: side,
  three-quarter rear, rear). Made by `tools/prepare_storefront.py`. The old
  `mall-bay.png` and `shoppers/` sprites are no longer used.
- **Badges, avatars and tier icons are drawn, not delivered** (2026-12-04): SVG
  sources `tools/badges.svg` and `tools/icons.svg`, rendered over the existing
  file names by `tools/render_icons.py` (`badges/`, `badges-ink/` for lit
  billboards, `avatars/`, `tiers/`). Edit the SVG and re-run; never edit the
  PNGs. Colours come from the game palette and are listed in the script.

**Before planning work around new art, verify the file rather than the
preview**: `mode == "RGBA"` *and* a real share of pixels actually transparent.
Delivered sheets have arrived as presentation boards — captions and panel
borders baked in, and a checkerboard *painted on* to look like transparency.
See `docs/LESSONS_LEARNED.md` #16 for the per-sheet slicing rules and #17 for
why `present.html`'s four call sites all need the same context.

Animations are **CSS keyframes wherever possible** — no library. These run on
school Chromebooks. The ONE scripted animation is the storefront walk-in
(`static/js/storefront.js`, 2026-12-05): people turning from side view to
rear as they square up to a sliding door is not something keyframes can do.
It only draws people and doors on a canvas; the counts, the winner and the
timing come from the server (`market_data.mall_scene`, `MALL_TIMING`), and
the signs, the winner's amber glow and the fold are still CSS on the same
clock (`document.timeline`). With scripts or reduced motion off, the street
and signs still show with no people. Don't add JS animation elsewhere
without the same fallback.

Verify a timed animation by sampling state (`opacity`, `height`) over time,
not by screenshot: a screenshot round-trip is slower than an eight-second
interstitial and will report a working animation as broken.

## Project documentation

Not auto-loaded. Read the relevant one before substantial work:

- `docs/PROJECT_INSTRUCTIONS.md` — architecture, conventions, what not to
  change casually, testing expectations, game-design constraints.
- `docs/STYLE_GUIDE.md` — the Skyline look in full: recipes, colours, type, rules. Read before any visual
  change.
- `docs/LESSONS_LEARNED.md` — what has broken here and the rule it produced.
  Each entry cites a commit or test so it can be verified.
- `docs/MASTER_VARIABLE_INDEX.md` — every meaningful variable: where defined,
  who modifies it, what it touches, and whether it moves game balance.
- `docs/master-variable-table.md` — the locked economic design and the numbers
  themselves. Source of truth for balance.

## Terminology

The app was reskinned from a basketball-shoe theme. **Display text is headphones now — internal
identifiers were deliberately left alone.** `track` / `TRACKS` / `track_unit_cost()` /
`Firm.last_track` still exist as identifiers for what the UI calls **Tier** (Entry/Mid/Premium),
and `SEGMENTS` still holds old keys (`"Low Income"`, `"NBA Fans"`, `"Casual/Fashion"`) mapped
through `SEGMENT_DISPLAY_NAMES` / `segment_label()` in `app/constants.py` to Budget Shoppers /
Music Enthusiasts / Casual/Style-Conscious.

If you find basketball/shoe/sneaker wording **in user-visible text**, that's a leftover — fix it.
If it's in an identifier or a stored string value, **flag it to Robert instead of renaming**;
those values are persisted in the DB and changing them needs a migration step.
