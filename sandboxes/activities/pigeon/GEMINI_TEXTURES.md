# Pigeon textures: 123 prompts for Gemini

Each prompt makes one sheet with a **3x3 grid of nine variants**, so 123 sheets give 1107 textures. The bird sampler will pick a cell at random for every feather, patch and stain, so the nine variants multiply on top of the variations the pigeon builder already makes (class, size, shape, colour, pattern, wear).

## How to use

1. Paste one prompt block at a time. Every block is complete on its own.
2. Ask for the largest square size on offer (4096x4096 if you can get it, 2048x2048 at least).
3. Save each sheet as PNG, not JPG, under the name in the heading: `sandboxes/activities/pigeon/textures/<name>.png`.
4. Do not crop, cut up or resize the sheets.
5. The order is up to you. If you want to stop early, do the starred ones (★) first: they change the look the most.

The current pigeon paints all its textures in code, so a missing sheet breaks nothing. The sheets are not connected yet; that is done once they are in the folder.

## Check each sheet before saving

- Exactly 3 rows and 3 columns, equal cells, no lines between them.
- Masks and height maps are really grey, not tinted.
- "Seamless" sheets have texture right up to every cell edge, with no dark corners and no object in the middle.
- "Object" sheets have one object per cell, not touching the edge, on a flat background.
- No letters or numbers anywhere.

If a sheet fails, reply in the same Gemini chat with one of these:

```
Keep everything, but make it an exact 3x3 grid of equal square cells with no lines or gaps between them.
```

```
Make it strictly greyscale and remove all lighting and shadows. It is a mask, not a photo.
```

```
The cells must tile. Continue the pattern evenly through all four edges of every cell, with no darker borders and no centred object.
```

```
The nine cells look too similar. Keep the scale and brightness, but make each one a clearly different variant.
```

Small seams are fine. Image models rarely make perfect ones, so the edges are to be blended when the sheets are loaded.

## How the sheets fit the model

| Kind | What it is | How the model uses it |
|---|---|---|
| Seamless mask | greyscale | repeated over the surface, tinted in code |
| Seamless height map | greyscale | repeated over the surface, turned into bumps |
| Seamless colour | colour | repeated over the surface with its own colour |
| Feather mask | greyscale | one cell per feather: bottom = quill, top = tip |
| Feather height map | greyscale | same, turned into bumps |
| Shape mask | greyscale | one cell used once as a cut-out or stamp |
| Body mask | greyscale | one cell stretched over half the body, see below |
| Colour object on magenta | colour | one cell per object, magenta removed |
| Colour object on green | colour | one cell per object, green removed |

Body masks use the model's own body layout, half a bird unrolled:

```
        back                      throat / belly
 100% +----------------------------------+  base of the beak
      |  HEAD            (eye 80%)       |
  63% +----------------------------------+
      |  NECK            green / purple  |
  40% +----------------------------------+
      |  BACK (under     BREAST, BELLY   |
  18% |  the wings)                      |
      |  RUMP            UNDER TAIL      |
   0% +----------------------------------+  root of the tail
```

## Contents

- **Feather shapes** (11): ★`f_primary`, `f_secondary`, ★`f_tail`, ★`f_covert`, `f_body`, `f_scapular`, `f_alula`, `f_down`, `f_crest`, `f_muff`, `f_pin`
- **Feather damage** (6): ★`d_frayed`, `d_split`, ★`d_broken`, `d_holes`, `d_stress`, `d_chewed`
- **Feather detail** (9): ★`n_barbs`, `n_barbs_loose`, `n_shaft`, ★`n_feather_relief`, ★`n_plumage`, `n_plumage_ruffled`, ★`n_neck`, `n_head`, `n_mottle`
- **Colour patterns on single feathers** (8): ★`p_bar`, ★`p_checker`, `p_tcheck`, `p_lace`, `p_tailband`, `p_flightfade`, `p_grizzle`, `p_splash`
- **Markings on the whole body** (10): ★`b_pied`, `b_head`, `b_neck_shine`, `b_shine_split`, `b_collar`, `b_woodpatch`, `b_breast`, `b_rump`, `b_magpie`, `b_young`
- **Bald, sick and injured** (7): ★`w_bald`, ★`w_skin`, `w_scar`, `w_scab`, `w_warts`, `w_fluffloss`, `w_wingstump`
- **Dirt and stains** (17): ★`s_grime`, `s_soot`, `s_dust`, ★`s_mud`, `s_mud_relief`, `s_wet`, `s_oil`, ★`s_poop`, `s_grease`, `s_ajvar`, `s_coffee`, `s_paint`, `s_rust`, `s_mould`, `s_burn`, `s_gum`, `s_poopcolour`
- **Legs, feet and claws** (12): ★`l_scales`, `l_cobble`, `l_pads`, ★`l_colour`, `l_mites`, `l_cracks`, `l_dirt`, ★`l_stub`, `l_stubskin`, `l_string`, `l_claw`, `l_ring`
- **Beak, cere and eyes** (12): ★`h_beak`, `h_beakcolour`, `h_beakshape`, `h_beakcrust`, ★`h_cere`, `h_cerecolour`, ★`h_eye`, `h_iris`, `h_cloudy`, `h_eyering`, `h_bloodshot`, `h_mouth`
- **Food** (9): `o_seeds`, `o_seeds_big`, `o_crumbs`, `o_street`, `o_worms`, `o_insects`, `o_larvae`, `o_greens`, `o_grit`
- **Nests** (6): `t_twigs`, `t_junk`, `t_luxury`, `t_scrappy`, `t_woven`, `t_lining`
- **Eggs and chicks** (8): ★`e_shape`, ★`e_shell`, `e_relief`, `e_dud`, `e_cracks`, `e_pieces`, `e_chickdown`, `e_chickskin`
- **Droppings, air and ground** (8): `x_splat`, `x_splatwall`, `x_footprint`, `x_wingprint`, `x_dustpuff`, `x_splash`, `x_feathers`, `x_ground`


# Feather shapes

White silhouette with the real torn or whole outline. The model has a separate bone for each of these feathers, so one cell becomes one feather.

## 1. f_primary ★

**Feather mask.** For the ten long wing-tip feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a feral pigeon primary flight feather, long and narrow, about 7 times longer than wide, narrow vane on the left, wide vane on the right, gently curved, white. The nine cells, left to right, top to bottom: 1) outermost, narrowest, pointed tip; 2) second, slight notch on the narrow side; 3) third, longest; 4) fourth, rounder tip; 5) fifth, broader; 6) sixth, short and broad; 7) innermost, blunt tip; 8) freshly moulted, perfect edge; 9) slightly worn, tiny nicks.
```

## 2. f_secondary

**Feather mask.** For the inner flight feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon secondary flight feather, about 4 times longer than wide, broad blunt tip, white. The nine cells, left to right, top to bottom: 1) outer, slightly pointed; 2) middle, square tip; 3) inner, round tip; 4) gently curved left; 5) gently curved right; 6) broad; 7) slim; 8) tertial, wide and soft; 9) one small barb split.
```

