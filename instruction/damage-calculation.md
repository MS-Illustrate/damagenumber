# Damage calculation

This guide describes the calculation approximated by the damage simulator. It follows the upstream client source and does not claim to match every MapleStory version.

## Source files

- [`Gameplay/Combat/Combat.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/Combat.cpp): prepares attacks, resolves targets, and sends attack results.
- [`Gameplay/Combat/Attack.h`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/Attack.h): attack inputs, including damage range, critical chance, accuracy, hit count, and damage type.
- [`Gameplay/Combat/Skill.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/Combat/Skill.cpp): applies skill multipliers, fixed or magic damage, critical settings, mob count, and hit count.
- [`Gameplay/MapleMap/MapMobs.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/MapleMap/MapMobs.cpp): requests damage calculations for selected mobs.
- [`Gameplay/MapleMap/Mob.cpp`](https://github.com/ryantpayton/MapleStory-Client/blob/master/Gameplay/MapleMap/Mob.cpp): hit chance, defense reduction, per-hit random damage, and the source's 999,999 damage cap.

## Formulas represented

Let `d = max(mobLevel - playerLevel, 0)`.

- Weapon minimum: `max(1, baseMin × (1 − 0.01d) − weaponDefense × 0.6)`
- Weapon maximum: `max(1, baseMax × (1 − 0.01d) − weaponDefense × 0.5)`
- Magic minimum: `max(1, baseMin − (1 + 0.01d) × magicDefense × 0.6)`
- Magic maximum: `max(1, baseMax − (1 + 0.01d) × magicDefense × 0.5)`
- Hit chance: `accuracy / (((1.84 + 0.07d) × avoid) + 1)`, with a 1% lower bound in source. The simulator caps effective probability at 100%.
- A successful critical roll multiplies damage by `1.5`; the source bounds damage to `[1, 999999]` and converts it to an integer.
- Skill damage percentage scales the base min/max before mob defense. Fixed damage skips defense, accuracy, and critical rolls in this implementation.

## Limits

`Player::prepare_attack()` supplies base damage range from character stats and equipment. The simulator asks for that range rather than reproducing every equipment, job, buff, and version-specific stat calculation. It uses expected damage for the total, while actual damage varies per random hit roll.
