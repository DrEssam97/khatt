"""Tests for the bundled-font registry and user font files."""

from __future__ import annotations

import shutil
import struct
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest
from cli_runner import invoke
from PIL import Image

import khatt
from khatt import fonts
from khatt.cli import main
from khatt.fonts import available_fonts, font_path
from khatt.raster import _glyph
from khatt.shaping import REGULAR_WEIGHT, _load_font, variations


def test_all_registered_fonts_exist_on_disk() -> None:
    for name in available_fonts():
        assert font_path(name).is_file()


def test_lookup_is_case_insensitive() -> None:
    assert font_path("Amiri") == font_path("amiri")


def test_unknown_font_raises_with_available_names() -> None:
    with pytest.raises(KeyError, match="amiri"):
        font_path("definitely-not-a-font")


def test_amiri_is_bundled() -> None:
    assert "amiri" in available_fonts()


def test_every_font_family_has_a_license() -> None:
    licenses_dir = font_path("amiri").parent / "LICENSES"
    assert licenses_dir.is_dir()
    assert any(licenses_dir.iterdir())


def to_woff(sfnt: bytes) -> bytes:
    """Wrap a TrueType font as an (uncompressed) WOFF 1.0 web font."""
    flavor, count = struct.unpack(">IH", sfnt[:6])
    records = [struct.unpack(">4sIII", sfnt[12 + 16 * i : 28 + 16 * i]) for i in range(count)]
    offset = 44 + 20 * count
    directory, data = b"", b""
    for tag, checksum, start, length in records:
        directory += struct.pack(">4sIIII", tag, offset + len(data), length, length, checksum)
        table = sfnt[start : start + length]
        data += table + b"\0" * (-len(table) % 4)
    sfnt_size = 12 + 16 * count + sum(length + (-length % 4) for *_, length in records)
    length = 44 + len(directory) + len(data)
    # signature, flavor, length, numTables, reserved, totalSfntSize, version 1.0,
    # then no metadata or private blocks.
    header = struct.pack(
        ">4sIIHHIHH5I", b"wOFF", flavor, length, count, 0, sfnt_size, 1, 0, *[0] * 5
    )
    return header + directory + data


class TestFontFiles:
    @pytest.fixture
    def amiri_copy(self, tmp_path: Path) -> Path:
        """The bundled Amiri copied under a non-ASCII directory and file name."""
        folder = tmp_path / "خطوط"
        folder.mkdir()
        return Path(shutil.copy(font_path("amiri"), folder / "أميري.ttf"))

    def test_path_resolves_to_the_file(self, amiri_copy: Path) -> None:
        assert font_path(amiri_copy) == amiri_copy.resolve()
        assert font_path(str(amiri_copy)) == amiri_copy.resolve()

    def test_relative_path(self, amiri_copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(amiri_copy.parent)
        assert font_path("أميري.ttf") == amiri_copy.resolve()

    def test_renders_like_the_bundled_font(self, amiri_copy: Path) -> None:
        assert khatt.render("مرحبا بالعالم", font=amiri_copy) == khatt.render("مرحبا بالعالم")
        own = khatt.render_image("خط", font=str(amiri_copy))
        bundled = khatt.render_image("خط")
        assert own is not None
        assert bundled is not None
        assert own.tobytes() == bundled.tobytes()

    def test_draws_like_the_bundled_font(self, amiri_copy: Path) -> None:
        def draw(font: fonts.Font) -> bytes:
            image = Image.new("RGB", (400, 200), "white")
            khatt.draw_text(image, (380, 10), "مرحبا", font=font, anchor="ra")
            khatt.overlay(image, "شهادة تقدير", (10, 100, 390, 190), font=font)
            return image.tobytes()

        assert draw(amiri_copy) == draw("amiri")

    def test_bundled_name_wins_over_a_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "amiri").write_bytes(b"not a font")
        monkeypatch.chdir(tmp_path)
        assert font_path("amiri") == font_path("AMIRI")
        assert font_path("amiri").parent == Path(fonts.__file__).resolve().parent

    @pytest.mark.parametrize("missing", ["missing.ttf", Path("no/such/font.otf"), "", "."])
    def test_missing_file(self, missing: str | Path) -> None:
        with pytest.raises(KeyError, match=r"available fonts: amiri.*\.ttf"):
            font_path(missing)

    def test_not_a_font(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.ttf"
        bad.write_bytes(b"definitely not a font")
        with pytest.raises(ValueError, match="not a TrueType or OpenType font"):
            font_path(bad)
        with pytest.raises(ValueError, match="not a TrueType or OpenType font"):
            khatt.render("خط", font=bad)

    def test_web_font(self, tmp_path: Path) -> None:
        woff = tmp_path / "amiri.woff"
        woff.write_bytes(to_woff(font_path("amiri").read_bytes()))
        with pytest.raises(ValueError, match=r"web font .*\.ttf or \.otf"):
            font_path(woff)

    def test_bitmap_only_font(self, amiri_copy: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        class NoOutlines:
            data = b""

        class BitmapFace:
            glyph_count = 10

            def __init__(self, data: bytes) -> None:
                pass

            def reference_table(self, tag: str) -> NoOutlines:
                return NoOutlines()

        monkeypatch.setattr(fonts.hb, "Face", BitmapFace)
        fonts._check_font_file.cache_clear()
        try:
            with pytest.raises(ValueError, match="bitmap-only"):
                font_path(amiri_copy)
        finally:
            fonts._check_font_file.cache_clear()

    def test_cli_font_file(self, amiri_copy: Path, tmp_path: Path) -> None:
        own = invoke(main, ["خط", "-w", "40", "--font", str(amiri_copy)])
        bundled = invoke(main, ["خط", "-w", "40"])
        assert own.exit_code == 0
        assert own.output == bundled.output

        bad = tmp_path / "bad.otf"
        bad.write_bytes(b"nope")
        result = invoke(main, ["خط", "--font", str(bad)])
        assert result.exit_code == 2
        assert "error: cannot load font file" in result.output


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("amiri", {}),  # static font: nothing to set
        ("cairo", {"wght": REGULAR_WEIGHT}),
        ("noto-naskh", {"wght": REGULAR_WEIGHT}),
        ("rubik", {"wght": REGULAR_WEIGHT}),  # its default instance is Light (300)
    ],
)
def test_variable_fonts_render_at_regular_weight(name: str, expected: dict[str, float]) -> None:
    assert variations(font_path(name)) == expected


