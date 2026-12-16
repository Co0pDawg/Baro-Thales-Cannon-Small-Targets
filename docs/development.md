# Development notes

The player-facing summary is in [README.md](../README.md). Credits are in [CREDITS.md](../CREDITS.md).

## How it works

Plain XML cannot patch part of an item, so the mod overrides the whole `thalescannon` item. Instead of a
hand-kept copy that goes stale, `tools/build.py` copies it from the **installed** Home & Harbor DLC (found
through the item files listed in `DLC/*/filelist.xml`) and applies only this change:

- removes `slowturret` from the item's `Tags`, keeping `turret` and `largeturret` in their order (the
  hardpoint swap is set by `SwappableItem swapidentifier="largeturret"`, which is copied unchanged);
- rewrites every `%ModDir%/...` path to `%ModDir:Home & Harbor Expansion%/...` (the name is read from the
  DLC's filelist), because in this package `%ModDir%` would resolve to this mod's folder. `Content/...`
  paths are the base game's and stay. Any other path fails the build.

Only the cannon is overridden: not its loader and not its ammo boxes (the Quality Ammo Boxes - H&H add-on
overrides those). Spineling character XML is not touched, so railguns keep ignoring small spinelings.

The package's `filelist.xml` declares an optional dependency on the DLC (`homeandharbor`, Steam app
3714450) and loads the item only in a `FileGroup` with a `Conditional` on it. In the game source
(`ContentPackage.cs`), a missing optional dependency is not reported as an error, and a `FileGroup` whose
conditional fails is skipped, so the mod loads cleanly with the DLC off.

## Why the tag matters

From the decompiled game source for 1.15.40.0:

- `Turret.cs:607` caches `isSlowTurret = item.HasTag("slowturret")` when the turret is created. Prefab
  tags are set before the components are built, and saved instance attributes (including `Tags`) are
  applied only afterwards, so the override also reaches cannons already saved in a sub or campaign.
- `Turret.cs:1235` (auto-operate) and `:1564` (bot gunner) use `AISlowTurretPriority` instead of
  `AITurretPriority` for a slow turret; `:1260` and `:1596` do the same for turret target items. A
  priority of 0 means "never". `IsValidTarget` (`:1977`) still requires `AITurretPriority > 0`.
- Nothing else in the game code or game XML reads `slowturret`.

Targets whose weight with this cannon changes (slow value to normal value; unset means 1), from the game
XML, variants included:

| Target | Before | After |
|---|---|---|
| Spineling, Spineling_morbusine (Viperling), Swarmfeeder, Leucocyte, Terminalcell | 0 | 1 |
| Guardianrepairbot | 0 | 2 |
| Crawler, Crawler_large, Crawler_hatchling, Crawlerhusk, Tigerthresher, Tigerthresher_hatchling | 0.5 | 1 |
| Item `crawlereggprojectile` | 0 | 2 |
| Item `smallcrawleregg` (within 2000 units) | 0 | 0.75 |
| Item `anomalyprojectile` | 0.5 | 2 |

Each Thales cannon ammo box spends 10 condition per shot, so it holds 10 shots.

## Build, verify, test

```sh
python -m venv .venv
.venv/Scripts/python -m pip install --upgrade pip
.venv/Scripts/python -m pip install --group dev
.venv/Scripts/python -I tools/build.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
.venv/Scripts/python -I tests/verify.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
.venv/Scripts/python -m pytest -q tests
.venv/Scripts/ruff check tools tests
.venv/Scripts/ruff format --check tools tests
.venv/Scripts/mypy --strict tools tests
```

(`pip install --group` needs pip 25.1 or later.) The game's `LocalMods/Thales Cannon Small Targets/`
folder is the only install: build straight into it with `--out`, as above. Without `--out` the build
writes `ThalesCannonSmallTargets/` in the repo, which is for checks only (git-ignored: it holds a copy of
paid DLC XML and is never committed); never copy it to LocalMods, and delete any older
`LocalMods/ThalesCannonSmallTargets` copy so the game does not load two.

`steamworkshopid` comes from `workshop.json`. If the folder's existing `filelist.xml` has a
`steamworkshopid` that `workshop.json` does not match (including an empty one), the build stops and asks
you to copy the id into `workshop.json`, so a rebuild never drops the id the publish tool wrote.

`tests/verify.py` does not import the build. It finds the DLC item itself, undoes the path rewrite on the
generated copy and compares the whole element tree, every attribute and child order included. It fails
on:

- any difference other than the removed `slowturret` tag;
- the DLC's own item no longer having `slowturret` (the game changed; the mod may not be needed);
- a bare `%ModDir%` left in the generated item, or fewer rewritten paths than the DLC item has;
- a `%ModDir%` path that is not a file under `DLC/Home & Harbor/` with exactly matching case;
- a filelist that does not match `workshop.json`, the game version, or the DLC gating above;
- any file in the package besides `filelist.xml` and `Items/ThalesCannon.xml`;
- a package that a fresh build does not reproduce byte for byte.

Every failure prints one `FAIL <reason>` line, and a file that is not valid XML is named in it.

The pytest tests use invented XML and an invented texture only, so they run without the game
(`tests/test_preview.py` is skipped if Pillow is not installed). The verifier is the check against
the real DLC item. That the override loads and bots fire at spinelings is an in-game test.

Rebuild into LocalMods and verify after every game or DLC update.

## Workshop

The Steam page text, change note and preview are in `docs/workshop/`, and the publishing steps are in
[docs/workshop/PUBLISHING.md](workshop/PUBLISHING.md). The preview is made by `tools/preview.py` (Pillow)
from the cannon's sprites in your game install:

```sh
.venv/Scripts/python -I tools/preview.py "<Barotrauma>"
```