## 3. f_tail ★

**Feather mask.** For the twelve tail feathers and the 28 of the fantail.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon tail feather, straight, about 5 times longer than wide, rounded square tip, white. The nine cells, left to right, top to bottom: 1) central, symmetrical; 2) second pair; 3) third pair; 4) fourth pair; 5) fifth pair; 6) outermost, one narrow vane; 7) fantail breed, wide frilled tip; 8) young bird, narrower; 9) slightly worn tip.
```

## 4. f_covert ★

**Feather mask.** For rows of wing coverts.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon wing covert feather, about 1.6 times longer than wide, round tip, fluffy at the bottom, white. The nine cells, left to right, top to bottom: 1) large greater covert; 2) medium median covert; 3) small lesser covert; 4) nearly round; 5) slightly pointed; 6) leaning left; 7) leaning right; 8) loose soft edge; 9) tight crisp edge.
```

## 5. f_body

**Feather mask.** For loose breast, belly and back feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a small pigeon contour feather, broad and round with downy lower half, white. The nine cells, left to right, top to bottom: 1) breast; 2) belly, very downy; 3) back; 4) rump; 5) neck, narrow with split tip; 6) throat, tiny; 7) flank, long and soft; 8) thigh; 9) under-tail.
```

## 6. f_scapular

**Feather mask.** For shoulder feathers over the wing root.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon scapular feather, broad oval, about 2 times longer than wide, white. The nine cells, left to right, top to bottom: 1) long; 2) short; 3) wide; 4) slim; 5) curved left; 6) curved right; 7) pointed; 8) blunt; 9) soft downy base.
```

## 7. f_alula

**Feather mask.** For the thumb feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon alula feather, short, stiff, narrow and slightly sickle-shaped, white. The nine cells, left to right, top to bottom: 1) longest; 2) middle; 3) shortest; 4) strong curve; 5) almost straight; 6) pointed; 7) blunt; 8) narrow; 9) wide.
```

## 8. f_down

**Feather mask.** For puffed birds, chicks, feathers in the air.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a single pigeon down plume with fine loose threads from a very short shaft, white threads fading to grey at the ends. The nine cells, left to right, top to bottom: 1) round puff; 2) tall wisp; 3) fan; 4) sparse; 5) dense; 6) wind-blown left; 7) wind-blown right; 8) tiny; 9) tangled.
```

## 9. f_crest

**Feather mask.** For tufts and shell crests.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon crest feather, narrow and curled, white. The nine cells, left to right, top to bottom: 1) pointed tuft; 2) shell crest, broad; 3) rosette curl; 4) strong curl left; 5) strong curl right; 6) twisted; 7) short; 8) long; 9) split tip.
```

## 10. f_muff

**Feather mask.** For feather-footed birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a stiff foot feather of a muffed pigeon, white. The nine cells, left to right, top to bottom: 1) long outer toe feather; 2) medium; 3) short; 4) curved left; 5) curved right; 6) wide; 7) narrow; 8) worn by the ground; 9) ragged tip.
```

## 11. f_pin

**Feather mask.** For new feathers growing in.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon pin feather: a closed waxy sheath at the bottom with a small brush of feather opening at the top, white feather, mid-grey sheath. The nine cells, left to right, top to bottom: 1) fully closed; 2) just opening; 3) quarter open; 4) half open; 5) three quarters open; 6) thick; 7) thin; 8) crooked; 9) flaking sheath.
```


# Feather damage

Whole feathers in white with the damage cut out in black. For the scruffy birds.

## 12. d_frayed ★

**Feather mask.** For frayed edges.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon flight feather, about 5 times longer than wide, whose edges are frayed, barbs loose and uneven. The nine cells, left to right, top to bottom: 1) light fray; 2) medium; 3) heavy; 4) only the left edge; 5) only the right edge; 6) only the tip; 7) comb-like gaps; 8) fuzzy all over; 9) almost no vane left near the tip.
```

## 13. d_split

**Feather mask.** For split vanes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon flight feather with V-shaped black splits running from the edge to the shaft. The nine cells, left to right, top to bottom: 1) one split; 2) two splits; 3) three splits; 4) many small splits; 5) one very wide split; 6) splits only on the left; 7) splits only on the right; 8) split near the tip; 9) split near the base.
```

## 14. d_broken ★

**Feather mask.** For snapped feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon flight feather that has been broken. The nine cells, left to right, top to bottom: 1) tip snapped off square; 2) tip snapped diagonally; 3) half missing; 4) bent shaft with a kink; 5) only a third left; 6) bare shaft sticking out above the vane; 7) one vane torn off; 8) crushed middle; 9) stump with splinters.
```

## 15. d_holes

**Feather mask.** For mite and louse holes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon flight feather with small round black holes eaten by feather lice. The nine cells, left to right, top to bottom: 1) five holes; 2) ten holes; 3) twenty holes; 4) holes along the shaft; 5) holes along the edge; 6) holes in lines; 7) large ragged holes; 8) pin-sized holes; 9) holes joined into gaps.
```

## 16. d_stress

**Feather mask.** For hunger bars.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon flight feather crossed by thin darker grey stress bars at right angles to the shaft. The nine cells, left to right, top to bottom: 1) one bar; 2) two bars; 3) three bars; 4) many fine bars; 5) wide bars; 6) faint bars; 7) bars with missing barbs; 8) uneven bars; 9) bars only near the tip.
```

## 17. d_chewed

**Feather mask.** For cat and hawk victims.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a white pigeon feather after an attack by a cat or a hawk. The nine cells, left to right, top to bottom: 1) bite notch on the left; 2) bite notch on the right; 3) tooth punctures; 4) claw rip along the shaft; 5) tip shredded; 6) middle shredded; 7) twisted flat; 8) matted and stuck together; 9) nearly bare quill.
```


# Feather detail

Fine structure that gets multiplied over any feather, whatever its colour.

## 18. n_barbs ★

**Seamless height map.** For close-up of every big feather.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: parallel feather barbs of a pigeon flight feather, all running diagonally from lower left to upper right at 45 degrees, hair-fine and tightly zipped. The nine cells, left to right, top to bottom: 1) very regular; 2) slightly wavy; 3) fine; 4) coarse; 5) a few open gaps; 6) soft; 7) crisp; 8) slightly ruffled; 9) tiny crossing barbules visible.
```

