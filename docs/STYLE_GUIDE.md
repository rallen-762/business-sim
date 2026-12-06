# business-sim — Style Guide (the Skyline look)

_2026-12-06. This records the look Robert chose and the rules that came out of building it, so any
page (or any future session) matches without re-deciding. The short version lives in `CLAUDE.md`
("Visual identity"); this is the long version. All tokens and recipes are in
`app/static/css/style.css` — the Skyline blocks are at the END of that file._

## 1. What "Skyline" means

**Skyline is a SHADING treatment, not a picture.** Boxes and cells are *lit glass*: a translucent night-teal
panel, a bright top edge in the box's own colour, a soft wash of that colour fading down, a faint glow.
It was chosen from three mockups (`docs/mockups/`), then extended to every screen.

**Never swap, edit or "refresh" the banner or wallpaper art in Skyline's name.** The login banner
(the listener looking out over the city) and the factory banner are Robert's art. Changing a picture while
calling it Skyline was a real mistake on 2026-12-06 (see `LESSONS_LEARNED.md`). If an image should change,
Robert says so, or supplies it.

## 2. The recipe (use these, don't invent variants)

**Lit-glass box** (cards, panels, tiles)
```css
background: linear-gradient(to bottom, color-mix(in srgb, var(--lit) 16%, transparent), transparent 55%), var(--panel);
border: 1px solid var(--glass-line);
border-top: 3px solid var(--lit);                       /* the bright edge, in the box's colour */
box-shadow: inset 0 1px 0 rgba(191,243,234,.18), 0 0 30px color-mix(in srgb, var(--lit) 12%, transparent), 0 18px 40px rgba(0,0,0,.35);
```
Set `--lit` per box. Square corners everywhere (`--radius: 0`).

**Shaded button** (EVERY `.btn` gets this by default; the block is near the end of `style.css`)
```css
background: linear-gradient(180deg, color-mix(in srgb, var(--lit,#6FA8A0) 46%, transparent), color-mix(in srgb, var(--lit,#6FA8A0) 14%, transparent)), var(--panel-alt-dark);
border: 1px solid color-mix(in srgb, var(--lit) 60%, transparent);
border-top: 3px solid color-mix(in srgb, var(--lit) 80%, white);
```
Keeps the **press**: hard offset shadow (`4px 4px 0`), dips on hover, sinks on click. A `.btn` inside a
box inherits the box's `--lit`; `.secondary` is slate; `.danger` keeps its red outline. Don't give a
button its own flat fill (an id rule once kept Submit Decision flat — avoid id selectors for colour).

**Selected tile / choice:** lit border + inner glow + a small check; unselected are quiet dark glass.
**Inputs:** dark inset glass; focus = 1px glow ring. **Table rows:** subtle wash on hover.
**Bars:** lit teal gradient (`#4E8F88 → #8AC5BF`) with a glow. **The viewer's own row** is lit mint with a
`YOU` tag, a brighter bar and a slightly bigger name; other rows sit back (see standings).

## 3. Colour

| Use | Colour |
|---|---|
| Night ground / panel | `--bg-base #0B1B21`, `--panel` (translucent night teal), `--glass-line` |
| Accent / primary | muted teal `#6FA8A0` (`--accent-primary`); glow `--glow #BFF3EA`; `--mint #8AC5BF` |
| **Positive / win** | neon green `#39FF14` — **meaning only** (cash up, a win). Never decoration. |
| **Danger / loss** | `#FF3355` — negative cash, loans, deletes |
| Tiers | Entry slate `#7A8FA6` · **Mid sage green `#8FBF8F`** · Premium gold `#C9A227` (`TIER_ACCENTS`) |
| Customer groups | slate-blue, orange `#D07A3A`, sage, gold, pink `#C77D99` (`SEGMENT_ACCENTS`) |
| Celebrity endorsers | sky `#5FB4D6`, lime `#B5C95A`, teal, lavender `#A99BD8` — deliberately **not** the customer-group colours, so a colour never hints which endorser suits which group |
| Title-screen / dashboard boxes | classroom teal, sandbox sage `#8FBF8F`, Market Shifts orange `#D07A3A`, teacher slate |

New hues come from this palette; extend it, don't add parallel ones. **No purple for Market Shifts, no mustard
yellow** (both rejected). The old token names (`--bg`, `--surface`, `--primary`…) are aliases only.

## 4. Type and size

- **Pixel font (Press Start 2P) is for the game's name only** (`--font-title`, the top-bar brand).
  Headings, hero numbers and button labels use `--font-display` (readable sans, bold; buttons uppercase).
- **Legibility floor:** body 16px (`--fs-body`), nothing on a student screen under 15px (`--fs-small`).
  The projector and mall scenes (`vw` sizing) are the only exception; don't use wall-scale sizing anywhere else.
