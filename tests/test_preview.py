"""Tests for tools/preview.py on an invented texture and item XML (no game needed)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PIL")

from PIL import Image  # noqa: E402

import preview  # noqa: E402

ITEM_XML = """<Items>
  <Item identifier="thalescannon">
    <Sprite texture="%ModDir%/Content/Sheet.png" sourcerect="0,0,8,6" />
    <Turret barrelpos="4, 2">
      <BarrelSprite texture="%ModDir%/Content/Sheet.png" sourcerect="8,0,2,8"
        origin="0.5, 0.8" />
      <ChargeSprite texture="%ModDir%/Content/Sheet.png" sourcerect="10,0,2,8"
        origin="1.25, 0.75" />
      <RailSprite texture="%ModDir%/Content/Sheet.png" sourcerect="12,0,4,4" />
    </Turret>
  </Item>
</Items>"""


@pytest.fixture
def game(tmp_path: Path) -> Path:
    """Return an invented game folder with a 16x8 opaque texture and the item XML."""
    root = tmp_path / "game"
    xml = root / preview.ITEM_XML
    xml.parent.mkdir(parents=True)
    xml.write_text(ITEM_XML, encoding="utf-8")
    sheet = root / preview.DLC_DIR / "Content" / "Sheet.png"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (16, 8), (200, 100, 50, 255)).save(sheet)
    return root


def set_xml(game: Path, old: str, new: str) -> None:
    """Replace every occurrence of `old` in the invented item XML."""
    path = game / preview.ITEM_XML
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_pair_parses_and_names_bad_values() -> None:
    """Parse "x, y"; name the attribute when it is missing or malformed."""
    assert preview.pair("0.5, 0.8", "origin") == (0.5, 0.8)
    with pytest.raises(preview.PreviewError, match="missing BarrelSprite origin"):
        preview.pair(None, "BarrelSprite origin")
    with pytest.raises(preview.PreviewError, match="barrelpos '1,2,3'"):
        preview.pair("1,2,3", "barrelpos")


def test_cannon_fits_the_box(game: Path) -> None:
    """Assemble the sprites and scale the result to fit CANNON_BOX."""
    image = preview.cannon(game)
    assert image.mode == "RGBA"
    assert image.width <= preview.CANNON_BOX[0]
    assert image.height <= preview.CANNON_BOX[1]
    assert max(
        image.width / preview.CANNON_BOX[0], image.height / preview.CANNON_BOX[1]
    ) == pytest.approx(1, abs=0.01)


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [
        ('identifier="thalescannon"', 'identifier="other"', "no thalescannon item"),
        ("Turret", "Mount", "no Turret"),
        ("<RailSprite ", "<Rail ", "no RailSprite"),
        ("<BarrelSprite ", "<Barrel ", "no BarrelSprite"),
        (
            '"%ModDir%/Content/Sheet.png" sourcerect="0,0,8,6"',
            '"Content/Sheet.png" sourcerect="0,0,8,6"',
            "Sprite texture 'Content/Sheet.png' is not in the DLC",
        ),
        ('sourcerect="8,0,2,8"', 'sourcerect="8,0,2"', "BarrelSprite sourcerect"),
        ('origin="1.25, 0.75"', 'origin="left"', "ChargeSprite origin 'left'"),
        ('barrelpos="4, 2"', "", "missing barrelpos"),
        ('Sheet.png" sourcerect="0,0', 'Gone.png" sourcerect="0,0', "Gone.png"),
        ("</Items>", "", "ThalesCannon.xml: not valid XML"),
    ],
)
def test_cannon_names_what_is_wrong(game: Path, old: str, new: str, match: str) -> None:
    """Fail with a PreviewError naming the sprite, attribute or file."""
    set_xml(game, old, new)
    with pytest.raises(preview.PreviewError, match=match):
        preview.cannon(game)


def test_cannon_refuses_transparent_sprites(game: Path) -> None:
    """Fail when every sprite is fully transparent, instead of an empty preview."""
    sheet = game / preview.DLC_DIR / "Content" / "Sheet.png"
    Image.new("RGBA", (16, 8), (0, 0, 0, 0)).save(sheet)
    with pytest.raises(preview.PreviewError, match="sprites are empty"):
        preview.cannon(game)


def test_render_names_a_missing_font(game: Path) -> None:
    """Name the font path when the game's title font cannot be opened."""
    with pytest.raises(preview.PreviewError, match="SourceCodePro-Semibold.otf"):
        preview.render(game)


def test_main_reports_errors(game: Path, tmp_path: Path) -> None:
    """Exit 1 without writing a file when the preview cannot be made."""
    out = tmp_path / "out.png"
    assert preview.main([str(game), "--out", str(out)]) == 1
    assert not out.exists()