## 19. n_barbs_loose

**Seamless height map.** For downy feather bases.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: loose fluffy pigeon down seen very close. The nine cells, left to right, top to bottom: 1) dense; 2) airy; 3) curly; 4) straight threads; 5) clumped; 6) silky; 7) tangled; 8) fine; 9) coarse.
```

## 20. n_shaft

**Feather height map.** For the shaft of flight and tail feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, the background is pure black. No lighting, highlights or shadows. Subject: a pigeon feather shaft alone, a tapering rod, thick at the bottom, hair-thin at the top, round in cross-section, no vanes. The nine cells, left to right, top to bottom: 1) straight; 2) curved left; 3) curved right; 4) grooved; 5) thick; 6) thin; 7) slightly kinked; 8) flat; 9) with small nodes.
```

## 21. n_feather_relief ★

**Feather height map.** For relief of one whole feather.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, the background is pure black. No lighting, highlights or shadows. Subject: relief of a complete pigeon covert feather with raised shaft, fine diagonal barbs and slightly lowered edges. The nine cells, left to right, top to bottom: 1) clean; 2) domed; 3) flat; 4) cupped; 5) soft base; 6) strong shaft; 7) weak shaft; 8) light ruffle; 9) wavy edge.
```

## 22. n_plumage ★

**Seamless height map.** For breast and belly seen from close up.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: overlapping small pigeon breast feathers, all pointing down, with soft blended edges like combed fur, very low contrast, never like fish scales or roof tiles. The nine cells, left to right, top to bottom: 1) smooth; 2) slightly fluffed; 3) fine; 4) larger; 5) a few raised tips; 6) wind-combed; 7) soft partings; 8) dense; 9) silky.
```

## 23. n_plumage_ruffled

**Seamless height map.** For ruffled and sick birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: ruffled pigeon body feathers sticking up in messy clumps, all roughly pointing down. The nine cells, left to right, top to bottom: 1) light ruffle; 2) medium; 3) heavy; 4) wet clumps; 5) partings with gaps; 6) spiky; 7) twisted; 8) after a fight; 9) just shaken.
```

## 24. n_neck ★

**Seamless height map.** For the shiny neck.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: narrow pigeon neck feathers with slightly split tips, hanging down in soft strands. The nine cells, left to right, top to bottom: 1) tight; 2) loose; 3) fine; 4) coarse; 5) parted; 6) stretched; 7) bunched; 8) silky; 9) slightly wet.
```

## 25. n_head

**Seamless height map.** For head and face.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: tiny velvety pigeon head feathers, very short and smooth, low contrast. The nine cells, left to right, top to bottom: 1) velvet; 2) fine grain; 3) slightly longer; 4) swirl-free soft flow downwards; 5) dense; 6) sparse; 7) combed; 8) fluffy; 9) worn.
```

## 26. n_mottle

**Seamless mask.** For small natural colour differences between feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: soft feather-sized cloudy variation around mid grey, no pure white or black. The nine cells, left to right, top to bottom: 1) fine; 2) medium; 3) large; 4) streaky downwards; 5) speckled; 6) cloudy; 7) soft bands; 8) grainy; 9) very faint.
```


# Colour patterns on single feathers

White means the dark (or lace, or white) pigment goes here. The game picks the real colour.

## 27. p_bar ★

**Feather mask.** For the two wing bars of the city blue-bar.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon wing covert, dark grey silhouette, with a pure white band across it just below the tip. The nine cells, left to right, top to bottom: 1) wide band; 2) narrow band; 3) soft lower edge; 4) crisp; 5) slightly slanted left; 6) slanted right; 7) broken in the middle; 8) curved; 9) band reaching the tip.
```

## 28. p_checker ★

**Feather mask.** For checker birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon wing covert, dark grey silhouette, with two pure white patches at the left and right of the tip, leaving a dark wedge along the shaft. The nine cells, left to right, top to bottom: 1) large patches; 2) small; 3) triangles; 4) rounded; 5) uneven; 6) soft; 7) crisp; 8) almost joined; 9) only one side strong.
```

## 29. p_tcheck

**Feather mask.** For dark checker birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon wing covert, dark grey silhouette, almost fully white except two small dark notches near the edges. The nine cells, left to right, top to bottom: 1) small notches; 2) tiny notches; 3) long notches; 4) one notch; 5) soft; 6) crisp; 7) low notches; 8) high notches; 9) barely visible.
```

## 30. p_lace

**Feather mask.** For laced wings and the turtle dove.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon wing covert, dark grey silhouette, with a pure white border line along its whole edge. The nine cells, left to right, top to bottom: 1) thin; 2) medium; 3) thick; 4) thicker at the tip; 5) soft inner edge; 6) crisp; 7) broken line; 8) double line; 9) worn line.
```

## 31. p_tailband

**Feather mask.** For the dark band near the tail tip.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon tail feather, dark grey silhouette, with a wide pure white band at about 80 percent of its height and a thin grey strip above it. The nine cells, left to right, top to bottom: 1) wide; 2) narrow; 3) soft; 4) crisp; 5) curved; 6) slanted left; 7) slanted right; 8) double; 9) mottled.
```

## 32. p_flightfade

**Feather mask.** For wing tips that darken outwards.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon primary feather, dark grey silhouette, with a smooth brightening to white toward the tip and along the left edge. The nine cells, left to right, top to bottom: 1) gentle; 2) strong; 3) tip only; 4) edge only; 5) streaked; 6) soft mottling; 7) late fade; 8) early fade; 9) even.
```

## 33. p_grizzle

**Feather mask.** For grizzled birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon covert, dark grey silhouette, peppered with fine white flecks along the barbs. The nine cells, left to right, top to bottom: 1) light pepper; 2) medium; 3) heavy; 4) tip only; 5) centre only; 6) edges only; 7) streaky; 8) clumped; 9) nearly solid.
```

## 34. p_splash

**Feather mask.** For pied birds, single odd feathers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Each feather stands upright: bare quill end at the bottom centre, tip at the top, shaft running up the middle, seen perfectly flat from above. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a pigeon feather, dark grey silhouette, partly pure white with irregular ink-like borders. The nine cells, left to right, top to bottom: 1) tip white; 2) base white; 3) left half; 4) right half; 5) one spot; 6) several spots; 7) diagonal; 8) marbled; 9) almost all white.
```


# Markings on the whole body

Unrolled half body. See the drawing at the top of this file.

## 35. b_pied ★

