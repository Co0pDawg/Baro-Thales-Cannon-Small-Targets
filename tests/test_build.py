"""Tests for tools/build.py and tests/verify.py on an invented game install.

The fixture XML is made up for these tests; it is not game content, so the tests run
without the game.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

import pytest

import build
import verify

VANILLA = '<contentpackage name="Vanilla" gameversion="9.8.7.6" />'
DLC_LIST = """<ContentPackage name="Fake &amp; Harbor" steamappid="123456">
  <Item file="%ModDir%/Content/Items/other.xml" />
  <Item file="%ModDir%/Content/Items/Cannon.xml" />
</ContentPackage>"""
OTHER_XML = '<Items><Item identifier="notacannon" tags="turret" /></Items>'
CANNON_XML = """<Items>
  <!-- comment -->
  <Item identifier="thalescannon" Tags="turret, SlowTurret ,largeturret" scale="0.5">
    <Sprite texture="%ModDir%/Content/Gun.png" sourcerect="0,0,4,4" />
    <MinimapIcon texture="Content/UI/Icon.png" />
    <Turret reload="1.5">
      <BarrelSprite texture="%moddir%/Content/Gun.png" />
      <sound file="%ModDir%/Content/Sounds/Fire.ogg" type="OnUse" />
      <MoveSound file="Content/Loop.ogg" />
    </Turret>
    <SkillRequirementHint identifier="weapons" level="50" />
  </Item>
  <Item identifier="thalescannonloader" tags="turretammosource">
    <Sprite texture="%ModDir%/Content/Gun.png" />
  </Item>
</Items>"""
FILES = {
    "Content/ContentPackages/Vanilla.xml": VANILLA,
    "Content/UI/Icon.png": "png",
    "Content/Loop.ogg": "ogg",
    "DLC/Fake Harbor/filelist.xml": DLC_LIST,
    "DLC/Fake Harbor/Content/Items/other.xml": OTHER_XML,
    "DLC/Fake Harbor/Content/Items/Cannon.xml": CANNON_XML,
    "DLC/Fake Harbor/Content/Gun.png": "png",
    "DLC/Fake Harbor/Content/Sounds/Fire.ogg": "ogg",
}
CANNON = "DLC/Fake Harbor/Content/Items/Cannon.xml"


def write(path: Path, text: str) -> None:
    """Write `text` to `path`, creating folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def game(tmp_path: Path) -> Path:
    """Return a tiny invented game install with one DLC."""
    root = tmp_path / "game"
    for rel, text in FILES.items():
        write(root / rel, text)
    return root


@pytest.fixture
def config(tmp_path: Path) -> Path:
    """Return a workshop.json with no Workshop id yet."""
    path = tmp_path / "workshop.json"
    data = {"name": "Test Pack", "modversion": "1.2.3", "steamworkshopid": ""}
    write(path, json.dumps(data))
    return path


def built(game: Path, config: Path, tmp_path: Path) -> Path:
    """Build the package into tmp_path/pkg and return that folder."""
    out = tmp_path / "pkg"
    build.build(game, out, config)
    return out


def run_verify(
    game: Path, out: Path, config: Path, capsys: pytest.CaptureFixture[str]
) -> tuple[int, str]:
    """Run tests/verify.py and return (exit code, stdout)."""
    code = verify.main([str(game), "--out", str(out), "--config", str(config)])
    return code, capsys.readouterr().out


def generated_item(out: Path) -> ET.Element:
    """Return the generated thalescannon element."""
    return ET.parse(out / build.ITEM_FILE).getroot()[0][0]


def test_package_layout_and_filelist(game: Path, config: Path, tmp_path: Path) -> None:
    """Write one item file, loaded only in a FileGroup gated on the optional DLC."""
    out = built(game, config, tmp_path)
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert files == ["Items/ThalesCannon.xml", "filelist.xml"]
    root = ET.parse(out / "filelist.xml").getroot()
    assert root.attrib == {
        "name": "Test Pack",
        "modversion": "1.2.3",
        "corepackage": "false",
        "gameversion": "9.8.7.6",
    }
    dep, group = list(root)
    assert (dep.tag, dep.attrib) == (
        "Dependency",
        {"identifier": "homeandharbor", "steamappids": "123456", "isoptional": "true"},
    )
    assert [(c.tag, c.attrib) for c in group] == [
        ("Conditional", {"dependencies": "homeandharbor"}),
        ("Item", {"file": "%ModDir%/Items/ThalesCannon.xml"}),
    ]
    items = ET.parse(out / build.ITEM_FILE).getroot()
    assert [c.tag for c in items] == ["Override"]
    assert [c.get("identifier") for c in items[0]] == ["thalescannon"]


