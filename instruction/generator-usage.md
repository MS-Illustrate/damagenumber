# Damage number generator usage

Run `damageNumberGenerator.py` from the `damageSimulator` folder. The generator reads extracted PNG atlases and origin metadata from `assets/damage_numbers`; it needs Pillow but does not need `wzpy` or the original WZ files at runtime.

## Asset paths

The generator uses:

- Local assets: `assets/damage_numbers` (41 PNG canvases plus `manifest.json`).

To refresh these files from local game data, run `py fetch_damage_assets.py`. The utility uses `wzpy` at `C:\Users\Administrator\Desktop\Git Projects\wz-python\wz-python` and reads `Effect.wz` from `E:\maplestory\maplestory\appdata\Data\Effect`; edit its path constants if those folders differ.

## Interface layout

- Settings are inside the collapsible **Customize** panel. When expanded, **Numbers** contains damage, Crit, count, and delay settings; **Positions** contains the three Custom #1 distance fields and aligned previews.
- The **Customize** control is in the Animation tab and starts collapsed. When opened, its compact **Numbers** and **Positions** tabs float over the Animation canvas, leaving the uncovered canvas area available for clicks. The canvas says **Click anywhere on the canvas**; each click creates the selected number of independently rolled damage values and animates the group from the cursor using Custom #1 spacing, hit delays, and the standard float/fade sequence. Debug and Frames inspect the latest click group.

## Controls

- Enter the minimum damage in the first field. The field after the dash is an optional maximum; leave it empty to use a fixed damage value.
- When a maximum is supplied, each hit independently chooses an integer uniformly from the inclusive range `[minimum, maximum]` using `random.randint(minimum, maximum)`. Thus both endpoints are possible and repeated hits can show different values.
- Set **Crit rate** freely from 0% to 100% with the slider. The buttons below it set quick values of 25%, 30%, and 75%. Each hit is independently critical when its random roll is below the selected rate; 0% and 100% always produce normal and critical hits respectively.
- **Crit damage %** sits below Crit rate with the 100% note beside its input; **Damage numbers** is on the next row and **Hit delays (ms)** is below that. Crit damage is the multiplier applied to critical hits only. Formula: `critical_damage = floor((base_damage * crit_damage_percent + 50) / 100)` (round to nearest integer, with half rounded up). At 100%, critical hits show the sampled base value unchanged; normal hits are never multiplied.
- Set **Damage numbers** from 1 to 10. All numbers use the single **Custom #1** layout; the other stack layout choices have been removed.
- Set **Hit delays (ms)** to control when hits appear. A single value is the interval between hits: `1500` produces `0, 1500, 3000...` ms. Or enter one delay per number from attack start, such as `0, 96, 216`. The final hit can be up to 30000 ms after the start. The default `0` shows all hits together. Use values read from the chosen character attack animation to approximate C++ timing; this tool does not select or parse an attack action automatically.
- The Positions tab places its three settings side by side; each cell has its input above its matching preview. Click **APPLY** to save and use the entered values for the current generated damage stack. **RESTORE POSITION DEFAULTS** resets only these Position fields to 0 px and applies them; damage, Crit, count, and delay settings are retained. Mouse wheel scrolls vertically; Shift + mouse wheel scrolls horizontally when needed.
- The Normal-Normal, Critical-Critical, and Normal-Critical previews sit below their respective settings in the same three-column layout. Each distance updates its matching canvas; a centerline crosses each number and the pixel distance appears between the centerlines. In the mixed pair, Critical stays fixed and Normal is placed above it.
- Set the three exact Custom #1 center distances (0-200 px). Normal-Critical applies whenever adjacent hits have different styles, and each later hit stacks above the preceding hit. The entered Y distance is used exactly, even if the images overlap. Click **APPLY** to store the values in `custom1_settings.json`; subsequent canvas clicks use the updated Custom #1 spacing.
- Settings are saved in `generator_settings.json` when the app closes. Position settings are saved when **APPLY** is clicked. The position preview always uses the fixed sample 123456. Restore defaults are Normal-Normal 23 px, Critical-Critical 30 px, and Normal-Critical 26 px.
- Each damage number appears at its own hit delay and stays fully opaque while the remaining hits appear. The whole group begins fading as soon as the last hit appears, then fades together over 500 ms.
- The preview has three tabs: **Animation** plays the click-based float-and-fade sequences. **Debug** shows every number from the latest click group with centerlines. **Frames** steps through that group's hit arrivals in delay order; each step keeps arrived numbers visible, marks their centerlines, and shows the distance from the newest hit to the previous arrival. All three canvases have a subtle 25 px grid, with stronger lines every 100 px.

The renderer preserves the WZ pixel scale (1:1). See [Damage number rendering and layout](damage-number-rendering.md) for asset selection and C++ positioning details.