**Body mask.** For pied birds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: irregular white patches of a pied street pigeon with ragged feathery borders. The nine cells, left to right, top to bottom: 1) one shoulder patch; 2) scattered splashes; 3) mostly neck; 4) mostly belly; 5) big blotches; 6) fine speckles; 7) half and half; 8) a few single feathers; 9) nearly all white.
```

## 36. b_head

**Body mask.** For white heads, helmets, caps.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: a white marking on the head only, everything below the neck pure black, with a soft feathery border. The nine cells, left to right, top to bottom: 1) full white head; 2) cap above the eye; 3) forehead blaze; 4) cheek patch; 5) chin and throat bib; 6) half head; 7) ring around the eye area; 8) speckled head; 9) cap plus nape stripe.
```

## 37. b_neck_shine

**Body mask.** For green and purple shine.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: the zone of iridescent neck feathers of a pigeon: white across the neck, fading to black at the head and breast. The nine cells, left to right, top to bottom: 1) even; 2) stronger at the front; 3) stronger at the back; 4) two bands; 5) narrow; 6) wide; 7) patchy; 8) mottled; 9) weak.
```

## 38. b_shine_split

**Body mask.** For where green turns to purple.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: the split between two shine colours on the neck: white = green, black = purple, a soft wavy border, everything outside the neck mid grey. The nine cells, left to right, top to bottom: 1) green on top; 2) purple on top; 3) alternating bands; 4) mostly green; 5) mostly purple; 6) diagonal; 7) fine mottling; 8) large cells; 9) sideways gradient.
```

## 39. b_collar

**Body mask.** For collared dove and turtle dove.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: a neck marking at 52 to 57 percent height, on the back and side of the neck only, everything else pure black. The nine cells, left to right, top to bottom: 1) thin half ring; 2) thick half ring; 3) tapered half ring; 4) striped patch of four slanted lines; 5) striped patch of three lines; 6) broken ring; 7) soft ring; 8) short ring; 9) double ring.
```

## 40. b_woodpatch

**Body mask.** For wood pigeon.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: one oval white patch on the side of the neck at 50 percent height, everything else pure black. The nine cells, left to right, top to bottom: 1) large; 2) small; 3) teardrop; 4) soft; 5) crisp; 6) split in two; 7) wide; 8) tall; 9) ragged.
```

## 41. b_breast

**Body mask.** For pink or rusty breast wash.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: a soft wash of colour over the breast and the front of the neck, strongest at 35 percent height near the right edge. The nine cells, left to right, top to bottom: 1) strong; 2) weak; 3) high; 4) low; 5) wide; 6) narrow; 7) mottled; 8) streaked; 9) fading to the flank.
```

## 42. b_rump

**Body mask.** For the pale rump.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: a pale patch on the rump, lower left corner of the cell, everything else pure black. The nine cells, left to right, top to bottom: 1) large; 2) small; 3) soft; 4) crisp; 5) narrow stripe; 6) reaching the back; 7) speckled; 8) uneven; 9) faint.
```

## 43. b_magpie

**Body mask.** For magpie-marked and other fancy breeds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: clean fancy-breed colour blocks with crisp feathery borders. The nine cells, left to right, top to bottom: 1) dark neck and breast, white belly; 2) dark back only; 3) white bib; 4) white belly and rump; 5) dark hood; 6) saddle; 7) white crescent on the breast; 8) dark flank; 9) white from breast down.
```

## 44. b_young

**Body mask.** For fluff left on youngsters.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: leftover yellow baby down poking through young feathers in thin wisps. The nine cells, left to right, top to bottom: 1) head only; 2) neck only; 3) sparse all over; 4) dense on the breast; 5) wisps on the back; 6) flanks; 7) a few single threads; 8) patchy; 9) nearly gone.
```


# Bald, sick and injured

For the wrecks: missing feathers, scars, swellings.

## 45. w_bald ★

**Body mask.** For bald patches.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell is the unrolled skin of one half of a pigeon, not a picture of a bird. Left edge = middle of the back, right edge = middle of the belly and throat. Bottom edge = root of the tail, top edge = base of the beak. From bottom to top: rump up to 18 percent, belly and breast 18 to 40 percent, neck 40 to 63 percent, head 63 to 100 percent, eye at about 80 percent height and 45 percent width. Do not draw an outline, an eye, a beak or a bird shape. The pattern runs off all four edges of its cell. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: areas where all feathers are missing, ragged border with a few single feathers left inside. The nine cells, left to right, top to bottom: 1) side of the neck; 2) whole neck; 3) breast patch; 4) crown of the head; 5) around the eye; 6) back patch; 7) belly strip; 8) many small spots; 9) almost entirely bald.
```

## 46. w_skin ★

**Seamless colour.** For the skin under the bald patches.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: bare pinkish-red pigeon skin with small raised feather follicles. The nine cells, left to right, top to bottom: 1) pale pink; 2) reddish; 3) greyish; 4) dry and flaky; 5) goose-bumped; 6) wrinkled; 7) with fine veins; 8) with short stubble quills; 9) slightly scabbed.
```

## 47. w_scar

**Shape mask.** For old scars.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a healed scar line on skin seen from above, running from bottom to top, white. The nine cells, left to right, top to bottom: 1) straight; 2) curved; 3) forked; 4) with stitch-like cross marks; 5) wide in the middle; 6) jagged; 7) two parallel claw lines; 8) three parallel claw lines; 9) round puncture.
```

## 48. w_scab

**Seamless colour.** For fresh healing wounds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: dry dark brown scab over pigeon skin, not bloody. The nine cells, left to right, top to bottom: 1) thick; 2) thin; 3) cracked; 4) peeling edge; 5) dotted; 6) crusty; 7) smooth; 8) old and pale; 9) patchy.
```

## 49. w_warts

**Seamless height map.** For bumps around the eye and beak.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: clusters of small round wart-like bumps. The nine cells, left to right, top to bottom: 1) few; 2) many; 3) tiny; 4) large; 5) flat; 6) tall; 7) merged; 8) scattered; 9) cauliflower-like.
```

## 50. w_fluffloss

**Seamless mask.** For thin plumage.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: thinning plumage where skin shows through, white = skin. The nine cells, left to right, top to bottom: 1) barely thin; 2) light; 3) medium; 4) heavy; 5) streaky; 6) spotted; 7) parted lines; 8) moth-eaten; 9) threadbare.
```

## 51. w_wingstump

**Shape mask.** For a bird with half a wing.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon wing that lost its outer half, spread flat, shoulder at the bottom, white. The nine cells, left to right, top to bottom: 1) healed round end; 2) ragged end; 3) three short primaries left; 4) only secondaries left; 5) bare elbow stub; 6) uneven regrowth; 7) one long feather left; 8) frayed fan; 9) clipped straight.
```


# Dirt and stains

Skopje does this to everyone.

## 52. s_grime ★

**Seamless mask.** For general city grime.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: uneven greasy city grime. The nine cells, left to right, top to bottom: 1) thin film; 2) patchy; 3) streaks downwards; 4) heavy; 5) fine dots; 6) smudges; 7) finger-like runs; 8) cloudy; 9) edges darker.
```

