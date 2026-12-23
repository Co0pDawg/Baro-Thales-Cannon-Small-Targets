"""Check the built Thales Cannon Small Targets package against the installed game.

The game side is re-derived here on purpose, without importing tools/build.py, so a
bug in the build cannot also pass this check. Both items are parsed, the DLC path
rewrite is undone on the generated copy, and the whole element tree is compared:
every element, attribute, text and child order. The only difference allowed is the
removed `slowturret` tag. The check also fails if the DLC's own item no longer has
`slowturret` (the game changed and the mod may not be needed), if a `%ModDir%` path
does not resolve to a file in the DLC folder with matching case, if the filelist
does not match workshop.json and the DLC gating, or if a fresh build does not
reproduce the package byte for byte.

Usage: python -I tests/verify.py "<Barotrauma install dir>" [--out DIR] [--config F]
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = REPO_DIR / "tools" / "build.py"
DEFAULT_OUT = REPO_DIR / "ThalesCannonSmallTargets"
WORKSHOP_CONFIG = REPO_DIR / "workshop.json"
ITEM = "thalescannon"
TAG = "slowturret"
DEPENDENCY = "homeandharbor"
ITEM_PATH = "Items/ThalesCannon.xml"
EXPECTED_FILES = {"filelist.xml", ITEM_PATH}
BARE_MODDIR = re.compile(r"%moddir%", re.IGNORECASE)

# (tag, sorted attributes, text, tail, children); text and tail are trimmed.
Canon = tuple[str, tuple[tuple[str, str], ...], str, str, tuple["Canon", ...]]


class VerifyError(Exception):
    """Raised when an input file cannot be read as expected; the message names it."""


def parse(path: Path) -> ET.Element:
    """Parse an XML file and return its root, naming the file if it is not valid."""
    try:
        return ET.parse(path).getroot()
    except ET.ParseError as err:
        raise VerifyError(f"{path}: not valid XML: {err}") from err


def load_config(path: Path) -> dict[str, str]:
    """Read workshop.json; raise VerifyError naming it if a key is missing or bad."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError as err:
        raise VerifyError(f"{path}: not UTF-8: {err}") from err
    except json.JSONDecodeError as err:
        raise VerifyError(f"{path}: not valid JSON: {err}") from err
    keys = ("name", "modversion", "steamworkshopid")
    if not isinstance(data, dict) or not all(
        isinstance(data.get(k), str) for k in keys
    ):
        raise VerifyError(f"{path}: needs string values for {', '.join(keys)}")
    return {k: data[k] for k in keys}


def low(el: ET.Element) -> dict[str, str]:
    """Return the element's attributes with lowercased names."""
    return {k.lower(): v for k, v in el.attrib.items()}


def canon(el: ET.Element, tail: bool = False) -> Canon:
    """Return a comparable form of an element tree (comments dropped)."""
    return (
        el.tag,
        tuple(sorted(el.attrib.items())),
        (el.text or "").strip(),
        (el.tail or "").strip() if tail else "",
        tuple(canon(c, True) for c in el if isinstance(c.tag, str)),
    )


def diff(a: Canon, b: Canon, where: str = "") -> Iterator[str]:
    """Yield one line per difference between two canonical trees."""
    here = f"{where}/{a[0]}"
    if a[0] != b[0]:
        yield f"{here}: element <{a[0]}> became <{b[0]}>"
        return
    attrs_a, attrs_b = dict(a[1]), dict(b[1])
    for key in sorted(set(attrs_a) | set(attrs_b)):
        if attrs_a.get(key) != attrs_b.get(key):
            yield f"{here} @{key}: {attrs_a.get(key)!r} -> {attrs_b.get(key)!r}"
    for label, index in (("text", 2), ("tail", 3)):
        if a[index] != b[index]:
            yield f"{here} {label}: {a[index]!r} -> {b[index]!r}"
    if len(a[4]) != len(b[4]):
        yield f"{here}: {len(a[4])} children -> {len(b[4])}"
        return
    for i, (ka, kb) in enumerate(zip(a[4], b[4], strict=True)):
        yield from diff(ka, kb, f"{here}[{i}]")


