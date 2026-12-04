# business-sim — Art Direction and ChatGPT Prompts

_2026-12-04. Every piece of art in the game is regenerated to match one reference: the login banner,
**"Headphone Market Simulator Banner 2 - Picked.png"** in `Graphic Tiles and Images\Business Sim Graphics\`
(the same image as `app/static/img/headphone-market-banner.png`). Banners 1, 3 and 4 are not references:
never attach them. Robert generates the images in ChatGPT; Claude slices
them with a committed script and checks them before anything ships._

## Why this exists

The current art comes in five styles that don't match: glossy 3D factories and headphones, flat
clip-art avatars, chrome "AI logo" badges, a painterly mall, and photographic event images. The banner
is the only piece with a real art direction. Winter Crisis's art matched because every image came
from one written style guide, in one chat, with the first good image attached as the reference for
the rest. This file does the same for business-sim.

## How to use it

1. Open a **new** ChatGPT chat. Attach **Banner 2 - Picked** and paste
   the **Style guide** below as the first message.
2. Then paste **one prompt per message**. Stay in the same chat so the style carries over.
3. When the first factory sheet looks right, keep it. From then on, attach the banner **and** that
   sheet to every prompt, and add this line:
   `Match the style, palette and line weight of the attached images exactly.`
   Attach only references that look right. Never attach the old art you are replacing.
4. If an image drifts (gradients, glossy shine, extra colours, text, a checkerboard), don't fix it
   by hand. Reply: `Regenerate. Flat colour only, no gradients, no text, plain magenta background.`
5. Save each image with the **file name given**, in
   `C:\Users\ralle\Coding Projects\Graphic Tiles and Images\Business Sim Graphics\v2\`.
   Don't crop, resize or edit them. The slicing script does that, and it keeps the originals as they are.
6. Tell Claude when a set is in. Each set can ship by itself. You don't have to finish everything first.

**The magenta background is deliberate.** ChatGPT often paints a fake checkerboard instead of real
transparency (business-sim lesson 16). A flat magenta background is easy to remove exactly, and no
teal in the art comes near it.

## Style guide (attach the banner, then paste this first)

```
You are making a set of game art for a classroom economics simulator about competing headphone companies. Every image in this chat must match the attached banner's style exactly.

Style: flat vector illustration, like the attached banner. Hard-edged angular shapes, simplified geometry, strong silhouettes. Flat fills only: no gradients, no glossy highlights, no 3D rendering, no textures, no drop shadows, no outlines drawn around shapes.

Palette: only these flat teal tones, nothing else:
- near-black night #0B1B21
- deep teal #205259
- mid teal #6FA8A0
- pale mint #8AC5BF
Lit windows, screens and highlights are pale mint. Every object has a pale mint rim light along its top and left edges so it reads against a dark background. No other hues: no yellow, orange, red, purple or blue.

People: faceless, simplified angular figures, like the listener in the banner.

No text, letters, numbers, logos or signs with readable content anywhere. The game adds all labels.