## 53. s_soot

**Seamless mask.** For exhaust and chimney soot.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: fine black soot dust settled unevenly. The nine cells, left to right, top to bottom: 1) fine; 2) coarse; 3) clumped; 4) smeared; 5) powdery; 6) drifts; 7) dense; 8) light; 9) streaked.
```

## 54. s_dust

**Seamless mask.** For dry dust.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: dry pale street dust. The nine cells, left to right, top to bottom: 1) thin; 2) thick; 3) with wiped marks; 4) grainy; 5) soft drifts; 6) dotted; 7) streaked; 8) patchy; 9) cracked film.
```

## 55. s_mud ★

**Seamless mask.** For mud splashes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: splashed mud: drops, runs and spatter of very different sizes, white = mud. The nine cells, left to right, top to bottom: 1) fine spray; 2) large drops; 3) runs downwards; 4) heavy; 5) mixed; 6) dried and cracked; 7) smeared; 8) side splash; 9) few drops.
```

## 56. s_mud_relief

**Seamless height map.** For thick dried mud.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: dried cracked mud. The nine cells, left to right, top to bottom: 1) fine cracks; 2) large plates; 3) curled edges; 4) crumbly; 5) smooth; 6) with grit; 7) half dry; 8) pitted; 9) footprint-like dents.
```

## 57. s_wet

**Seamless mask.** For rain and puddle water.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: damp patches with soft edges where water soaked in. The nine cells, left to right, top to bottom: 1) few; 2) many; 3) drips; 4) tide lines; 5) large; 6) small; 7) streaks; 8) beads of water; 9) nearly soaked.
```

## 58. s_oil

**Seamless mask.** For engine oil from a parking spot.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: engine oil stains with crisp thick centres and thin soaked edges. The nine cells, left to right, top to bottom: 1) round blots; 2) runs; 3) smears; 4) drops; 5) large pool edge; 6) tyre-like marks; 7) thin film; 8) thick; 9) spatter.
```

## 59. s_poop ★

**Seamless mask.** For droppings landed on the bird.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: bird droppings splats with thin runs, white = dropping, small grey core. The nine cells, left to right, top to bottom: 1) small splats; 2) long runs; 3) big splats; 4) spatter; 5) double hits; 6) dry and flaked; 7) thin; 8) star shapes; 9) mixed.
```

## 60. s_grease

**Seamless mask.** For burek grease.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: translucent grease spots. The nine cells, left to right, top to bottom: 1) small; 2) large; 3) merged; 4) fingerprints; 5) rings; 6) smears; 7) dotted; 8) soft; 9) crisp.
```

## 61. s_ajvar

**Seamless mask.** For ajvar on the breast.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: thick smeared red pepper spread with lumps, white = thick. The nine cells, left to right, top to bottom: 1) smear; 2) dabs; 3) drips; 4) lumps; 5) spoon stroke; 6) splash; 7) thin film; 8) streaks; 9) bitten edge.
```

## 62. s_coffee

**Seamless mask.** For coffee splashes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: coffee stains with darker rims. The nine cells, left to right, top to bottom: 1) cup ring pieces; 2) drops; 3) splash; 4) runs; 5) overlapping; 6) pale; 7) strong rim; 8) speckle; 9) pool edge.
```

## 63. s_paint

**Seamless mask.** For facade paint.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: wall paint spatter, crisp opaque blobs and thin threads. The nine cells, left to right, top to bottom: 1) fine spray; 2) large blobs; 3) threads; 4) roller marks; 5) drips; 6) mixed; 7) few; 8) dense; 9) cracked.
```

## 64. s_rust

**Seamless mask.** For rust from railings.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: rust stains rubbed off a railing, vertical streaks. The nine cells, left to right, top to bottom: 1) thin streaks; 2) wide; 3) grainy; 4) spots; 5) cloudy; 6) heavy; 7) light; 8) broken streaks; 9) runs.
```

## 65. s_mould

**Seamless mask.** For green algae tint.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: thin algae film growing in patches. The nine cells, left to right, top to bottom: 1) spots; 2) patches; 3) film; 4) edges; 5) dots; 6) branching; 7) cloudy; 8) dense; 9) sparse.
```

## 66. s_burn

**Shape mask.** For cigarette burn.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a small burn hole in feathers with an irregular singed rim, white centre fading out through grey. The nine cells, left to right, top to bottom: 1) round; 2) oval; 3) double; 4) ragged; 5) small; 6) large; 7) long scorch; 8) soft; 9) crisp.
```

## 67. s_gum

**Shape mask.** For chewing gum.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a flattened blob of old chewing gum, white. The nine cells, left to right, top to bottom: 1) round; 2) stretched; 3) stringy; 4) stepped on; 5) folded; 6) small; 7) large; 8) torn; 9) with thread tails.
```

## 68. s_poopcolour

**Seamless colour.** For colour for all droppings.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: dried pigeon droppings, chalk white with dark olive and brown marbling. The nine cells, left to right, top to bottom: 1) mostly white; 2) marbled; 3) greenish; 4) dark core; 5) chalky; 6) glossy fresh; 7) cracked; 8) seedy; 9) yellowish.
```


# Legs, feet and claws

Mapped around the leg and along each toe. Up in the cell = toward the claw.

## 69. l_scales ★

**Seamless height map.** For front of legs and tops of toes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: pigeon leg scales: one column of wide overlapping horizontal plates in the middle with smaller plates on both sides. The nine cells, left to right, top to bottom: 1) regular; 2) slightly uneven; 3) narrow plates; 4) wide plates; 5) worn smooth; 6) deep gaps; 7) rounded; 8) angular; 9) split plates.
```

## 70. l_cobble

**Seamless height map.** For back of legs and undersides.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: small rounded pebble-like bird skin. The nine cells, left to right, top to bottom: 1) fine; 2) medium; 3) coarse; 4) flat; 5) domed; 6) stretched; 7) wrinkled; 8) dense; 9) irregular.
```

## 71. l_pads

**Seamless height map.** For toe pads.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: soft wrinkled bird toe pads seen from below with fine papillae. The nine cells, left to right, top to bottom: 1) smooth; 2) wrinkled; 3) worn; 4) plump; 5) cracked; 6) fine grain; 7) coarse grain; 8) flattened; 9) creased across.
```

## 72. l_colour ★

**Seamless colour.** For leg colour variation.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: the skin of a pigeon leg, dull raspberry red with natural variation between scales, never bright orange. The nine cells, left to right, top to bottom: 1) pinkish; 2) deep red; 3) purplish; 4) greyish red; 5) pale; 6) dusty; 7) darker gaps; 8) white-edged scales; 9) mottled.
```