- Scale pictures and boxes **together** (one scene, one scale). A picture capped by window height while
  boxes follow width looked broken (title screen, 2026-12-06).

## 5. Screens and what they do

- **Title screen:** four boxes (Classroom, Sandbox, Market Shifts, Teacher Login). The four buttons are the
  first row, level across the boxes; the code/password field sits below its button.
- **Single-player setup (and Market Shifts setup):** form on the left, a live "Your company" card on the right
  (`static/js/setup-preview.js`). Name starts as a random suggestion from `app/company_names.py` (150 invented
  names, 24 characters or fewer); opponents are chosen as a COUNT (1 to 4), taken in the bots' fixed order.
  Picker tiles are lit glass everywhere they appear.
- **Teacher dashboard:** Create a World, then Tools, then Your Worlds (latest 10 + "Show all"); `.skyline-lit`.
- **Firm dashboard:** customers, price knob, tier cards, ladders, celebrity boxes, P&L; Mid tier is sage green.
- **Market dashboard:** this round first, then "Standings so far"; segment section headed
  "Headphone Market Demand for Round N (not just for your product, but the whole market)".
- **Projector:** the only `vw` screen; storefront walk-in (`static/js/storefront.js`) and the Kahoot-style
  standings slide (`static/js/standings-move.js`). Both have a still, no-script fallback.

## 6. Art

All art comes from the game's own sources: sprites sliced from delivered sheets by script
(`tools/prepare_*.py`), badges/avatars/tier icons drawn as SVG (`tools/render_icons.py`, colours imported
from `TIER_ACCENTS` / `BADGE_COLOURS`), ChatGPT prompts in `docs/art-direction.md`. Edit the source, re-run
the tool, never edit generated PNGs. Pending: Level 4 factories (prompt written, art not yet delivered).

## 7. Rules of thumb

1. If you're changing how a box *looks*, it's CSS shading. If you're tempted to change a picture, stop and ask.
2. Colour carries meaning: green = good, red = bad, tier/segment colours = what they already mean.
3. Buttons are shaded glass in their box's colour, always with the press.
4. Don't hint at hidden game information with colour (endorser fit, segment preferences).
5. Verify visually at 1366×768 and an iPad width; check the page scales as one piece.
6. After touching `app/static`, run `tools/sync_static.py` (Vercel serves `public/static`).

## 8. Checklist for a site-wide look change

Work through this list top to bottom and report each line as done, partly done, or not applicable.

**Pages (every template):** title screen (`login_gamecode`), team list (`login_slots`), team password
(`login_password`), team registration (`register`), single-player setup and Market Shifts setup
(`sandbox_home`), firm dashboard in each state (deciding, submitted, results recap, sold out, loan, teacher also
signed in, Market Shifts event banner), market dashboard, competitive intel, standings board (student screen),
projector (round, finale), sandbox results, teacher login, teacher dashboard, teacher world (and its
market, intel and lookup pages), error and flash messages, the page-intro tour.

**Component types:** boxes and panels, every button (`.btn`, nav buttons, Exit, Replay, `.secondary`, `.danger`),
choice tiles and segmented controls (pickers, celebrity, opponents), inputs and selects, tables and row
hover, bars and meters (standings, production, reach, quality), chips and markers (tier chip, round marker,
YOU tag, bot tag), banners and notes (event banner, sign-out warning, info note, loan strip), headings and hero
numbers, links.

**Then check for exceptions:** `#id` rules, one-off classes, inline `style=` colours, `:not(...)` exclusions,
and anything that hard-codes a colour instead of using the palette.

## 9. Why this look works (the principles behind it)

The earlier design was a conventional dashboard I built to *work*, with generic rounded cards, opaque grey panels
and a flat teal on every button. Nothing was wrong, but nothing was designed: every box and button carried the
same weight, the colours meant nothing, raw checkboxes and bare text boxes stood in for real controls, and the UI
ignored the night-city art next to it. The Skyline look fixes that, and the same principles apply to any screen:

1. **One recipe per component, defined once.** Every box is lit glass, every button is shaded glass. That
   consistency is most of what reads as professional.
2. **Depth and hierarchy from light.** A bright top edge and a glow tell the eye where to look first.
3. **Colour means something.** Teal is the accent, green is "good", red is "bad", tier and customer-group colours
   keep their meaning, and decoration borrows none of them.
4. **The UI matches the art.** Glass over a night city, from the banner's own palette.
5. **Purpose-built controls and a one-click path.** A live company card, a suggested name, an opponent count.
6. **Every number and button states its scope.** "Whole market", "this round only", "Join Class".
7. **Show state.** Lit selection, a YOU row, a live preview.