def find_dlc_item(game_dir: Path) -> tuple[ET.Element, Path, dict[str, str]]:
    """Return the DLC `thalescannon` item, its DLC folder and that DLC's package attrs.

    Raises VerifyError unless exactly one definition exists across the DLC lists.
    """
    hits = []
    for filelist in sorted((game_dir / "DLC").glob("*/filelist.xml")):
        package = parse(filelist)
        for entry in package:
            if entry.tag.lower() != "item":
                continue
            rel = BARE_MODDIR.sub("", low(entry).get("file", ""), count=1).lstrip("/")
            stack = [parse(filelist.parent / rel)]
            while stack:
                node = stack.pop()
                for child in node:
                    if child.tag.lower() == "override":
                        stack.append(child)
                    elif low(child).get("identifier", "").lower() == ITEM:
                        hits.append((child, filelist.parent, low(package)))
    if len(hits) != 1:
        raise VerifyError(f"{len(hits)} definitions of {ITEM} in the DLC item files")
    return hits[0]


def exists_exact_case(base: Path, rel: str) -> bool:
    """Return True if `base/rel` is a file whose every path segment matches in case."""
    here = base
    for part in rel.split("/"):
        if not here.is_dir() or part not in {p.name for p in here.iterdir()}:
            return False
        here = here / part
    return here.is_file()


def tags_of(item: ET.Element) -> list[str]:
    """Return the item's tags, trimmed, in order."""
    return [t.strip() for t in low(item).get("tags", "").split(",") if t.strip()]


def package_files(out_dir: Path) -> set[str]:
    """Return every file under `out_dir`, as relative POSIX paths."""
    return {
        p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*") if p.is_file()
    }


def check_filelist(
    out_dir: Path, config: dict[str, str], dlc: dict[str, str], game_dir: Path
) -> list[str]:
    """Return problems with the generated filelist.xml."""
    fails = []
    root = parse(out_dir / "filelist.xml")
    vanilla = parse(game_dir / "Content/ContentPackages/Vanilla.xml")
    expected = {
        "name": config["name"],
        "modversion": config["modversion"],
        "corepackage": "false",
        "gameversion": low(vanilla).get("gameversion", ""),
    }
    if config["steamworkshopid"]:
        expected["steamworkshopid"] = config["steamworkshopid"]
    if root.tag != "contentpackage" or low(root) != expected:
        fails.append(f"filelist root <{root.tag}> {low(root)} is not {expected}")
    kids = [(c.tag, low(c), list(c)) for c in root if isinstance(c.tag, str)]
    want_dep = {
        "identifier": DEPENDENCY,
        "steamappids": dlc.get("steamappid", "?"),
        "isoptional": "true",
    }
    if len(kids) != 2 or kids[0][:2] != ("Dependency", want_dep):
        fails.append(f"filelist must hold one optional Dependency {want_dep} first")
    if len(kids) == 2:
        tag, attrs, group = kids[1]
        inner = [(c.tag, low(c), len(c)) for c in group]
        want = [
            ("Conditional", {"dependencies": DEPENDENCY}, 0),
            ("Item", {"file": f"%ModDir%/{ITEM_PATH}"}, 0),
        ]
        if tag != "FileGroup" or attrs or inner != want:
            fails.append(
                f"filelist must load {ITEM_PATH} only in a FileGroup gated on "
                f"{DEPENDENCY}; found <{tag}> {inner}"
            )
    return fails


