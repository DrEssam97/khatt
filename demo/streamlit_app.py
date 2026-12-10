"""khatt in the browser: the Streamlit Community Cloud demo.

Run it locally with ``pip install -r demo/requirements.txt`` and
``streamlit run demo/streamlit_app.py``.
"""

from __future__ import annotations

import io
import json
import tempfile
import zipfile
from pathlib import Path

import streamlit as st
from PIL import Image, ImageDraw, ImageFont, features

import khatt

MAX_CHARS = 200
FONTS = khatt.list_fonts()
REPO = "https://github.com/DrEssam97/khatt"
DOCS = "https://dressam97.github.io/khatt/"
EXAMPLES = ["مرحبا بالعالم", "خط جميل", "السعر 25 ريالا", "الخط العربي فن جميل"]
POEM = (
    "الخيل والليل والبيداء تعرفني والسيف والرمح والقرطاس والقلم "
    "صحبت في الفلوات الوحش منفردا حتى تعجب مني القور والأكم"
)
VERSES = (
    "الخيل والليل والبيداء تعرفني *** والسيف والرمح والقرطاس والقلم\n"
    "صحبت في الفلوات الوحش منفردا *** حتى تعجب مني القور والأكم"
)
PARAGRAPH = (
    "الخط العربي فن جميل، تتصل حروفه وتمتد في السطر بالكشيدة حتى يملأ النص عرضه "
    "كما في الكتب المطبوعة، فلا تتسع المسافات بين الكلمات وحدها."
)
OCR_TEXTS = "مرحبا بالعالم\nالسعر 25 ريالا\nشارع الملك فهد\nكتاب اللغة العربية\nموعدنا يوم الخميس"
RECEIPT = "قهوة عربية | 12.00\nكعك بالتمر | 8.50\n---\nالمجموع | 20.50"
CSS = """
<style>
/* Arabic typed into the boxes reads right to left. */
input, textarea { unicode-bidi: plaintext; text-align: start; }
/* Pictures sit on a soft card, so white and transparent ones both read well. */
[data-testid="stImage"] img { border-radius: 10px; border: 1px solid rgba(128, 128, 128, 0.3); }
.verdict { font-weight: 600; margin: 0.2rem 0 0.4rem; }
.verdict.bad { color: #d9534f; }
.verdict.good { color: #2e9e5b; }
/* Zakhrafa results big enough to read before copying. */
.st-key-zakhrafa code { font-size: 1.35rem !important; }
.footer { opacity: 0.7; font-size: 0.85rem; text-align: center; margin-top: 2.5rem; }
</style>
"""


def _png(image: Image.Image | None) -> bytes | None:
    if image is None:
        return None
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def _short(text: str, limit: int = 24) -> str:
    text = text.replace("\n", " ")
    return text if len(text) <= limit else text[:limit] + "..."


# Cached: the same inputs from many visitors are drawn once.
@st.cache_data(max_entries=256, show_spinner=False)
def compare(text: str, font: str, size: int) -> tuple[bytes, bytes]:
    pil_font = ImageFont.truetype(str(khatt.font_path(font)), size)
    shaped = khatt.text_bbox(text, font=font, size_px=size)
    plain = pil_font.getbbox(text)
    margin = 40
    width = round(max(shaped[2] - shaped[0], plain[2] - plain[0])) + 2 * margin
    height = round(max(shaped[3] - shaped[1], plain[3] - plain[1])) + 2 * margin
    width, height = max(width, 640), max(height, 160)
    before = Image.new("RGB", (width, height), "white")
    after = before.copy()
    # Both right-aligned and centred vertically, as Arabic is set.
    middle = (width - margin, height / 2)
    ImageDraw.Draw(before).text(middle, text, font=pil_font, fill="black", anchor="rm")
    khatt.draw_text(after, middle, text, font=font, size_px=size, anchor="rm")
    return _png(before) or b"", _png(after) or b""