## 73. l_mites

**Seamless height map.** For scaly leg mites.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: crusty lifted leg scales caused by scaly leg mites. The nine cells, left to right, top to bottom: 1) early; 2) medium; 3) heavy; 4) flaky; 5) honeycombed; 6) lumpy; 7) one-sided; 8) peeling; 9) chalky.
```

## 74. l_cracks

**Seamless mask.** For cracked foot skin.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: thin branching cracks in dry foot skin, white = crack. The nine cells, left to right, top to bottom: 1) few; 2) many; 3) deep; 4) fine; 5) across; 6) along; 7) net-like; 8) at the joints; 9) bleeding edge.
```

## 75. l_dirt

**Seamless mask.** For dirty feet.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: dirt packed between scales, white = dirt. The nine cells, left to right, top to bottom: 1) gaps only; 2) heavy; 3) toes only; 4) patchy; 5) dried mud; 6) soot; 7) smeared; 8) dotted; 9) worn off on top.
```

## 76. l_stub ★

**Shape mask.** For toes lost to string.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the silhouette of a pigeon foot seen from above, leg at the bottom, three toes forward and one back, white. The nine cells, left to right, top to bottom: 1) healthy; 2) one toe half missing; 3) one toe gone; 4) two toes gone; 5) all front toes stubs; 6) only a round stub foot; 7) twisted toe; 8) swollen ball foot; 9) claws missing.
```

## 77. l_stubskin

**Seamless colour.** For the healed end of a stump.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: healed smooth scarred pigeon skin at the end of a lost toe. The nine cells, left to right, top to bottom: 1) smooth pink; 2) grey callus; 3) wrinkled; 4) shiny; 5) scabby; 6) cracked; 7) knobbly; 8) pale; 9) purplish.
```

## 78. l_string

**Colour object on magenta.** For string and hair tangled on feet.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a tangled loop of dirty thread seen from above. The nine cells, left to right, top to bottom: 1) grey thread; 2) human hair; 3) blue nylon line; 4) red wool; 5) fishing line; 6) black thread; 7) plastic strip; 8) several colours; 9) tight knot.
```

## 79. l_claw

**Seamless height map.** For claw surface.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: horn of a bird claw with fine lengthwise grooves. The nine cells, left to right, top to bottom: 1) smooth; 2) grooved; 3) chipped; 4) layered; 5) worn; 6) pitted; 7) polished; 8) split; 9) rough.
```

## 80. l_ring

**Seamless colour.** For leg rings.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: the painted metal surface of a pigeon leg ring, neutral light grey so it can be tinted. The nine cells, left to right, top to bottom: 1) clean; 2) scratched; 3) dull; 4) pitted; 5) worn edge; 6) rusty spots; 7) brushed; 8) dented; 9) flaking paint.
```


# Beak, cere and eyes

The face is what people look at.

## 81. h_beak ★

**Seamless height map.** For beak surface.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: horn of a pigeon beak with fine lengthwise growth lines. The nine cells, left to right, top to bottom: 1) smooth; 2) fine lines; 3) worn; 4) scratched; 5) flaky; 6) pitted; 7) layered; 8) chipped; 9) polished.
```

## 82. h_beakcolour

**Seamless colour.** For beak colours, discoloured beaks.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: surface of a pigeon beak, close up. The nine cells, left to right, top to bottom: 1) slate black; 2) horn; 3) pinkish; 4) yellowish; 5) streaked black and horn; 6) pale and chalky; 7) stained brown; 8) blotchy; 9) greenish discoloured.
```

## 83. h_beakshape

**Shape mask.** For bad beaks.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the side silhouette of a pigeon beak pointing up, base at the bottom, white. The nine cells, left to right, top to bottom: 1) normal; 2) long overgrown hook; 3) crossed tips; 4) broken upper half; 5) broken lower half; 6) short stub; 7) bent left; 8) split tip; 9) chipped edges.
```

## 84. h_beakcrust

**Seamless mask.** For food and dirt on the beak.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: dried food crust, white = crust. The nine cells, left to right, top to bottom: 1) crumbs; 2) film; 3) lumps; 4) at the edges; 5) flaking; 6) dots; 7) smear; 8) heavy; 9) thin.
```

## 85. h_cere ★

**Seamless height map.** For the white bump over the beak.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: the powdery wrinkled skin of a pigeon cere. The nine cells, left to right, top to bottom: 1) smooth; 2) wrinkled; 3) cauliflower-like; 4) lumpy; 5) fine grain; 6) cracked; 7) peeling; 8) swollen; 9) worn.
```

## 86. h_cerecolour

**Seamless colour.** For cere colour.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: the powdery skin of a pigeon cere. The nine cells, left to right, top to bottom: 1) chalk white; 2) pinkish white; 3) grey; 4) yellow-stained; 5) dirty; 6) flaking; 7) youngster grey-brown; 8) reddish; 9) blotchy.
```

## 87. h_eye ★

**Colour object on magenta.** For the eye itself.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a pigeon eye as a perfectly round flat disc seen straight from the front: round black pupil in the exact centre at 40 percent of the diameter, iris, thin dark outer rim, no reflections, no eyelid. The nine cells, left to right, top to bottom: 1) orange; 2) deep red; 3) yellow; 4) pearl white; 5) brown youngster; 6) dark bull eye; 7) orange with yellow inner ring; 8) speckled red; 9) split two-colour.
```

## 88. h_iris

**Seamless mask.** For iris fibres.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: fine radial-looking fibres and blood vessels of a pigeon iris, drawn as straight vertical threads. The nine cells, left to right, top to bottom: 1) fine; 2) coarse; 3) branched; 4) speckled; 5) dense; 6) sparse; 7) wavy; 8) banded; 9) grainy.
```

## 89. h_cloudy

**Shape mask.** For cataract and clouded eyes.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the cloud inside an ill eye as a round disc, white = cloudy. The nine cells, left to right, top to bottom: 1) thin veil; 2) dense centre; 3) half covered; 4) full; 5) star-shaped; 6) speckled; 7) ring; 8) crescent; 9) patchy.
```

## 90. h_eyering

**Seamless height map.** For skin around the eye.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: bare wrinkled skin around a pigeon eye with fine concentric folds drawn as horizontal lines. The nine cells, left to right, top to bottom: 1) fine; 2) deep; 3) smooth; 4) pebbled; 5) swollen; 6) dry; 7) flaky; 8) warty; 9) tight.
```

