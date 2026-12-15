# Damage simulator guides

This folder documents the C++ client behavior and assets used by `damageNumberGenerator.py`. Each guide covers one topic so it is easier to find the relevant implementation details.

## Guides

- [Damage calculation](damage-calculation.md): formulas, hit chance, critical hits, and the simulator's limits.
- [Damage number rendering and layout](damage-number-rendering.md): WZ atlases, C++ placement/layering, and the generator?s Custom #1 stack.
- [Multi-hit timing](multi-hit-timing.md): when each number appears for attacks with multiple hits, including projectile attacks.
- [Generator usage](generator-usage.md): required files, controls, and exported PNG formats.

## Source baseline

These notes follow the `ryantpayton/MapleStory-Client` C++ implementation in this workspace. Other MapleStory clients and server revisions can use different rules or assets.
