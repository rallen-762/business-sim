# business-sim — Backlog (don't lose track)

_Kept so nothing Robert pastes or asks for gets forgotten between sessions. Newest first. When a session starts
and Robert asks "what's next", read this. Mark items done instead of deleting them._

## 0. Teams, viewers, more teams (2026-12-15)

- **DONE, pushed 2026-12-15:** students no longer pick a slot ("Create your team" takes the next open one);
  the teacher adds/removes slots and bots until Round 1 is processed; limit 10 (`MAX_FIRMS`). Cause of the bug: two
  students chose Firm 1 at once. `tests/test_roster.py`.
- **DONE, pushed 2026-12-15: viewers.** 36 students, 10 teams. "Watch" on the team list plus the team's 6-digit watch
  code (shown to the team and to the teacher) gives a view-only sign-in; `firm_login_required` refuses any POST from a
  viewer. The code is derived (`app/auth.py::watch_code`), so there is no new database column. **Robert has not yet
  tried it as a student.**
- **30 teams without new art (idea only, "don't have to solve just yet"):** recolour the drawn logos
  (`tools/badges.svg`, 10 shapes x 3 colours). Also needs: projector mall and standings layouts, and market balance
  (408,000 buyers vs 30 x 45,000 capacity).

## 1. DONE (locally): demand curves on the Competitive Intelligence Report (added 2026-12-06). The page is now called the
**Demand and Price Report** on screen (Robert, 2026-12-06); file/route names (`competitive_intel.html`, `intel`) are unchanged

Robert's request, pasted verbatim:

> I want to know if on the Competitive Intelligence Report, we can add a demand curve. You have the demand data,
> so I'm looking for three demand curves shown at the end of every round.
>
> This should be a cumulative demand curve — not per round. There'd be a total demand curve, derived from the
> price and units purchased of all customers, and that would be the boldest/brightest line. Then there'd also be a
> demand curve for each of the four market segments, so students can see where the slope changes.
>
> I want you to give me feedback on this and create a mockup.
>
> Confirm with me before building: whether the underlying data supports plotting a true curve, or whether this is
> observed points per round (price charged, units sold) that get connected/fit into a line — tell me which one you'd
> actually be building. Also confirm whether "cumulative, not per round" means pooling all rounds played so far into
> one curve, or showing the latest round's full market snapshot — I want to make sure we mean the same thing before
> you build it.

**STATUS 2026-12-06: BUILT locally, NOT committed (Robert reviews on localhost first).** He chose mockup A, "rounds added
together" (cumulative), all five segments, smooth curves (not stair-steps). It is observed sales, never the hidden
willingness-to-pay: `market_data.demand_curve_data()` (price + units per segment, all firms, all processed rounds, merged by
price, no names), drawn by `app/static/js/demand-curve.js` on the Competitive Intelligence Report (student + teacher
views). Tests in `tests/test_market_data.py` (`demand_curve_data`). Smoothing is a +/-6%-of-max-price moving average
(linear, so the segments still add up to the aggregate). Open: he has not yet seen it on localhost; a first-round chart
is a single step (few points).

**What to do, in order (original plan):** (1) check the data (below) and answer the two confirmation questions; (2) give
feedback; (3) make a mockup (open it in the app's browser pane with clickable links, not as files in his folder);
(4) wait for his go-ahead; (5) build.

**Noted so far, NOT yet verified (check before relying on any of it):**
- The demand model works from per-buyer willingness to pay (`wtp_threshold_r`, `process_round` Step 4b), so a *true*
  curve ("how many buyers would buy at each price") is probably computable, not just connected sales points. The
  firm dashboard already says things like "about 53% of buyers could afford $80 on the Mid tier."
- Design catch: the WTP constants are deliberately hidden from students (`docs/master-variable-table.md`, "Section
  12 constants hidden", and `COMPETITIVE_INTEL_HIDDEN_FIELDS`). A true curve may reveal them and make the best price
  readable off a chart. Needs Robert's decision.
- Observed points (price charged vs units sold) are confounded by tier, quality, advertising, endorsements and
  capacity limits (a sold-out firm hides demand). Four segments means four curves plus the total.
- "Five segments" in the code vs "four market segments" in the request: confirm which he means.

## 2. Move Winter Crisis to Neon + Vercel (planned for the week of 2026-12-07)

Instructions written: `Winter Crisis Simulation/docs/MOVE_TO_VERCEL_AND_NEON.md`. Key warnings: the game polls every
2.5 s and the free Vercel plan shares one 1,000,000-request allowance across ALL projects; decide the polling rate
and plan first. New Neon project in AWS US East (N. Virginia) so it matches Vercel's default region.
(The folder "Situation Room Simulation" is empty; the real project is "Winter Crisis Simulation".)

## 3. Hosting follow-ups from Robert's 5-point note (2026-12-06)

1. Vercel region cle1 — DONE and confirmed (`X-Vercel-Id: sfo1::cle1`).
2. Hosting setup recorded in CLAUDE.md — DONE.
3. Pooled connection string + small pool + `pool_pre_ping` — already true (host has `-pooler`; pool 2+2).
4. Pages over ~5 queries — reported, no changes made (list in the 2026-12-06 chat): market dashboard 18, intel 15,
   teacher world 21, teacher market 17, projector 17, firm dashboard 7. Robert to decide whether to reduce.
5. Remove leftover Render config/URLs — **DONE 2026-12-06 (Robert approved)**: removed `docs/PROJECT_INSTRUCTIONS.md` live URL,
   the README's old "Deploying to Render" section, `Procfile`, a few comments. **Reminder: confirm the Render web
   service AND database are deleted in the Render dashboard (Render was billing).**

## 4. Other open items

- **Level 4 factory:** ChatGPT prompt is in `docs/art-direction.md` section 1b and the reference sheet is
  `Graphic Tiles and Images/Business Sim Graphics/v2/factory-L3-reference.png`. Waiting on the art
  (`factories-L4.png`) and Robert's decision on cost/capacity (suggested 75,000 units for $600,000, which also needs
  engine, constants, bots, docs and tests).
- **Round 5 sign that didn't light** (single-player game): replayed his exact round and the sign lit; likely a
  one-off. Idea if it recurs: keep the winner lit longer, or add a "Top seller" line under the mall.
- **Bad-word filter on product names:** on hold. The 150 suggested names are a closed list (no filter needed), but
  typed names are unfiltered.
- **Reset the Neon database password** before real class use (the old one appeared in a chat).
- **Suggested name on classroom team registration** could get the same random suggestion (single-player has it).
- **Setup-screen banner:** the factory banner has the giant headphones sign he dislikes; he may supply a new
  image, or ask for a crop. Do not edit the picture unasked (Lesson 28).
- **Master docs:** `CLAUDE_MASTER_INSTRUCTIONS.md` / `CLAUDE_MASTER_LESSONS.md` were updated 2026-12-06.
