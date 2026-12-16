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
- [ ] A cannon on a sub already in a saved campaign behaves the same.
- [ ] With the DLC disabled, the game starts with the mod enabled and logs no errors.

## 3. Publish

Copy the description and change note into the publish tool's text folder and the preview into its preview
folder, close the game, then:

```sh
python -I scripts/publish.py <NN>                               # dry run: read the plan
python -I scripts/publish.py <NN> --yes --visibility private    # upload hidden
```

The tool writes `steamworkshopid` into the LocalMods `filelist.xml`. Copy it into `workshop.json` at once,
or the next rebuild drops it and a later upload makes a second item. Subscribe to the hidden item, test it
with the LocalMods copy disabled, then set it to Public on its Steam page.

## Updating later

Bump `modversion` in `workshop.json`, add a `CHANGELOG.md` entry, rebuild into LocalMods, verify, write a
change note for that version, dry run, then `--yes`.