def test_glyphs_are_drawn_at_the_instance_harfbuzz_shapes() -> None:
    import uharfbuzz as hb

    path = str(font_path("rubik"))  # its default instance is Light (300), drawn at 400
    gid = khatt.shaping.shape("ب", path)[0].gid
    regular = _glyph(path, gid, 120)
    font = hb.Font(_load_font(path).face)  # the default instance
    drawer = hb.RasterDraw()
    scale = 120 / font.face.upem
    drawer.transform = (scale, 0.0, 0.0, scale, 0.0, 0.0)
    drawer.draw_glyph(font, gid)
    light = drawer.render()
    assert regular.image is not None
    light_ink = bytes(light.buffer).count(0)
    regular_ink = regular.image.tobytes().count(0)
    assert regular_ink < light_ink  # more ink: fewer empty pixels at the heavier weight


class TestMissingCharacters:
    def test_bundled_fonts_cover_arabic_persian_and_latin(self) -> None:
        text = "بِسْمِ اللَّهِ الرَّحْمَٰنِ — پ چ ژ گ — Khatt 2026 ٠١٢"
        for name in available_fonts():
            assert khatt.missing_characters(text, name) == [], name

    def test_urdu_letters_rubik_lacks(self) -> None:
        assert khatt.missing_characters("پاکستان ے ٹ ڈ", "amiri") == []
        assert khatt.missing_characters("ٹیکسی ے", "rubik") == ["ٹ", "ے"]

    def test_each_once_in_logical_order(self) -> None:
        # Right-to-left text: in the order typed, not the order displayed.
        assert khatt.missing_characters("ے 😀 ٹ 😀 ے", "rubik") == ["ے", "😀", "ٹ"]

    def test_a_missing_diacritic_is_reported_not_its_letter(self) -> None:
        assert khatt.missing_characters("بٟت", "rubik") == ["ٟ"]

    def test_stripped_diacritics_are_not_missing(self) -> None:
        # As drawing with keep_tashkeel=False, or render(), would skip nothing.
        assert khatt.missing_characters("بٟت", "rubik", keep_tashkeel=False) == []

    def test_invisible_characters_and_line_breaks_are_not_missing(self) -> None:
        text = "لا‍م‌ا‏ب\nسطر\tآخر\r\nKhatt"
        assert khatt.missing_characters(text, "amiri") == []

    def test_empty_text(self) -> None:
        assert khatt.missing_characters("", "amiri") == []

    def test_names_exactly_what_drawing_skips(self) -> None:
        text = "خط ے 😀 ✓ a͙ ٹ\nسطر"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            khatt.draw_text(Image.new("RGB", (900, 300), "white"), (10, 10), text, font="rubik")
        skipped = {
            str(w.message).split("'")[1]
            for w in caught
            if issubclass(w.category, khatt.UnsupportedCharacterWarning)
        }
        assert skipped == set(khatt.missing_characters(text, "rubik"))
        assert len(skipped) == 5

    def test_font_file(self, tmp_path: Path) -> None:
        copy = Path(shutil.copy(font_path("rubik"), tmp_path / "brand.ttf"))
        assert khatt.missing_characters("ے", copy) == ["ے"]

    def test_unknown_font(self) -> None:
        with pytest.raises(KeyError):
            khatt.missing_characters("خط", "nope")


