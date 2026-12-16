# Publishing to the Steam Workshop

Published with `publish.py` from [Baro-Modding-Kit](https://github.com/Co0pDawg/Baro-Modding-Kit)
(`plugins/baro-modding/skills/baro-workshop-publish`); its SKILL.md has the text layout and every check.

| | |
|---|---|
| Title (= package name) | `Thales Cannon Small Targets` |
| Description | `docs/workshop/description.bbcode` |
| Change note | `docs/workshop/change-note.txt` |
| Preview | `docs/workshop/previews/thales-cannon-small-targets.png` |
| Tags | Weapons, QOL, Gameplay mechanics |

Name, version and (once published) Workshop id are in `workshop.json`.

## 1. Build into LocalMods

`LocalMods/Thales Cannon Small Targets` is the only install. Delete any older
`<Barotrauma>/LocalMods/ThalesCannonSmallTargets` copy first, so the game does not load two.

```sh
python -I tools/build.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
python -I tests/verify.py "<Barotrauma>" --out "<Barotrauma>/LocalMods/Thales Cannon Small Targets"
```

## 2. In-game test (do not upload before it passes)

With Home & Harbor and the LocalMods copy enabled, cheats on (`enablecheats`), and a bot operating a
Thales Arc Cannon:

- [ ] The mod loads with no red errors, and the cannon's sprites and sounds are there.
- [ ] `spawn spineling outside`: the bot fires.
- [ ] `spawn spineling_giant outside`: the bot still fires.
- [ ] A bot on a railgun still ignores small spinelings.
- [ ] Auto-operate: in the sub editor, select the cannon and tick its Turret property "Auto Operate"
  (wiring `set_auto_operate` works only on turrets that allow it, and this one does not by default).
  Test that sub with the cannon powered, an ammo box loaded and no bot on it, `spawn spineling outside`: the cannon fires at it on its own.
- [ ] A cannon on a sub already in a saved campaign behaves the same.
- [ ] With the DLC disabled, the game starts with the mod enabled and logs no errors.

## 3. Publish

Put the text where the publish tool reads it, with these names (`<NN>` is the mod's folder number):

| File | Copied from |
|---|---|
| `<textRoot>/<NN> Thales Cannon Small Targets/<NN> Thales Cannon Small Targets - description (Weapons, QOL, Gameplay mechanics).txt` | `docs/workshop/description.bbcode` |
| `<textRoot>/<NN> Thales Cannon Small Targets/<NN> Thales Cannon Small Targets - change note.txt` | `docs/workshop/change-note.txt` |
| `<previewRoot>/<NN> Thales Cannon Small Targets.png` | `docs/workshop/previews/thales-cannon-small-targets.png` |

The tags reach Steam only through the parentheses in the description file name. Close the game, then:

```sh
python -I scripts/publish.py <NN>                               # dry run: read the plan
python -I scripts/publish.py <NN> --yes --visibility private    # upload hidden
```

The tool writes `steamworkshopid` into the LocalMods `filelist.xml`. Copy it into `workshop.json` at once:
until you do, `tools/build.py` refuses to rebuild into that folder (it never drops the id), and if the id
were ever lost, publish.py refuses a second "new" upload of this mod (its `.published.json` record and
`done/` text show it was published) instead of making a duplicate item. Subscribe to the hidden item, test
it with the LocalMods copy disabled, then set it to Public on its Steam page.

## 4. After going public

An update that only switches the item to public does not join the Workshop collection, so run:

```sh
python -I scripts/collection.py sync --yes
```

## Updating later

Bump `modversion` in `workshop.json`, add a `CHANGELOG.md` entry, rebuild into LocalMods, verify, write
`<NN> Thales Cannon Small Targets - change note <version>.txt` for that version, dry run, then `--yes`.