@st.cache_data(max_entries=256, show_spinner=False)
def art(text: str, effect: str, font: str, curve: str | None) -> bytes | None:
    image = khatt.word_art(text, effect=effect, font=font, size_px=140, curve=curve, padding=20)
    return _png(image)


@st.cache_data(max_entries=128, show_spinner=False)
def shape(text: str, outline: str, font: str, effect: str | None) -> bytes | None:
    image = khatt.calligram(text, outline, width=700, font=font, effect=effect, background="white")
    return _png(image)


@st.cache_data(max_entries=64, show_spinner=False)
def poem(verses: str, font: str) -> bytes | None:
    return _png(khatt.poem(verses, font=font, size_px=40, background="white", padding=30))


@st.cache_data(max_entries=64, show_spinner=False)
def paragraph(text: str, font: str, align: str) -> bytes:
    image = Image.new("RGB", (440, 900), "white")
    khatt.draw_text(
        image, (415, 25), text, font=font, size_px=28, align=align, max_width=390, anchor="ra"
    )
    ink = Image.eval(image.convert("L"), lambda v: 255 - v).getbbox() or (0, 0, 440, 60)
    return _png(image.crop((0, 0, 440, ink[3] + 25))) or b""


@st.cache_data(max_entries=128, show_spinner=False)
def caption(text: str, word: int, font: str) -> bytes:
    # A dark blue gradient stands in for a video frame.
    light = Image.linear_gradient("L").resize((960, 540))
    frame = Image.merge(
        "RGB",
        (
            light.point(lambda v: 10 + v // 8),
            light.point(lambda v: 20 + v // 6),
            light.point(lambda v: 50 + v // 3),
        ),
    )
    spans = []
    start = 0
    for index, piece in enumerate(text.split(" ")):
        if index == word:
            spans.append(khatt.Span(start, start + len(piece), "#ffd400"))
        start += len(piece) + 1
    line = khatt.caption_image(
        text,
        font=font,
        font_size=52,
        color="white",
        stroke_color="black",
        stroke_width=3,
        spans=spans,
    )
    frame.paste(line, ((960 - line.width) // 2, 540 - line.height - 40), line)
    return _png(frame) or b""


Ocr = tuple[tuple[str, ...], tuple[str, ...], int, float, float, float, int]


def _ocr_options(args: Ocr) -> dict:
    _, fonts, size, rotate, blur, noise, seed = args
    return {
        "fonts": fonts,
        "size_px": size,
        "rotate": rotate,
        "blur": blur,
        "noise": noise,
        "seed": seed,
    }


@st.cache_data(max_entries=32, show_spinner=False)
def ocr(args: Ocr) -> list[tuple[bytes, str, str, list[list[int]]]]:
    lines = khatt.ocr_lines(args[0], **_ocr_options(args))
    return [
        (_png(line.image) or b"", line.text, line.font, [list(word.box) for word in line.words])
        for line in lines
    ]


@st.cache_data(max_entries=32, show_spinner=False)
def ocr_zip(args: Ocr) -> bytes:
    out = io.BytesIO()
    with tempfile.TemporaryDirectory() as folder:
        khatt.write_ocr_dataset(args[0], folder, **_ocr_options(args))
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(Path(folder).rglob("*")):
                if path.is_file():
                    archive.write(path, Path("khatt-ocr") / path.relative_to(folder))
    return out.getvalue()


@st.cache_data(max_entries=64, show_spinner=False)
def receipt(body: str, title: str, footer: str, width: str) -> bytes:
    rows: list[str | tuple[str, str]] = []
    for line in body.splitlines():
        start, bar, end = line.partition("|")
        rows.append((start.strip(), end.strip()) if bar else line.strip())
    return _png(khatt.receipt_image(rows, width=width, title=title, footer=footer)) or b""


@st.cache_data(max_entries=128, show_spinner=False)
def svg(text: str, font: str, size: int) -> str | None:
    return khatt.render_svg(text, font=font, size_px=size, padding=10)


@st.cache_data(max_entries=256, show_spinner=False)
def terminal(
    text: str, style: str, font: str, palette: str | None, frame: str | None
) -> tuple[str, bytes | None]:
    drawing = khatt.render(text, font=font, style=style, width=80, size=None)
    if frame:
        drawing = khatt.frame_art(drawing, frame)
    picture = khatt.art_to_image(
        drawing, fg="#f5d76e", bg="#16161d", cell_width=10, palette=palette
    )
    return drawing, _png(picture)


@st.cache_data(max_entries=128, show_spinner=False)
def drawn(text: str, font: str) -> bytes:
    box = khatt.text_bbox(text, font=font, size_px=64)
    image = Image.new("RGB", (max(400, round(box[2] - box[0]) + 60), 140), "white")
    khatt.draw_text(image, (image.width - 30, 70), text, font=font, size_px=64, anchor="rm")
    return _png(image) or b""


def text_input(
    label: str, value: str, key: str, *, area: bool = False, limit: int = MAX_CHARS
) -> str | None:
    widget = st.text_area if area else st.text_input
    hint = "No Arabic keyboard? Edit the sample text, or paste some from anywhere."
    text = (widget(label, value, key=key, help=hint) or "").strip()[:limit]
    if not text:
        st.info("Type some Arabic text to see it drawn.")
        return None
    return text


def result(
    picture: bytes | None,
    name: str,
    code: str,
    *,
    width: int | None = None,
    language: str = "python",
) -> None:
    """A drawn picture, a download button for it, and the khatt line that drew it."""
    if picture is None:
        st.warning("Nothing to draw: the text has no letters the font can show.")
        return
    if width is None:
        st.image(picture)
    else:
        st.image(picture, width=width)
    left, right = st.columns([5, 1])
    left.code(code, language=language)
    right.download_button("Download PNG", picture, f"{name}.png", "image/png", key=name)


st.set_page_config(
    page_title="khatt: Arabic text in Python images",
    page_icon="✒️",
    layout="wide",
    menu_items={"Get help": f"{REPO}#readme", "Report a bug": f"{REPO}/issues"},
)
st.markdown(CSS, unsafe_allow_html=True)

heading, links = st.columns([3, 2], vertical_alignment="center")
with heading:
    st.title("khatt  ·  خَطّ")
    st.markdown(
        "Arabic text drawn **correctly** into Python images: joined, right to left, with "
        "vowel marks in place. No system libraries, the same on Windows, macOS and Linux."
    )
with links:
    star, docs, pypi = st.columns([2, 1, 1])
    star.link_button(
        "Star on GitHub", REPO, icon=":material/star:", type="primary", width="stretch"
    )
    docs.link_button("Docs", DOCS, icon=":material/menu_book:", width="stretch")
    pypi.link_button(
        "PyPI", "https://pypi.org/project/khatt/", icon=":material/inventory_2:", width="stretch"
    )
    st.code("pip install khatt", language="bash")

(
    compare_tab,
    ocr_tab,
    caption_tab,
    art_tab,
    shape_tab,
    poetry_tab,
    svg_tab,
    receipt_tab,
    terminal_tab,
    zakhrafa_tab,
) = st.tabs(
    [
        ":material/compare: Pillow vs khatt",
        ":material/document_scanner: OCR data",
        ":material/subtitles: Captions",
        ":material/auto_awesome: Word art",
        ":material/favorite: Shapes",
        ":material/menu_book: Poetry",
        ":material/polyline: SVG",
        ":material/receipt_long: Receipts",
        ":material/terminal: Terminal",
        ":material/brush: Zakhrafa",
    ]
)

with compare_tab:
    st.markdown(
        "**Arabic letters change shape to join their neighbours, and read right to left.** "
        "On the left, Pillow draws each letter on its own and backwards. On the right, khatt "
        "draws the same text the way it should look."
    )
    example = st.pills("Try an example", EXAMPLES, default=EXAMPLES[0])
    left, middle, right = st.columns([2, 1, 1])
    with left:
        text = text_input("Or type your own", example or EXAMPLES[0], key=f"compare-{example}")
    font = middle.selectbox("Font", FONTS, index=FONTS.index("amiri"), key="compare-font")
    size = right.slider("Size (px)", 32, 120, 72, step=4)
    if text:
        before, after = compare(text, font, size)
        width, height = Image.open(io.BytesIO(before)).size
        pillow_column, khatt_column = st.columns(2, gap="large")
        with pillow_column:
            st.markdown(
                '<p class="verdict bad">✗ Pillow <code>ImageDraw.text</code></p>',
                unsafe_allow_html=True,
            )
            st.image(before)
        with khatt_column:
            st.markdown(
                '<p class="verdict good">✓ khatt <code>draw_text</code></p>',
                unsafe_allow_html=True,
            )
            st.image(after)
        st.code(
            "from PIL import Image\nimport khatt\n\n"
            f'image = Image.new("RGB", ({width}, {height}), "white")\n'
            f'khatt.draw_text(image, ({width - 40}, {height // 2}), "{_short(text, 60)}", '
            f'font="{font}", '
            f'size_px={size}, anchor="rm")\n'
            'image.save("arabic.png")',
            language="python",
        )
        if features.check("raqm"):
            st.caption("Pillow on this server has Raqm, so it can shape Arabic too.")
        else:
            st.caption(
                "Why Pillow breaks it: Pillow's wheels include Raqm, its text layout engine, but "
                "Raqm only works when the FriBiDi library is installed on the system. It isn't "
                "on this server, so Pillow draws each letter on its own, left to right. khatt "
                "needs neither."
            )

with art_tab:
    columns = st.columns([2, 1, 1, 1])
    with columns[0]:
        text = text_input("Text", "خط جميل", key="art-text")
    effect = columns[1].selectbox(
        "Effect", khatt.list_effects(), index=khatt.list_effects().index("gold")
    )
    font = columns[2].selectbox("Font", FONTS, index=FONTS.index("lalezar"), key="art-font")
    curve = columns[3].selectbox("Curve", ["none", *khatt.list_curves()])
    if text:
        bend = None if curve == "none" else curve
        with st.spinner("Drawing..."):
            picture = art(text, effect, font, bend)
        extra = "" if bend is None else f', curve="{bend}"'
        code = f'khatt.word_art("{_short(text)}", effect="{effect}", font="{font}"{extra})'
        result(picture, f"khatt-{effect}", code)

with shape_tab:
    st.caption(
        "Each line is stretched with kashida (ـ) to fill the shape, as a calligrapher would."
    )
    columns = st.columns([2, 1, 1, 1])
    with columns[0]:
        text = text_input("Text", POEM, key="shape-text", area=True)
    outline = columns[1].selectbox(
        "Shape", khatt.list_shapes(), index=khatt.list_shapes().index("heart")
    )
    font = columns[2].selectbox("Font", FONTS, index=FONTS.index("amiri"), key="shape-font")
    effect = columns[3].selectbox("Effect", ["none", *khatt.list_effects()], key="shape-effect")
    if text:
        look = None if effect == "none" else effect
        with st.spinner("Filling the shape..."):
            picture = shape(text, outline, font, look)
        extra = "" if look is None else f', effect="{look}"'
        code = f'khatt.calligram(text, "{outline}", font="{font}"{extra})'
        result(picture, f"khatt-{outline}", code, width=560)

with poetry_tab:
    st.subheader("A poem in two columns")
    st.caption("One verse per line, its halves split by ***. Both columns get straight edges.")
    left, right = st.columns([3, 1])
    with left:
        verses = text_input("Verses", VERSES, key="poem-text", area=True, limit=600)
    font = right.selectbox("Font", FONTS, index=FONTS.index("amiri"), key="poem-font")
    if verses:
        result(poem(verses, font), "khatt-poem", f'khatt.poem(verses, font="{font}")')
    st.subheader("Justified paragraphs")
    st.caption("Lines filled to the width with kashida first, as Arabic books are printed.")
    text = text_input("Paragraph", PARAGRAPH, key="justify-text", area=True, limit=400)
    if text:
        ragged, justified = st.columns(2, gap="large")
        ragged.markdown('`align="right"`')
        ragged.image(paragraph(text, "amiri", "right"))
        justified.markdown('`align="justify"`')
        justified.image(paragraph(text, "amiri", "justify"))
        st.code(
            'khatt.draw_text(image, xy, text, align="justify", max_width=390)', language="python"
        )

with caption_tab:
    st.caption(
        "khatt.video.TextClip replaces moviepy's TextClip, and word_captions lights up each "
        "word as it's said, from Whisper's word timings. Move the slider to light up a word."
    )
    left, right = st.columns([3, 1])
    with left:
        text = text_input("Caption", "أهلا بكم في مدينة القاهرة", key="caption-text", limit=80)
    font = right.selectbox("Font", FONTS, index=FONTS.index("cairo"), key="caption-font")
    if text:
        count = len(text.split(" "))
        word = st.slider("Word being spoken", 1, count, 1) - 1 if count > 1 else 0
        st.image(caption(text, word, font), width=720)
        st.code(
            "from khatt.video import word_captions\n\n"
            "# words: Whisper's word timings\n"
            f'clips = word_captions(words, font="{font}", highlight_color="#ffd400")',
            language="python",
        )

with ocr_tab:
    st.caption(
        "Line images for training Arabic OCR, with labels that match the picture exactly and a "
        "box for every word. Download them as a dataset that Hugging Face datasets and "
        "PaddleOCR both read."
    )
    left, right = st.columns([2, 1])
    with left:
        raw = text_input(
            "One line of text each (up to 30)", OCR_TEXTS, key="ocr-text", area=True, limit=2000
        )
    with right:
        fonts = st.multiselect(
            "Fonts, picked at random", FONTS, default=["amiri", "noto-naskh", "cairo"]
        )
        size = st.slider("Size (px)", 24, 64, 40, step=4, key="ocr-size")
    a, b, c, d = st.columns(4)
    rotate = a.slider("Rotate up to (°)", 0.0, 4.0, 1.0, 0.5)
    blur = b.slider("Blur up to (px)", 0.0, 2.0, 0.5, 0.25)
    noise = c.slider("Noise up to", 0, 30, 8)
    seed = d.number_input("Seed", 0, 9999, 7)
    show_boxes = st.toggle("Show word boxes", value=True)
    if raw and not fonts:
        st.info("Pick at least one font.")
    elif raw:
        texts = tuple(line.strip() for line in raw.splitlines() if line.strip())[:30]
        args: Ocr = (texts, tuple(fonts), size, rotate, blur, float(noise), int(seed))
        with st.spinner("Drawing lines..."):
            lines = ocr(args)
        grid = st.columns(2)
        for number, (png, label, font, boxes) in enumerate(lines[:8]):
            image = Image.open(io.BytesIO(png)).convert("RGB")
            if show_boxes:
                pen = ImageDraw.Draw(image)
                for box in boxes:
                    pen.rectangle(box, outline="#e0457b", width=2)
            grid[number % 2].image(image, caption=f"{label}  ·  {font}, {len(boxes)} words")
        if len(lines) > 8:
            st.caption(f"Showing 8 of {len(lines)} lines. The download has them all.")
        if lines:
            label = {"file_name": "images/000001.png", "text": lines[0][1], "font": lines[0][2]}
            with st.expander("What a label looks like (metadata.jsonl, plus word boxes)"):
                st.code(json.dumps(label, ensure_ascii=False), language="json")
        left, right = st.columns([4, 1])
        left.code(
            f'khatt.write_ocr_dataset(texts, "dataset", fonts={list(fonts)}, '
            f"rotate={rotate}, blur={blur}, noise={noise})",
            language="python",
        )
        right.download_button(
            "Download dataset",
            ocr_zip(args),
            "khatt-ocr.zip",
            "application/zip",
            type="primary",
        )

with receipt_tab:
    st.caption(
        "Receipts for thermal printers: black and white, the printer's exact width, items and "
        "prices on the right sides."
    )
    left, right = st.columns([2, 1])
    with left:
        body = text_input(
            "Lines: item | price, or --- for a divider",
            RECEIPT,
            key="receipt-text",
            area=True,
            limit=600,
        )
    title = right.text_input("Title", "مقهى الخط")
    footer = right.text_input("Footer", "شكرا لزيارتكم")
    width = right.radio("Paper", ["80mm", "58mm"], horizontal=True)
    if body:
        code = f'khatt.receipt_image(rows, width="{width}", title="{_short(title)}")'
        result(receipt(body, title, footer, width), "khatt-receipt", code, width=380)

with svg_tab:
    st.caption("The same text as vector outlines, for the web, design tools and cutting machines.")
    left, middle, right = st.columns([2, 1, 1])
    with left:
        text = text_input("Text", "خط جميل", key="svg-text")
    font = middle.selectbox("Font", FONTS, index=FONTS.index("amiri"), key="svg-font")
    size = right.slider("Size (px)", 48, 200, 120, step=8, key="svg-size")
    if text:
        drawing = svg(text, font, size)
        if drawing:
            st.image(drawing)
            left, right = st.columns([5, 1])
            left.code(
                f'svg = khatt.render_svg("{_short(text)}", font="{font}", size_px={size})',
                language="python",
            )
            right.download_button("Download SVG", drawing, "khatt.svg", "image/svg+xml")

with terminal_tab:
    columns = st.columns([2, 1, 1, 1, 1])
    with columns[0]:
        text = text_input("Text (up to 20 characters)", "خط جميل", key="terminal-text", limit=20)
    style = columns[1].selectbox(
        "Style", khatt.list_styles(), index=khatt.list_styles().index("quadrants")
    )
    font = columns[2].selectbox("Font", FONTS, index=FONTS.index("amiri"), key="terminal-font")
    palettes = ["none", *khatt.list_palettes()]
    palette = columns[3].selectbox("Colours", palettes, index=palettes.index("gold"))
    frame = columns[4].selectbox("Frame", ["none", *khatt.list_frames()])
    if text:
        colours = None if palette == "none" else palette
        border = None if frame == "none" else frame
        drawing, picture = terminal(text, style, font, colours, border)
        flags = "" if colours is None else f" --palette {colours}"
        flags += "" if border is None else f" --frame {border}"
        code = f'khatt "{text}" --style {style} --font {font}{flags}'
        result(picture, f"khatt-{style}", code, language="bash")
        with st.expander("The text itself, to paste into a terminal"):
            st.code(drawing, language=None)

with zakhrafa_tab:
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Zakhrafa")
        st.caption("Decorated names to copy and paste, every join intact.")
        name = text_input("Name", "محمد", key="zakhrafa-text", limit=40)
        if name:
            with st.container(key="zakhrafa"):
                grid = st.columns(2)
                for number, style in enumerate(khatt.list_zakhrafa()):
                    grid[number % 2].code(khatt.zakhrafa(name, style), language=None)
            st.code('khatt.zakhrafa(name, "crown")', language="python")
    with right:
        st.subheader("Arabizi")
        st.caption("Arabic typed in Latin letters and numbers, written back in Arabic letters.")
        typed = st.text_input("Arabizi", "7abibi marhaba ya 3ali").strip()[:80]
        if typed:
            st.image(drawn(khatt.from_arabizi(typed), "amiri"))
            st.code(f'khatt.from_arabizi("{_short(typed)}")', language="python")
        st.subheader("Arabic-Indic digits")
        st.caption('Digits written as ٠ to ٩, everywhere khatt draws with digits="arabic-indic".')
        st.image(drawn(khatt.arabic_digits("السعر 25 ريالا"), "amiri"))
        st.code('khatt.arabic_digits("السعر 25 ريالا")', language="python")

st.markdown(
    f'<p class="footer">khatt {khatt.__version__} · MIT licence, fonts under the SIL OFL · '
    f'<a href="{REPO}">GitHub</a> · <a href="{DOCS}">Docs</a> · '
    f'<a href="{REPO}/issues">Report a problem</a></p>',
    unsafe_allow_html=True,
)