class TestStyles:
    @pytest.mark.parametrize(
        ("style", "font"),
        [
            ("naskh", "amiri"),
            ("display", "lalezar"),
            ("modern", "cairo"),
        ],
    )
    def test_a_style_means_a_bundled_font(self, style: str, font: str) -> None:
        assert font_path(style) == font_path(font)

    def test_styles_ignore_case(self) -> None:
        assert font_path(" NASKH ") == font_path("amiri")

    def test_styles_are_not_listed_as_fonts(self) -> None:
        assert "naskh" not in available_fonts()

    def test_styles_work_where_a_font_is_taken(self) -> None:
        assert khatt.render("خط", font="display").strip()


class TestMovedFonts:
    """Fonts khatt bundled before 0.19 now come with khatt-fonts, and say so."""

    @pytest.mark.parametrize("name", ["rakkas", "Reem-Kufi", "aref-ruqaa", "kufi", " ruqaa "])
    def test_without_the_pack(self, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setitem(sys.modules, "khatt_fonts", None)
        with pytest.raises(
            KeyError, match=r'khatt-fonts package since khatt 0\.19: pip install "khatt\[fonts\]"'
        ):
            font_path(name)

    def test_with_an_older_pack(self, monkeypatch: pytest.MonkeyPatch) -> None:
        stand_in = SimpleNamespace(fonts=lambda: {"demo": font_path("amiri")}, styles=dict)
        monkeypatch.setitem(sys.modules, "khatt_fonts", stand_in)
        with pytest.raises(KeyError, match="pip install -U khatt-fonts"):
            font_path("rakkas")


class TestFontPack:
    """The hook into the optional khatt-fonts package, with a stand-in for it."""

    @pytest.fixture
    def pack(self, monkeypatch: pytest.MonkeyPatch) -> Path:
        path = font_path("amiri")
        stand_in = SimpleNamespace(
            fonts=lambda: {"demo": path, "other": path},
            styles=lambda: {"fancy": ["other", "demo"], "naskh": ["demo"]},
        )
        monkeypatch.setitem(sys.modules, "khatt_fonts", stand_in)
        return path

    def test_fonts_are_listed_with_the_bundled_ones(self, pack: Path) -> None:
        assert {"amiri", "lalezar", "demo", "other"} <= set(available_fonts())
        assert available_fonts() == sorted(available_fonts())

    def test_a_font_by_name(self, pack: Path) -> None:
        assert font_path(" DEMO ") == pack

    def test_a_style_only_the_pack_has_means_its_first_font(self, pack: Path) -> None:
        assert font_path("fancy") == pack

    def test_a_bundled_style_stays_bundled(self, pack: Path) -> None:
        assert font_path("naskh").name == "Amiri-Regular.ttf"

    def test_styles_are_not_listed_as_fonts(self, pack: Path) -> None:
        assert "fancy" not in available_fonts()

    def test_unknown_names_list_the_pack(self, pack: Path) -> None:
        with pytest.raises(KeyError, match="demo") as caught:
            font_path("nope")
        assert "khatt-fonts" not in str(caught.value)

    def test_without_the_pack_the_error_says_where_to_get_it(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setitem(sys.modules, "khatt_fonts", None)  # import raises ImportError
        assert "demo" not in available_fonts()
        with pytest.raises(KeyError, match=r"pip install \"khatt\[fonts\]\""):
            font_path("nastaliq")