## 91. h_bloodshot

**Seamless mask.** For bloodshot ring.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: thin branching blood vessels, white = vessel. The nine cells, left to right, top to bottom: 1) few; 2) many; 3) fine; 4) thick; 5) branching; 6) blotchy; 7) net-like; 8) one side; 9) faint.
```

## 92. h_mouth

**Seamless colour.** For inside of the beak and tongue.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: moist pink inside of a bird mouth. The nine cells, left to right, top to bottom: 1) pink; 2) pale; 3) reddish; 4) greyish; 5) ridged; 6) smooth; 7) tongue tip; 8) speckled; 9) dark-edged.
```


# Food

For pecking, tossing, feeding and hunting. Colour objects.

## 93. o_seeds

**Colour object on magenta.** For small seeds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single seed seen from above. The nine cells, left to right, top to bottom: 1) wheat; 2) barley; 3) millet; 4) hemp; 5) rapeseed; 6) rice; 7) oat; 8) lentil; 9) sorghum.
```

## 94. o_seeds_big

**Colour object on magenta.** For large seeds and nuts.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single seed or nut seen from above. The nine cells, left to right, top to bottom: 1) striped sunflower seed; 2) black sunflower seed; 3) pumpkin seed; 4) corn kernel; 5) split pea; 6) chickpea; 7) peanut in shell; 8) peanut kernel; 9) popcorn.
```

## 95. o_crumbs

**Colour object on magenta.** For bakery leftovers.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a small torn crumb or piece of food. The nine cells, left to right, top to bottom: 1) white bread; 2) bread crust; 3) sesame ring piece; 4) burek flake with cheese; 5) burek flake with meat; 6) pizza crust; 7) cracker; 8) cookie; 9) cooked rice clump.
```

## 96. o_street

**Colour object on magenta.** For street food finds.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a piece of dropped street food seen from above. The nine cells, left to right, top to bottom: 1) french fry; 2) crisp; 3) bean; 4) tomato slice; 5) pepper strip; 6) cheese cube; 7) pasta; 8) half a cherry; 9) apple core.
```

## 97. o_worms

**Colour object on green.** For worms.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure green, #00FF00, with no gradient, no shadow and no green spill on the object. Subject: a single worm lying in a loose curve. The nine cells, left to right, top to bottom: 1) earthworm; 2) thin red worm; 3) fat pale grub; 4) curled earthworm; 5) stretched earthworm; 6) mealworm; 7) muddy worm; 8) two-tone worm; 9) tiny worm.
```

## 98. o_insects

**Colour object on magenta.** For insects.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single insect seen from above, legs visible. The nine cells, left to right, top to bottom: 1) ant; 2) fly; 3) small beetle; 4) ladybird; 5) moth; 6) grasshopper; 7) cricket; 8) aphid; 9) woodlouse.
```

## 99. o_larvae

**Colour object on magenta.** For caterpillars and snails.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single small creature seen from above. The nine cells, left to right, top to bottom: 1) green caterpillar; 2) hairy brown caterpillar; 3) striped caterpillar; 4) small snail; 5) snail without shell; 6) larva; 7) spider; 8) centipede; 9) pupa.
```

## 100. o_greens

**Colour object on magenta.** For leaves and berries.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a small plant piece seen from above. The nine cells, left to right, top to bottom: 1) clover leaf; 2) dandelion leaf; 3) grass blade; 4) elderberry; 5) mulberry; 6) linden seed; 7) ivy berry; 8) bud; 9) rose hip.
```

## 101. o_grit

**Colour object on magenta.** For grit for the stomach.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a tiny stone or shell piece. The nine cells, left to right, top to bottom: 1) grey stone; 2) white stone; 3) brown stone; 4) red brick grain; 5) snail shell piece; 6) eggshell piece; 7) sand clump; 8) black asphalt grain; 9) glassy pebble.
```


# Nests

From the scruffy first nest to a palace. Feeds the later nest-building part.

## 102. t_twigs

**Colour object on magenta.** For the building material.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single twig or stalk lying upright. The nine cells, left to right, top to bottom: 1) straight dry twig; 2) forked twig; 3) bent twig; 4) thin straw; 5) pine needle pair; 6) root; 7) grass stem; 8) green twig with a bud; 9) thick stick.
```

## 103. t_junk

**Colour object on magenta.** For what city pigeons really build with.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single small piece of city litter lying flat, no writing or brand marks. The nine cells, left to right, top to bottom: 1) plastic straw; 2) bent wire; 3) cable tie; 4) ice-cream stick; 5) bottle cap; 6) paper strip; 7) rubber band; 8) hair clip; 9) string.
```

## 104. t_luxury

**Colour object on magenta.** For upgrades for a good nest.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a single soft or fancy nest item seen from above. The nine cells, left to right, top to bottom: 1) white feather; 2) grey feather; 3) cotton ball; 4) wool tuft; 5) red ribbon; 6) foil flower; 7) moss clump; 8) daisy; 9) scrap of patterned cloth.
```

## 105. t_scrappy

**Seamless colour.** For floor of a poor nest.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: sparse messy pigeon nest floor on concrete with a few crossing twigs and droppings. The nine cells, left to right, top to bottom: 1) almost empty; 2) five twigs; 3) wire mixed in; 4) wet; 5) dusty; 6) with straws; 7) with a cable; 8) leaning pile; 9) trampled.
```

## 106. t_woven

**Seamless colour.** For walls of a decent nest.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: woven twigs and straw of a good bird nest. The nine cells, left to right, top to bottom: 1) loose; 2) tight; 3) thick twigs; 4) thin twigs; 5) with grass; 6) with roots; 7) with feathers; 8) dark; 9) pale.
```

## 107. t_lining

**Seamless colour.** For lining of a top nest.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: soft bird nest lining. The nine cells, left to right, top to bottom: 1) down feathers; 2) moss; 3) wool; 4) dry grass; 5) cotton; 6) mixed; 7) hair; 8) petals and grass; 9) fine roots.
```


# Eggs and chicks

The better the suitor, the better the egg. Row 1 = poor suitor, row 2 = average, row 3 = top suitor.

## 108. e_shape ★

**Shape mask.** For egg outlines.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the side silhouette of a pigeon egg, narrow end up, white. The nine cells, left to right, top to bottom: 1) poor: small and lopsided; 2) poor: long and thin; 3) poor: dented soft shell; 4) average: slightly small; 5) average: slightly long; 6) average: slightly round; 7) top: perfect oval; 8) top: large perfect oval; 9) top: large and full.
```

## 109. e_shell ★

