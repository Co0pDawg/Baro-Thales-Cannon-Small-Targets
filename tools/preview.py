"""Generate the Steam Workshop preview image for Thales Cannon Small Targets.

The preview is a 512x512 PNG: the Thales Arc Cannon (base, barrel and rail sprites,
cut from the installed Home & Harbor DLC's texture at the positions its item XML
gives) over a generated dark gradient, with the title in a font from the game and a
black outline. The output is deterministic and the PNG carries no metadata.

Usage: python -I tools/preview.py "<Barotrauma install dir>" [--out FILE]
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUT = (
    REPO_DIR / "docs" / "workshop" / "previews" / "thales-cannon-small-targets.png"
)
DLC_DIR = Path("DLC") / "Home & Harbor"
ITEM_XML = DLC_DIR / "Content" / "Items" / "Weapons" / "ThalesCannon.xml"
TITLE_FONT = Path("Content") / "Fonts" / "SourceCodePro-Semibold.otf"
MODDIR_TOKEN = "%moddir%"
ITEM_ID = "thalescannon"

SIZE = 512
CANNON_BOX = (440, 300)  # the cannon is scaled to fit this (width, height)
CANNON_TOP = 22
TITLE_LINES = ("Thales Cannon", "Small Targets")
TITLE_SIZE = 54
TITLE_BOTTOM_MARGIN = 24
LINE_GAP = 4
OUTLINE_WIDTH = 5


class PreviewError(Exception):
    """Raised when the game data does not contain what the preview needs."""


def pair(value: str | None, what: str) -> tuple[float, float]:
    """Parse an "x, y" attribute value."""
    if value is None:
        raise PreviewError(f"{ITEM_ID}: missing {what}")
    x, y = (float(part) for part in value.split(","))
    return x, y


def cut(game_dir: Path, sprite: ET.Element | None, what: str) -> Image.Image:
    """Cut a sprite out of its texture, as its `texture` and `sourcerect` say."""
    if sprite is None:
        raise PreviewError(f"{ITEM_ID}: no {what}")
    texture = sprite.get("texture") or ""
    if not texture.lower().startswith(MODDIR_TOKEN):
        raise PreviewError(f"{ITEM_ID}: {what} texture {texture!r} is not in the DLC")
    path = game_dir / DLC_DIR / texture[len(MODDIR_TOKEN) :].lstrip("/")
    x, y, w, h = (int(part) for part in (sprite.get("sourcerect") or "").split(","))
    with Image.open(path) as sheet:
        return sheet.convert("RGBA").crop((x, y, x + w, y + h))


def cannon(game_dir: Path) -> Image.Image:
    """Assemble the cannon at rest from the DLC item's sprites, cropped to fit."""
    root = ET.parse(game_dir / ITEM_XML).getroot()
    item = next((i for i in root.iter("Item") if i.get("identifier") == ITEM_ID), None)
    if item is None:
        raise PreviewError(f"no {ITEM_ID} item in {ITEM_XML}")
    turret = item.find("Turret")
    if turret is None:
        raise PreviewError(f"{ITEM_ID}: no Turret")
    barrel_el = turret.find("BarrelSprite")
    base = cut(game_dir, item.find("Sprite"), "Sprite")
    barrel = cut(game_dir, barrel_el, "BarrelSprite")
    rail = cut(game_dir, turret.find("RailSprite"), "RailSprite")
    origin = None if barrel_el is None else barrel_el.get("origin")
    barrel_origin = pair(origin, "barrel origin")
    pivot = pair(turret.get("barrelpos"), "barrelpos")

    layer = Image.new("RGBA", (base.width * 2, base.height * 3), (0, 0, 0, 0))
    left, top = base.width // 2, base.height * 3 // 2
    px, py = left + round(pivot[0]), top + round(pivot[1])
    # Back to front, as the sprites' depth values order them.
    bx = px - round(barrel.width * barrel_origin[0])
    by = py - round(barrel.height * barrel_origin[1])
    layer.alpha_composite(barrel, (bx, by))
    # The two charge prongs, at rest: no charge offset or rotation.
    for prong_el in turret.findall("ChargeSprite"):
        prong = cut(game_dir, prong_el, "ChargeSprite")
        ox, oy = pair(prong_el.get("origin"), "charge sprite origin")
        layer.alpha_composite(
            prong, (px - round(prong.width * ox), py - round(prong.height * oy))
        )
    layer.alpha_composite(base, (left, top))
    layer.alpha_composite(rail, (px - rail.width // 2, py - rail.height // 2))
    box = layer.getbbox()
    if box is None:
        raise PreviewError(f"{ITEM_ID}: sprites are empty")
    shape = layer.crop(box)
    scale = min(CANNON_BOX[0] / shape.width, CANNON_BOX[1] / shape.height)
    size = (round(shape.width * scale), round(shape.height * scale))
    return shape.resize(size, Image.Resampling.LANCZOS)


def background() -> Image.Image:
    """Return a dark blue-teal vertical gradient."""
    image = Image.new("RGBA", (SIZE, SIZE))
    draw = ImageDraw.Draw(image)
    for row in range(SIZE):
        t = row / (SIZE - 1)
        draw.line(
            [(0, row), (SIZE, row)],
            fill=(int(8 + 10 * t), int(24 + 20 * t), int(40 + 26 * t), 255),
        )
    return image


def render(game_dir: Path) -> Image.Image:
    """Build the preview image."""
    canvas = background()
    gun = cannon(game_dir)
    canvas.alpha_composite(gun, ((SIZE - gun.width) // 2, CANNON_TOP))
    font = ImageFont.truetype(str(game_dir / TITLE_FONT), TITLE_SIZE)
    draw = ImageDraw.Draw(canvas)
    boxes = [
        draw.textbbox((0, 0), line, font=font, stroke_width=OUTLINE_WIDTH)
        for line in TITLE_LINES
    ]
    heights = [int(b[3] - b[1]) for b in boxes]
    y = SIZE - TITLE_BOTTOM_MARGIN - sum(heights) - LINE_GAP * (len(heights) - 1)
    for line, box, height in zip(TITLE_LINES, boxes, heights, strict=True):
        x = (SIZE - int(box[2] - box[0])) // 2 - int(box[0])
        draw.text(
            (x, y - int(box[1])),
            line,
            font=font,
            fill=(236, 246, 255, 255),
            stroke_width=OUTLINE_WIDTH,
            stroke_fill=(0, 0, 0, 255),
        )
        y += height + LINE_GAP
    return canvas.convert("RGB")


def main(argv: list[str] | None = None) -> int:
    """Write the preview and print its size."""
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0] if __doc__ else ""
    )
    parser.add_argument("game_dir", type=Path, help="Barotrauma install folder")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output PNG")
    args = parser.parse_args(argv)
    try:
        image = render(args.game_dir)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        image.save(args.out, format="PNG", optimize=True)
    except (PreviewError, OSError, ValueError, ET.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{args.out}: {image.width}x{image.height}, {args.out.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