def test_tag_removed_and_paths_rewritten(
    game: Path, config: Path, tmp_path: Path
) -> None:
    """Drop only slowturret, keep the spelling, and point %ModDir% at the DLC."""
    item = generated_item(built(game, config, tmp_path))
    assert item.attrib == {
        "identifier": "thalescannon",
        "Tags": "turret,largeturret",
        "scale": "0.5",
    }
    target = "%ModDir:Fake & Harbor%"
    paths = [n.get("texture") or n.get("file") for n in item.iter() if n is not item]
    assert paths == [
        f"{target}/Content/Gun.png",
        "Content/UI/Icon.png",
        None,
        f"{target}/Content/Gun.png",
        f"{target}/Content/Sounds/Fire.ogg",
        "Content/Loop.ogg",
        None,
    ]


def test_workshop_id_written_when_set(game: Path, config: Path, tmp_path: Path) -> None:
    """Carry steamworkshopid from workshop.json into the filelist."""
    data = json.loads(config.read_text(encoding="utf-8"))
    data["steamworkshopid"] = "3999999999"
    write(config, json.dumps(data))
    root = ET.parse(built(game, config, tmp_path) / "filelist.xml").getroot()
    assert root.get("steamworkshopid") == "3999999999"


@pytest.mark.parametrize(
    "data",
    [
        {"name": "x", "modversion": "1.0", "steamworkshopid": ""},
        {"name": "x", "modversion": "1.0.0", "steamworkshopid": "012"},
        {"name": " x", "modversion": "1.0.0", "steamworkshopid": ""},
        {"name": "x", "modversion": "1.0.0"},
    ],
)
def test_bad_workshop_json(
    game: Path, config: Path, tmp_path: Path, data: dict[str, str]
) -> None:
    """Refuse a workshop.json with a bad value or a missing key."""
    write(config, json.dumps(data))
    with pytest.raises(build.BuildError, match="workshop.json"):
        built(game, config, tmp_path)


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [
        ("SlowTurret ,", "", "no 'slowturret' tag"),
        (
            '"%ModDir%/Content/Gun.png" sourcerect',
            '"Gun.png" sourcerect',
            "does not understand",
        ),
        (
            "%ModDir%/Content/Sounds",
            "%ModDir:Other%/Content/Sounds",
            "does not understand",
        ),
        ('file="Content/Loop.ogg"', 'file="C:/Loop.ogg"', "does not understand"),
        ('identifier="thalescannonloader"', 'identifier="thalescannon"', "found 2"),
        ('identifier="thalescannon" Tags', 'identifier="other" Tags', "found 0"),
        (' Tags="turret, SlowTurret ,largeturret"', "", "has no tags attribute"),
        ('scale="0.5">', 'scale="0.5" image="Gun.png">', "does not understand"),
        ("</Items>", "", r"Cannon\.xml: not valid XML"),
    ],
)
def test_build_refuses_unexpected_game_data(
    game: Path, config: Path, tmp_path: Path, old: str, new: str, match: str
) -> None:
    """Fail on a missing tag, an unknown path, or not exactly one cannon."""
    assert old in CANNON_XML
    write(game / CANNON, CANNON_XML.replace(old, new, 1))
    with pytest.raises(build.BuildError, match=match):
        built(game, config, tmp_path)


@pytest.mark.parametrize(
    ("rel", "old", "new", "match"),
    [
        (
            "DLC/Fake Harbor/filelist.xml",
            '"%ModDir%/Content/Items/other.xml"',
            '"Content/Items/other.xml"',
            "is not under %ModDir%",
        ),
        (
            "DLC/Fake Harbor/filelist.xml",
            ' name="Fake &amp; Harbor"',
            "",
            "no name or steamappid",
        ),
        (
            "DLC/Fake Harbor/filelist.xml",
            ' steamappid="123456"',
            "",
            "no name or steamappid",
        ),
        (
            "Content/ContentPackages/Vanilla.xml",
            ' gameversion="9.8.7.6"',
            "",
            r"Vanilla\.xml has no gameversion",
        ),
    ],
)
def test_build_refuses_bad_package_lists(
    game: Path,
    config: Path,
    tmp_path: Path,
    rel: str,
    old: str,
    new: str,
    match: str,
) -> None:
    """Fail on bad DLC or Vanilla package lists, naming the problem."""
    assert old in FILES[rel]
    write(game / rel, FILES[rel].replace(old, new, 1))
    with pytest.raises(build.BuildError, match=match):
        built(game, config, tmp_path)


