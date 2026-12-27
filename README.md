# Thales Cannon Small Targets

A small XML mod for Barotrauma (game 1.15.40.0). Bots, and the cannon's own auto-operate mode, also fire
the Home & Harbor **Thales Arc Cannon** at small spinelings.

**Subscribe:** https://steamcommunity.com/sharedfiles/filedetails/?id=3857441111

## What it does

The game tags the Thales Arc Cannon as a "slow turret", like the railgun. When a bot picks a target
for a slow turret, it uses each creature's slow-turret priority, and that priority is 0 for Spinelings,
so a bot on the cannon never shoots them. This mod removes the `slowturret` tag from the cannon only.
The cannon then uses the normal turret priorities, like the coilgun and the other quick-firing turrets.

The cannon's stats do not change: same damage, reload, power use, price and hardpoint swap. The game now
counts the item as coming from this mod, so its tooltip names the mod and the upgrade store uses the mod's
color. From the
game code, the change also reaches cannons already built into a submarine or saved in a campaign.

## After a DLC update

The mod carries a copy of the DLC's cannon. If an update changes the cannon, the published mod keeps the old
version until it is rebuilt and republished.

## Requirements

- The **Home & Harbor** DLC. The mod's item only loads while the DLC is enabled; without it the mod
  loads and does nothing.
- No LuaCs. This is a plain XML content package.

## Multiplayer

It is a normal content package: everyone gets it from the server when they join, like any other XML
mod. It has not been tested in multiplayer.

## Compatibility

It conflicts only with another mod that overrides the Thales Arc Cannon (`thalescannon`). Then the one
higher in the mod list wins. Mods that change its ammo boxes or its power generator do not conflict.

## Side effects

Removing the tag changes every target the cannon's bots weigh, not only Spinelings:

- **Now targeted** (before, never): Spineling, Viperling, Swarm Feeder, Leucocyte, Terminal Cell,
  Guardian Repair Bot, and crawler eggs.
- **Preferred more** than before: crawlers (large, hatchling and husked ones too) and Tiger Threshers
  with their hatchlings a bit more, anomaly projectiles a lot more.
- **More ammo used.** Every shot at a small target spends ammo: each Thales cannon ammo box holds 10
  shots.

Railguns and torpedo launchers are unchanged, so they still ignore small spinelings.

## Support

Maintained for my own play, balanced to stay close to vanilla. Report bugs in the comments with your
game version and mod list.

## Building from the game install

This repo ships no game XML. The mod is generated from your own game install, so it always matches your
game version. With Python 3.12, where `<Barotrauma>` is the game's install folder:

```sh
python -I tools/build.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
python -I tests/verify.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
```

This writes the content package straight into the game's `LocalMods/` folder; enable it in the game.
Delete any older `LocalMods/ThalesCannonSmallTargets` copy first, so the game does not load two. Rebuild
and verify after every game or DLC update. More in [docs/development.md](docs/development.md).

## Credits and license

See [CREDITS.md](CREDITS.md). The MIT license in [LICENSE](LICENSE) covers this repo's code and docs,
not the game content.

<sub>🤖 Generated with [Claude Code](https://claude.com/claude-code), built with [Orc-istration](https://github.com/Co0pDawg/Orc-istration) 🧌 in [Orca ADE](https://github.com/stablyai/orca) 🐋</sub>