Background: unless a prompt says otherwise, every object sits on a perfectly flat, solid magenta background (#FF00FF) that fills the whole image edge to edge. No ground plane, no floor shadow, no glow or haze spilling onto the magenta, no checkerboard. Leave wide empty magenta gaps between separate objects so they never touch.

Reply "Ready" and wait for my first request.
```

## Prompts, in order

Shown small first, so each set's size matters. The display size is next to each set; anything shown
under 40px needs a bold silhouette with almost no interior detail.

### 1. Factories (30 images from 10 sheets; Firm Dashboard, ~300px wide)

Each sheet is one company's factory at three sizes. The game swaps them as the plant grows
(30,000 / 45,000 / 60,000 units). Send this once per design, filling in the design line:

```
Landscape 3:2. One factory design shown three times in a single row, left to right: SMALL, MEDIUM, LARGE. The same building growing: MEDIUM adds a wing and more stacks, LARGE adds another wing, storage tanks and a loading dock. All three sit on the same baseline and face the same way (three-quarter view, front facing left). Night, lit windows in pale mint. Wide magenta gaps between the three, nothing touching.
Design: <DESIGN>
```

| File name | Design line to paste |
|---|---|
| `factories-01.png` | A flat-roofed brick-block factory with two tall round smokestacks. |
| `factories-02.png` | A sawtooth-roof factory with one tall smokestack at the right end. |
| `factories-03.png` | An arched quonset-hut hangar with a small office block and a round silo. |
| `factories-04.png` | A boxy factory with a lattice water tower beside it. |
| `factories-05.png` | A factory with three smokestacks of stepped heights, tallest in the middle. |
| `factories-06.png` | Twin tall storage tanks joined by pipes, with a low production building in front. |
| `factories-07.png` | A low factory with a sloped single-pitch roof and one slim stack at the back. |
| `factories-08.png` | A wide sawtooth-roof factory with a large loading door and no stacks. |
| `factories-09.png` | A factory with a domed storage tank on the roof and a small stack. |
| `factories-10.png` | A factory with two stacks and an open steel lattice tower on the right. |

### 2. Team avatars (10 icons from 1 sheet; lists and standings, 28–64px)

Each avatar is the flat icon of the factory with the same number, so a team's icon and its factory match.

```
Landscape 3:2. Ten simple flat icons in two rows of five, evenly spaced with wide magenta gaps. Each is a bold front-view silhouette of a factory, filled in mid teal with pale mint windows, readable at 28 pixels: almost no interior detail. Left to right, top row then bottom row, they are the ten factory designs from earlier in this chat, in order 1 to 10.
```
File: `avatars.png`

### 3. Brand badges (10 icons from 1 sheet; everywhere, 26px to billboard size)

The same ten logo shapes the game has now, flattened. The game also shows them on lit billboards, so
each must be a single solid shape that can be recoloured.

```
Landscape 3:2. Ten flat brand-logo glyphs in two rows of five, evenly spaced with wide magenta gaps. Each glyph is ONE solid flat colour, pale mint, with no shading, bevel, chrome, outline or second colour. Bold and geometric, readable at 26 pixels. Left to right, top row then bottom row:
1. a triangle with a smaller triangle cut out of its lower left, forming an "A" shape
2. a hexagon outline with mountain peaks inside it
3. an inverted triangle outline with a smaller solid inverted triangle inside
4. an "S" shaped swirl made of two curved blades
5. three slanted parallel bars stacked to form an "E"
6. a triangle with three rising bar-chart bars inside it
7. a bold angular "M"
8. a thick ring split by a vertical gap
9. an angular "G"
10. a pyramid seen from above, split into three faces by lines from the centre
```
File: `badges.png`

### 4. Mall storefront (1 image; projector view, repeated side by side)

The game repeats ONE storefront bay side by side to build the mall, one bay per company, so the left
and right edges have to join seamlessly.

```
Square 1:1. ONE storefront bay of a shopping mall at night, seen straight on, filling the image edge to edge (this one has no magenta background). A large blank sign panel above the entrance in pale mint with nothing on it, glass doors with a lit interior in pale mint and deep teal, a planter on each side. The left and right edges must be cut through identical plain wall sections at the same height, so copies placed side by side join seamlessly into one long building.
```
File: `mall-bay.png`

### 5. Shoppers (4 walk cycles; projector view, walking into the shops)

The hardest set: ChatGPT struggles to keep eight frames consistent. Do it after the rest.

```
Landscape 3:2. A walk cycle of ONE shopper in 8 frames, two rows of four, left to right then top to bottom. Seen from behind at a three-quarter rear view, walking away from the viewer and into a shop. Every frame is the same person, the same size, standing on the same baseline: only the legs, arms and the swing of the shopping bag change. Faceless angular figure as in the banner. Wide magenta gaps between frames.
Shopper: <SHOPPER>
```

| File name | Shopper line |
|---|---|
| `shopper-01.png` | A woman with long hair and a long coat, carrying one shopping bag. |
| `shopper-02.png` | A teenager with a backpack and headphones around the neck. |
| `shopper-03.png` | A man in a light jacket carrying two shopping bags. |
| `shopper-04.png` | A person in a hoodie with the hood down, carrying one bag. |

### 6. Products (10 icons + 30 quality versions)

Products are told apart by form now, not colour, because the palette has no other hues.

```
Landscape 3:2. Ten flat headphone product icons in two rows of five, evenly spaced with wide magenta gaps, readable at 40 pixels. Left to right, top row then bottom row:
1. large over-ear studio headphones with thick padded cups
2. slim over-ear headphones with a thin band
3. on-ear headphones with small round cups
4. over-ear headphones with square cups
5. sporty over-ear headphones with a split headband
6. retro headphones with round cups and a coiled cable
7. earbuds with ear hooks
8. two small stemmed wireless earbuds
9. neckband earbuds joined by a cable
10. sport earbuds with wing tips
```
File: `products.png`

Then one sheet per product for the quality levels (Firm Dashboard, ~150px), once each for designs 1–10:

```
Landscape 3:2. Product <N> from the earlier product sheet, shown three times in one row, left to right: BASIC, IMPROVED, PREMIUM. Same design and size each time. BASIC is plain. IMPROVED adds thicker padding and visible hinge detail. PREMIUM adds stitched cushions and a thin pale mint light strip. Wide magenta gaps between them.
```
Files: `products-q-01.png` … `products-q-10.png`

### 7. Tier icons (3 icons from 1 sheet; shown at 20px)

```
Landscape 3:2. Three flat icons in one row, wide magenta gaps, each a single bold silhouette readable at 20 pixels:
1. ENTRY: a pair of small earbuds
2. MID: on-ear headphones
3. PREMIUM: large over-ear studio headphones
```
File: `tiers.png`

### 8. Market Shifts events (4 images; event banner, very wide)

The game shows these in a wide band, so keep everything important in the **middle third, top to
bottom**: the top and bottom are cropped off.

```
Landscape 3:2, full scene, no magenta background. Keep every important shape in the middle horizontal third of the image; the top and bottom will be cropped. Night, same palette and flat style as the banner.
Scene: <SCENE>
```

| File name | Scene line |
|---|---|
| `event-metal_costs.png` | A warehouse of stacked metal ingots and coils, with a crane lifting a load. Mood: materials getting expensive. |
| `event-microchip.png` | A single large microchip on a circuit board, its traces glowing pale mint. Mood: a breakthrough. |
| `event-streaming.png` | A teenager on a bed wearing headphones, a phone showing a blank music player screen. Mood: music is cheap and everywhere. |
| `event-recession.png` | A city street of closed shops with blank signs in the windows, a few faceless people walking with heads down. Mood: hard times. |

### 9. Celebrities and backdrops (optional)

The celebrity icons, the skyline billboards and the company-creation banner already sit close to the
banner's style. Redo them only if they look out of place next to the new set.

## Shipping each set

When a set arrives Claude will:
1. Check each file is what it looks like: real magenta, no checkerboard, no stray colours outside the palette.
2. Remove the magenta, slice the set by script (`tools/`), and write it over the existing file names.
   The names don't change, so no firm's saved icon breaks and no database migration is needed
   (business-sim lesson 8).
3. Rebuild the dark-ink badge copies (`badges-ink/`) from the new badges by script. They no longer
   need a separate delivery.
4. Screenshot the pages that show the set and check them before committing.