@pytest.mark.parametrize(
    ("text", "match"),
    [(None, "cannot read"), ("{", "is not valid JSON")],
)
def test_unreadable_workshop_json(
    game: Path, config: Path, tmp_path: Path, text: str | None, match: str
) -> None:
    """Refuse a missing or malformed workshop.json, naming it."""
    if text is None:
        config.unlink()
    else:
        write(config, text)
    with pytest.raises(build.BuildError, match=match) as raised:
        built(game, config, tmp_path)
    assert "workshop.json" in str(raised.value)


def test_item_inside_override_is_found(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Find the cannon under an <Override> in the DLC file, in build and verify."""
    wrapped = CANNON_XML.replace("<Items>", "<Items><Override>", 1).replace(
        "</Items>", "</Override></Items>", 1
    )
    write(game / CANNON, wrapped)
    out = built(game, config, tmp_path)
    assert generated_item(out).get("Tags") == "turret,largeturret"
    code, text = run_verify(game, out, config, capsys)
    assert code == 0, text


@pytest.mark.parametrize("ours", ["", "3888888888"])
def test_rebuild_refuses_to_drop_a_workshop_id(
    game: Path, config: Path, tmp_path: Path, ours: str
) -> None:
    """Refuse to rebuild over a filelist whose Workshop id workshop.json lacks."""
    out = built(game, config, tmp_path)
    filelist = out / "filelist.xml"
    published = filelist.read_text(encoding="utf-8").replace(
        'corepackage="false"', 'corepackage="false" steamworkshopid="3999999999"'
    )
    write(filelist, published)
    data = json.loads(config.read_text(encoding="utf-8"))
    data["steamworkshopid"] = ours
    write(config, json.dumps(data))
    with pytest.raises(build.BuildError, match="copy the id into"):
        built(game, config, tmp_path)
    assert filelist.read_text(encoding="utf-8") == published
    data["steamworkshopid"] = "3999999999"
    write(config, json.dumps(data))
    built(game, config, tmp_path)
    assert ET.parse(filelist).getroot().get("steamworkshopid") == "3999999999"


def test_build_keeps_other_files_in_out_dir(
    game: Path, config: Path, tmp_path: Path
) -> None:
    """Rebuild over an earlier build without deleting anything in the folder."""
    out = built(game, config, tmp_path)
    write(out / "keep.txt", "mine")
    write(out / "Items" / "other.xml", "<Items />")
    built(game, config, tmp_path)
    assert (out / "keep.txt").read_text(encoding="utf-8") == "mine"
    assert (out / "Items" / "other.xml").exists()


@pytest.mark.parametrize(
    ("rel", "text", "match"),
    [
        ("filelist.xml", '<contentpackage name="Another Mod" />', "another package"),
        ("Items/theirs.xml", "<Items />", "no filelist"),
    ],
)
def test_build_refuses_another_mods_folder(
    game: Path, config: Path, tmp_path: Path, rel: str, text: str, match: str
) -> None:
    """Leave a folder that is not this mod's package exactly as it was."""
    theirs = tmp_path / "pkg" / rel
    write(theirs, text)
    with pytest.raises(build.BuildError, match=match):
        built(game, config, tmp_path)
    assert theirs.read_text(encoding="utf-8") == text
    assert [p for p in (tmp_path / "pkg").rglob("*") if p.is_file()] == [theirs]


def test_verify_passes_and_reports_the_diff(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Pass a fresh build and print the tag change and the rewrite count."""
    out = built(game, config, tmp_path)
    code, text = run_verify(game, out, config, capsys)
    assert code == 0, text
    assert "'turret,SlowTurret,largeturret' -> 'turret,largeturret'" in text
    assert "x3 (DLC item has 3)" in text
    assert "FAIL" not in text


def edit_item(change: Callable[[ET.Element], None]) -> Callable[[Path], None]:
    """Return a tamper step that edits the generated item and saves it."""

    def tamper(out: Path) -> None:
        path = out / build.ITEM_FILE
        tree = ET.parse(path)
        change(tree.getroot()[0][0])
        tree.write(path, encoding="utf-8", xml_declaration=True)

    return tamper


def replace_text(
    rel: str, old: str, new: str, count: int = 1
) -> Callable[[Path], None]:
    """Return a tamper step that replaces text in a generated file."""

    def tamper(out: Path) -> None:
        path = out / rel
        text = path.read_text(encoding="utf-8")
        assert old in text
        path.write_text(text.replace(old, new, count), encoding="utf-8")

    return tamper


TAMPERS: dict[str, tuple[Callable[[Path], None], str]] = {
    "extra attribute": (
        edit_item(lambda el: el.set("damagedbyprojectiles", "true")),
        "@damagedbyprojectiles: None -> 'true'",
    ),
    "changed attribute": (
        edit_item(lambda el: el[2].set("reload", "1")),
        "@reload: '1.5' -> '1'",
    ),
    "attribute name case": (
        replace_text(build.ITEM_FILE, 'scale="0.5"', 'Scale="0.5"'),
        "@Scale: None -> '0.5'",
    ),
    "removed child": (
        edit_item(lambda el: el.remove(el[3])),
        "4 children -> 3",
    ),
    "another tag removed": (
        edit_item(lambda el: el.set("Tags", "turret")),
        "not just slowturret removed",
    ),
    "tag kept": (
        edit_item(lambda el: el.set("Tags", "turret,slowturret,largeturret")),
        "not just slowturret removed",
    ),
    "bare moddir left": (
        replace_text(build.ITEM_FILE, "%ModDir:Fake &amp; Harbor%", "%ModDir%"),
        "still uses bare %ModDir%",
    ),
    "path case differs": (
        replace_text(build.ITEM_FILE, "Content/Gun.png", "Content/gun.png"),
        "is not a file",
    ),
    "second item": (
        replace_text(
            build.ITEM_FILE,
            "</Override>",
            '<Item identifier="thalescannonloader" /></Override>',
        ),
        "must override only thalescannon",
    ),
    "not gated": (
        replace_text(
            "filelist.xml", '<Conditional dependencies="homeandharbor" />', ""
        ),
        "gated on homeandharbor",
    ),
    "required dependency": (
        replace_text("filelist.xml", 'isoptional="true"', 'isoptional="false"'),
        "one optional Dependency",
    ),
    "version not from workshop.json": (
        replace_text("filelist.xml", 'modversion="1.2.3"', 'modversion="1.2.4"'),
        "filelist root",
    ),
    "stray file": (
        lambda out: write(out / "Items" / "Loader.xml", "<Items />"),
        "package holds",
    ),
    "missing file": (
        lambda out: (out / build.ITEM_FILE).unlink(),
        "package holds ['filelist.xml']",
    ),
    "renamed tags key": (
        replace_text(
            build.ITEM_FILE, 'Tags="turret,largeturret"', 'tags="turret,largeturret"'
        ),
        "tags attribute spelled 'tags', not 'Tags'",
    ),
    "root not Items": (
        replace_text(build.ITEM_FILE, "Items>", "Things>", count=-1),
        "must be <Items><Override>, found <Things>",
    ),
    "item not XML": (
        replace_text(build.ITEM_FILE, "</Items>", ""),
        "ThalesCannon.xml: not valid XML",
    ),
}


@pytest.mark.parametrize("name", sorted(TAMPERS))
def test_verify_catches_tampering(
    name: str,
    game: Path,
    config: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Fail with the named problem on any change but the planned one."""
    out = built(game, config, tmp_path)
    tamper, expected = TAMPERS[name]
    tamper(out)
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    fails = [line for line in text.splitlines() if line.startswith("FAIL ")]
    assert any(expected in line for line in fails), text


def test_verify_fails_when_dlc_drops_the_tag(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Say the mod may not be needed once the DLC item has no slowturret."""
    out = built(game, config, tmp_path)
    write(game / CANNON, CANNON_XML.replace("SlowTurret ,", "", 1))
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "may not be needed" in text


def test_verify_fails_when_the_dlc_item_changes(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Flag a stale package after a DLC update changes the item."""
    out = built(game, config, tmp_path)
    write(game / CANNON, CANNON_XML.replace('reload="1.5"', 'reload="2"', 1))
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "@reload: '2' -> '1.5'" in text
    assert "differs from a fresh build" in text


@pytest.mark.parametrize(
    ("rel", "old", "new", "expected"),
    [
        (
            "Content/Loop.ogg",
            None,
            None,
            "'Content/Loop.ogg' is not a file in the game",
        ),
        (
            "Content/ContentPackages/Vanilla.xml",
            ' gameversion="9.8.7.6"',
            "",
            "fresh build failed",
        ),
    ],
)
def test_verify_fails_when_the_game_changes(
    game: Path,
    config: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    rel: str,
    old: str | None,
    new: str | None,
    expected: str,
) -> None:
    """Fail on a vanished Content/ file or a game the build no longer accepts."""
    out = built(game, config, tmp_path)
    if old is None or new is None:
        (game / rel).unlink()
    else:
        write(game / rel, FILES[rel].replace(old, new, 1))
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    fails = [line for line in text.splitlines() if line.startswith("FAIL ")]
    assert any(expected in line for line in fails), text


def test_verify_with_a_workshop_id(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Pass a build carrying the Workshop id, and fail once the id is removed."""
    data = json.loads(config.read_text(encoding="utf-8"))
    data["steamworkshopid"] = "3999999999"
    write(config, json.dumps(data))
    out = built(game, config, tmp_path)
    code, text = run_verify(game, out, config, capsys)
    assert code == 0, text
    replace_text("filelist.xml", ' steamworkshopid="3999999999"', "")(out)
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "FAIL filelist root" in text


def test_verify_names_a_bad_workshop_json(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Name workshop.json and the needed keys, not a bare missing key."""
    out = built(game, config, tmp_path)
    write(config, json.dumps({"modversion": "1.2.3", "steamworkshopid": ""}))
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "workshop.json: needs string values for name" in text
    assert "FAIL 'name'" not in text


def test_verify_checks_paths_with_exact_case(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fail when the DLC file on disk differs in case from the XML path."""
    (game / "DLC/Fake Harbor/Content/Gun.png").rename(
        game / "DLC/Fake Harbor/Content/gun.png"
    )
    out = built(game, config, tmp_path)
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "/Content/Gun.png' is not a file" in text


def test_utf16_workshop_json_is_named_not_a_traceback(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Windows PowerShell 5.1 saves UTF-16 by default; both tools must say so."""
    out = built(game, config, tmp_path)
    config.write_text(config.read_text(encoding="utf-8"), encoding="utf-16")
    with pytest.raises(build.BuildError, match=r"workshop\.json as UTF-8"):
        built(game, config, tmp_path)
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "workshop.json: not UTF-8" in text


def test_workshop_json_with_a_bom_is_read(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Accept the byte order mark that some Windows editors add."""
    config.write_text(config.read_text(encoding="utf-8"), encoding="utf-8-sig")
    code, text = run_verify(game, built(game, config, tmp_path), config, capsys)
    assert code == 0, text


def test_verify_names_a_malformed_workshop_json(
    game: Path, config: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Name workshop.json when it is not JSON at all."""
    out = built(game, config, tmp_path)
    write(config, "{")
    code, text = run_verify(game, out, config, capsys)
    assert code == 1
    assert "workshop.json: not valid JSON" in text


def test_rebuild_after_adding_the_first_workshop_id(
    game: Path, config: Path, tmp_path: Path
) -> None:
    """Rebuild a package that has no id yet once workshop.json gains one."""
    built(game, config, tmp_path)
    data = json.loads(config.read_text(encoding="utf-8"))
    data["steamworkshopid"] = "3999999999"
    write(config, json.dumps(data))
    root = ET.parse(built(game, config, tmp_path) / "filelist.xml").getroot()
    assert root.get("steamworkshopid") == "3999999999"


def test_moddir_path_without_a_suffix_is_rewritten(
    game: Path, config: Path, tmp_path: Path
) -> None:
    """Point a %ModDir% value at the DLC even if nothing else marks it a path."""
    cannon = game / CANNON
    write(cannon, CANNON_XML.replace('scale="0.5">', 'image="%ModDir%/Art">'))
    item = generated_item(built(game, config, tmp_path))
    assert item.get("image") == "%ModDir:Fake & Harbor%/Art"