**Seamless colour.** For egg shell colours.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: the shell surface of a bird egg, no outline of the egg visible. The nine cells, left to right, top to bottom: 1) poor: dull grey, blotchy; 2) poor: yellowed and stained; 3) poor: thin and see-through; 4) average: plain white; 5) average: warm white; 6) average: white with faint pores; 7) top: smooth glossy white; 8) top: pearly with a soft shimmer; 9) top: creamy with fine gold speckles.
```

## 110. e_relief

**Seamless height map.** For egg shell relief.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a height map, not a photo: white is the highest point, black is the lowest, mid grey is the average surface. No lighting, highlights or shadows. Subject: egg shell surface. The nine cells, left to right, top to bottom: 1) poor: wrinkled; 2) poor: rough with chalk lumps; 3) poor: ridged; 4) average: visible pores; 5) average: fine grain; 6) average: light bumps; 7) top: very smooth; 8) top: polished with tiny pores; 9) top: silky.
```

## 111. e_dud

**Seamless colour.** For eggs that never hatch.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: the shell of an old infertile egg. The nine cells, left to right, top to bottom: 1) grey; 2) brown-stained; 3) marbled; 4) mouldy spots; 5) dry and chalky; 6) hairline cracks; 7) greenish; 8) with nest dirt; 9) dark blotches.
```

## 112. e_cracks

**Shape mask.** For hatching.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: egg cracks spreading from one point, white = crack, mid-size to large. The nine cells, left to right, top to bottom: 1) first star crack; 2) short lines; 3) ring starting; 4) half ring; 5) full ring; 6) hole with lines; 7) hole and ring; 8) net of cracks; 9) lid lifting.
```

## 113. e_pieces

**Colour object on magenta.** For empty shells.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: a broken piece of white pigeon egg shell with a thin inner skin. The nine cells, left to right, top to bottom: 1) half shell, wide end; 2) half shell, narrow end; 3) large piece; 4) small piece; 5) curved strip; 6) crushed; 7) two pieces joined; 8) with jagged edge; 9) dirty.
```

## 114. e_chickdown

**Seamless colour.** For newly hatched chicks.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: thin yellow down over pink skin of a newly hatched pigeon. The nine cells, left to right, top to bottom: 1) sparse; 2) dense; 3) damp; 4) dry fluffy; 5) pale; 6) golden; 7) patchy scrawny; 8) long threads; 9) half grown pins.
```

## 115. e_chickskin

**Seamless colour.** For chick skin.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Natural colour, photographic detail, neutral white balance, no baked highlights. Subject: skin of a newly hatched pigeon chick. The nine cells, left to right, top to bottom: 1) pink; 2) greyish pink; 3) dark; 4) wrinkled; 5) with follicles; 6) thin with veins; 7) scrawny and dry; 8) healthy plump; 9) blotchy.
```


# Droppings, air and ground

Everything a pigeon leaves behind.

## 116. x_splat

**Colour object on magenta.** For droppings on the ground.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: one pigeon dropping seen from above, chalk white with a dark olive core. The nine cells, left to right, top to bottom: 1) round; 2) with tail; 3) starburst; 4) coiled; 5) runny; 6) dried and cracked; 7) double; 8) small drip; 9) seeded.
```

## 117. x_splatwall

**Colour object on magenta.** For droppings running down statues and cars.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: one pigeon dropping that ran down a vertical wall, start at the top. The nine cells, left to right, top to bottom: 1) one long run; 2) three runs; 3) short; 4) wide; 5) thin; 6) dried; 7) with drops; 8) forked; 9) heavy.
```

## 118. x_footprint

**Shape mask.** For footprints.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: one footprint of a pigeon, three toes up and one toe down, white. The nine cells, left to right, top to bottom: 1) clean; 2) light; 3) smudged; 4) with claw dots; 5) wet; 6) dusty; 7) half print; 8) with a missing toe; 9) dragged toe.
```

## 119. x_wingprint

**Shape mask.** For the dusty print on a window.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: the ghostly dust print a pigeon leaves on a window glass, wings open, soft grey to white. The nine cells, left to right, top to bottom: 1) full; 2) one wing; 3) blurred; 4) with head; 5) faint; 6) sharp feathers; 7) tilted; 8) double; 9) smeared.
```

## 120. x_dustpuff

**Shape mask.** For landing and take-off.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a soft puff of dust seen from the side, white fading to black. The nine cells, left to right, top to bottom: 1) small; 2) wide; 3) tall; 4) ring; 5) two lobes; 6) thin; 7) dense; 8) drifting left; 9) drifting right.
```

## 121. x_splash

**Shape mask.** For bathing and drinking.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Background is pure black. Subject: a water splash seen from the side, white. The nine cells, left to right, top to bottom: 1) small crown; 2) wide crown; 3) drops; 4) sheet; 5) one-sided left; 6) one-sided right; 7) spray; 8) ripple ring from above; 9) big burst.
```

## 122. x_feathers

**Colour object on magenta.** For feathers lost in a fight or a crash.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Each cell holds exactly one object, centred, filling about 90 percent of the cell height, not touching the cell edge or any neighbour, same orientation in all nine cells. Natural colour, photographic detail, neutral white balance, no baked highlights. Background is one flat pure magenta, #FF00FF, with no gradient, no shadow and no magenta spill on the object. Subject: one loose pigeon feather, slightly curled. The nine cells, left to right, top to bottom: 1) grey breast feather; 2) white down; 3) dark primary; 4) barred covert; 5) broken feather; 6) dirty feather; 7) green neck feather; 8) brown feather; 9) tail feather with dark band.
```

## 123. x_ground

**Seamless mask.** For wear on the ground under a perch.

```
One square image, 1:1, at the largest size you can render. It holds a 3x3 grid of nine equal square cells, three rows of three, each cell exactly one third of the width and height. No gaps, borders, grid lines, frames, numbers, labels, text, logos or watermark. Flat even light, no cast shadows, no perspective, no vignette, sharp focus everywhere. All nine cells show the same subject at the same scale and brightness unless the list below says otherwise, and every cell is a clearly different variant, never a copy, rotation or mirror of another cell. Every cell is a seamless repeating tile: its left edge continues into its right edge and its top edge into its bottom edge, and the pattern keeps the same density right up to all four edges, so any cell can sit next to any other cell and the whole image also repeats. No centred motif, no large landmark that would give the repeat away. Strictly greyscale, no colour tint. This is a mask, not a photo: pure white is where the effect is at full strength, pure black is where there is none, greys are in between. No lighting or shading. Subject: old droppings and dirt under a pigeon perch, white = droppings. The nine cells, left to right, top to bottom: 1) few; 2) dense; 3) streaked; 4) old and faded; 5) fresh; 6) layered; 7) scattered; 8) in a line; 9) washed by rain.
```
