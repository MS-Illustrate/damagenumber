# Multi-hit damage number timing

This guide follows the `ryantpayton/MapleStory-Client` implementation in this workspace. It describes when the client schedules multiple damage numbers, how it places their rows, and how each number then animates.

## 1. The attack animation determines each hit delay

`BodyDrawInfo::init()` walks the player's body animation frames. When a frame is marked as an attack frame, it records the sum of the durations of preceding frames as that hit's delay. `BodyDrawInfo::get_attackdelay(action, i)` returns the delay for hit index `i`; if the action or index has no recorded delay, it returns `0`.

These delays come from the character animation data, so the gap between hits can vary by action and attack frame. They are not a fixed interval shared by every skill.

## 2. Combat queues each hit separately

For a non-projectile attack, `Combat::extract_effects()` creates one `DamageEffect` for each line in that mob's damage vector and queues it with `user.get_attackdelay(i)`. `TimedQueue` advances in 8 ms steps (`Constants::TIMESTEP`) and invokes the effect callback once its due time has arrived. `Combat::apply_damage_effect()` then adds the number to the active list and aligns its x coordinate with the mob's current head position.

For attacks with a projectile, each hit's bullet effect is scheduled at the same indexed attack delay. The number appears when that projectile reaches the target and triggers `apply_damage_effect()`, so projectile travel adds time beyond the animation delay. If the attack has no mob damage lines, the client can still schedule the requested hit count as empty bullet effects.

## 3. Rows are assigned before they appear

`Combat::place_numbers()` builds all hit rows in vector order from the mob's head y coordinate. After each row it subtracts 30 px for a normal number or 36 px for a critical number (`DamageNumber::rowheight`). Each row keeps that y position while its own delayed effect waits in the queue. This is why later hits appear in successively higher rows instead of replacing the first number.

## 4. Each active number floats and fades

When a number becomes active, `DamageNumber` starts with vertical speed `-0.25` per 8 ms update and opacity `1.5`. Opacity decreases by `TIMESTEP / FADE_TIME`, with `FADE_TIME = 500 ms`; the number is removed when opacity reaches zero. With these values, the full float-and-fade lifetime is about 750 ms. Numbers from different hit times can therefore be visible together and overlap in time.

## Simulator approximation

The generator's quantity and stack controls reproduce the row arrangement. Its **Hit delays (ms)** field accepts either a single interval or one delay per hit. For example, `500` produces `0, 500, 1000` ms for three hits; `0, 96, 216` specifies explicit times from attack start. The animated preview/APNG starts each row at its corresponding time and floats/fades each row independently. Set the quantity to match the number of explicit delays. The default `0` keeps them simultaneous. **SAVE PNG** produces a still image with every row visible, so delays do not affect that file. The tool does not select or parse a character attack action automatically, and it does not simulate projectile flight, so enter the attack-frame delays manually for a closer approximation.

## Source files

- [`Gameplay/Combat/Combat.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/Combat.cpp): `extract_effects()`, `place_numbers()`, and damage effect application.
- [`Template/TimedQueue.h`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Template/TimedQueue.h): due-time scheduling.
- [`Character/Look/BodyDrawInfo.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Character/Look/BodyDrawInfo.cpp): attack frame delay extraction and indexed lookup.
- [`Gameplay/Combat/DamageNumber.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/DamageNumber.cpp): per-number movement and fade update.
- [`Gameplay/Combat/DamageNumber.h`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/DamageNumber.h): `FADE_TIME`.
- [`Constants.h`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Constants.h): 8 ms `TIMESTEP`.