def check_item(
    out_dir: Path, source: ET.Element, dlc_dir: Path, dlc_name: str, game_dir: Path
) -> tuple[list[str], list[str]]:
    """Return (problems, report lines) for the generated item against the DLC item."""
    fails: list[str] = []
    root = parse(out_dir / ITEM_PATH)
    overrides = [c for c in root if isinstance(c.tag, str)]
    if root.tag != "Items" or len(overrides) != 1 or overrides[0].tag != "Override":
        return [f"{ITEM_PATH} must be <Items><Override>, found <{root.tag}>"], []
    items = [c for c in overrides[0] if isinstance(c.tag, str)]
    if len(items) != 1 or low(items[0]).get("identifier") != ITEM:
        found = [low(c).get("identifier") for c in items]
        return [f"{ITEM_PATH} must override only {ITEM}, found {found}"], []
    generated = items[0]

    # Paths: every DLC token was rewritten, none is left bare, all resolve exactly.
    prefix = f"%ModDir:{dlc_name}%/"
    source_tokens = sum(
        len(BARE_MODDIR.findall(v)) for n in source.iter() for v in n.attrib.values()
    )
    rewritten = 0
    for node in generated.iter():
        for key, value in node.attrib.items():
            if BARE_MODDIR.search(value):
                fails.append(f"<{node.tag} {key}={value!r}> still uses bare %ModDir%")
            if value.lower().startswith(prefix.lower()):
                rewritten += 1
                rel = value[len(prefix) :]
                if not exists_exact_case(dlc_dir, rel):
                    fails.append(f"{value!r} is not a file in {dlc_dir} (exact case)")
                node.attrib[key] = "%ModDir%/" + rel
            elif value.startswith("Content/") and "." in value.rsplit("/", 1)[-1]:
                if not (game_dir / value).is_file():
                    fails.append(f"{value!r} is not a file in the game folder")
    if rewritten != source_tokens:
        fails.append(
            f"{rewritten} paths point at the DLC package; the DLC item has "
            f"{source_tokens} %ModDir% paths"
        )

    # Tags: exactly `slowturret` gone, everything else in order.
    before, after = tags_of(source), tags_of(generated)
    if TAG not in [t.lower() for t in before]:
        fails.append(
            f"the DLC {ITEM} no longer has the {TAG!r} tag ({','.join(before)}); "
            "the game changed and this mod may not be needed"
        )
    if after != [t for t in before if t.lower() != TAG]:
        fails.append(f"tags {before} became {after}, not just {TAG} removed")

    # Whole tree: identical once the tags attribute is set aside.
    source_key = next((k for k in source.attrib if k.lower() == "tags"), "tags")
    generated_key = next((k for k in generated.attrib if k.lower() == "tags"), "")
    if generated_key != source_key:
        fails.append(f"tags attribute spelled {generated_key!r}, not {source_key!r}")
    # The game matches %ModDir% in any case; compare the source in one spelling.
    plain = copy.deepcopy(source)
    for node in plain.iter():
        for key, value in node.attrib.items():
            node.attrib[key] = BARE_MODDIR.sub("%ModDir%", value)
    a, b = canon(plain), canon(generated)
    a = (a[0], tuple(kv for kv in a[1] if kv[0] != source_key), *a[2:])
    b = (b[0], tuple(kv for kv in b[1] if kv[0] != generated_key), *b[2:])
    differences = list(diff(a, b))
    fails.extend(f"unexpected difference: {line}" for line in differences)
    report = [
        f"diff (DLC item -> generated, %ModDir% rewrite undone): "
        f"@{source_key}: {','.join(before)!r} -> {','.join(after)!r}",
        f"other differences: {len(differences)}; "
        f"%ModDir% -> %ModDir:{dlc_name}% x{rewritten} (DLC item has {source_tokens})",
    ]
    return fails, report


def rebuild_matches(game_dir: Path, out_dir: Path, config: Path) -> list[str]:
    """Return problems if a fresh build does not reproduce `out_dir` byte for byte."""
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "pkg"
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(BUILD_SCRIPT),
                str(game_dir),
                "--out",
                str(fresh),
                "--config",
                str(config),
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if result.returncode != 0:
            return [f"fresh build failed: {result.stderr.strip()}"]
        return [
            f"{rel} differs from a fresh build (edited by hand or stale)"
            for rel in sorted(EXPECTED_FILES)
            if (fresh / rel).read_bytes() != (out_dir / rel).read_bytes()
        ]


def verify(game_dir: Path, out_dir: Path, config_path: Path) -> list[str]:
    """Print the report and one FAIL line per problem; return the problems."""
    config = load_config(config_path)
    source, dlc_dir, dlc = find_dlc_item(game_dir)
    files = package_files(out_dir)
    fails: list[str] = []
    report: list[str] = []
    if files != EXPECTED_FILES:
        fails.append(f"package holds {sorted(files)}, not {sorted(EXPECTED_FILES)}")
    if EXPECTED_FILES <= files:
        fails += check_filelist(out_dir, config, dlc, game_dir)
        item_fails, report = check_item(
            out_dir, source, dlc_dir, dlc.get("name", ""), game_dir
        )
        fails += item_fails
        fails += rebuild_matches(game_dir, out_dir, config_path)
    for line in report:
        print(line)
    for line in fails:
        print(f"FAIL {line}")
    return fails


def main(argv: list[str] | None = None) -> int:
    """Parse the command line, verify and return the exit code."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("game_dir", type=Path, help="Barotrauma install directory")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="package dir")
    parser.add_argument("--config", type=Path, default=WORKSHOP_CONFIG)
    args = parser.parse_args(argv)
    try:
        fails = verify(args.game_dir, args.out, args.config)
    except (VerifyError, OSError) as err:
        print(f"FAIL {err}")
        return 1
    if fails:
        return 1
    print(f"OK {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
