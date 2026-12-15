# Damage number rendering and layout

## WZ assets and digit composition

The renderer reads these nodes from `Effect.wz/BasicEff.img`:

- Normal: `NoRed1` for the first digit and `NoRed0` for remaining digits.
- Critical: `NoCri1` for the first digit and `NoCri0` for remaining digits. The `NoCri1/effect` canvas is drawn behind the first digit when present.

The first digit and later digits use different advances. Later digits alternate a small vertical offset. Canvas origins are used to position glyphs, and the C++ client uses an advance table in `DamageNumber::getadvance()`.

## Multiple hits

`Combat::extract_effects()` in `Gameplay/Combat/Combat.cpp` collects the damage lines for a mob and calls `Combat::place_numbers()`. That method anchors each `DamageNumber` at the mob's head, then moves the next row upward by `DamageNumber::rowheight(critical)`:

- Normal rows: 30 px apart.
- Critical rows: 36 px apart.

This source implements vertical stacking for multiple damage lines. Row 0 is anchored at the mob's head; every later hit is anchored at a smaller screen Y, so it appears 30 px (normal) or 36 px (critical) higher than the preceding hit. The attack animation can stagger row arrivals; see [Multi-hit damage number timing](multi-hit-timing.md) for the queue and projectile path. The generator currently uses only **Custom #1** for stacking. It accepts manual per-hit delays but does not parse the selected character action or simulate projectile flight.

## Custom #1 (image-echo rule)

The screenshot supplied for this simulator shows a clear critical value with repeated gold shapes trailing behind it. To approximate its echo appearance while keeping the C++ hit direction, the generator has a **Custom #1** layout:

1. Draw the first hit at full opacity at the bottom of the stack.
2. Custom #1 uses separate exact center distances for Normal–Normal, Critical–Critical, and mixed Normal–Critical neighbors (all default to `0 px`). The pair type selects the gap, and each later hit always stacks upward by exactly that Y distance. Number images may overlap at small values. Normal can also be shifted horizontally relative to the center of Critical's digit glyphs; the Critical effect canvas is excluded from this center calculation.
3. Reduce each successive row's starting opacity by multiplying it by `0.84` (`rowOpacity = 0.84 ^ hitIndex`); the normal float-and-fade animation still applies on top.
4. Composite rows by their hit delays, so a later hit draws above an earlier hit where their pixels overlap.

The three center distances, horizontal offset, and opacity multiplier are hand-authored values, not C++ rules or verified MapleStory behavior. The canvas displays one pair per distance field and updates live from the fields; dragging is disabled. Same-style samples overlap at zero distance. In the mixed sample, Critical is fixed and Normal moves above it. The horizontal reference uses the Critical digit center and excludes the `effect` canvas. Saving stores the values and applies them to subsequent generation. The generator no longer offers alternative stack layouts.

## Layering when numbers overlap

`Stage::draw()` draws map objects (including mobs, characters, and drops) before calling `Combat::draw()`. Combat draws bullets first and then walks its `damagenumbers` list in order. `apply_damage_effect()` appends each newly active number to the back of that list. Since later draw calls are composited over earlier ones, a later hit appears above an earlier hit wherever their pixels overlap. Portals, map foregrounds, and the stage effect are drawn after combat, so those layers may cover the damage numbers.

Inside one number, `DamageNumber::draw()` draws the first digit and then the remaining digits, so later digits can cover earlier ones where their glyphs touch. The generator follows hit arrival order for overlapping number images: lower-delay hits are composited first, and later hits are drawn above them. For equal delays it uses hit index order as a deterministic tie-break; the C++ timed priority queue does not promise stable ordering for equal due times.

The generator also draws the optional critical `effect` canvas behind the first digit. `DamageNumber.cpp` itself draws the digit charsets; this extra canvas compositing is a generator visual addition rather than a separate layer call in that C++ draw method.

## Three visual types are not three layouts

`DamageNumber::Type` has three visual types: `NORMAL` (red), `CRITICAL`, and `TOPLAYER` (violet; used for damage shown on the player in `Character/Char.cpp`). They do not represent three placement modes. The generator rolls every hit as Normal or Critical using the selected Crit rate button (0%, 25%, 50%, or 100%). Crit damage % is applied to critical hits only. These are presentation settings; they do not calculate MapleStory character stats.

## Float and fade

`DamageNumber` moves upward at `vspeed = -0.25` per game tick. Opacity starts at `1.5` and decreases over `FADE_TIME`; the generator approximates the resulting float-and-fade animation and exports it as APNG. Consult `Gameplay/Combat/DamageNumber.cpp` for the constants used by this source revision.
