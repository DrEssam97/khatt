"""khatt in the browser: the Streamlit Community Cloud demo.

Run it locally with ``pip install -r demo/requirements.txt`` and
``streamlit run demo/streamlit_app.py``.
"""

from __future__ import annotations

import io

import streamlit as st
from PIL import Image, ImageDraw, ImageFont, features

import khatt

MAX_CHARS = 200
FONTS = khatt.list_fonts()
EXAMPLES = ["مرحبا بالعالم", "خط جميل", "السعر 25 ريالا", "الخط العربي فن جميل"]
POEM = (
    "الخيل والليل والبيداء تعرفني والسيف والرمح والقرطاس والقلم "
    "صحبت في الفلوات الوحش منفردا حتى تعجب مني القور والأكم"
)


def _png(image: Image.Image | None) -> bytes | None:
    if image is None:
        return None
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def _short(text: str, limit: int = 24) -> str:
    return text if len(text) <= limit else text[:limit] + "..."


# Cached: the same inputs from many visitors are drawn once.
@st.cache_data(max_entries=256, show_spinner=False)
def compare(text: str, font: str, size: int) -> tuple[bytes, bytes]:
    pil_font = ImageFont.truetype(str(khatt.font_path(font)), size)
    shaped = khatt.text_bbox(text, font=font, size_px=size)
    plain = pil_font.getbbox(text)
    width = round(max(shaped[2] - shaped[0], plain[2] - plain[0])) + 80
    height = round(max(shaped[3] - shaped[1], plain[3] - plain[1])) + 80
    before = Image.new("RGB", (max(width, 300), max(height, 120)), "white")
    after = before.copy()
    ImageDraw.Draw(before).text((40, 40), text, font=pil_font, fill="black")
    khatt.draw_text(after, (40, 40), text, font=font, size_px=size)
    return _png(before) or b"", _png(after) or b""


@st.cache_data(max_entries=256, show_spinner=False)
def art(text: str, effect: str, font: str, curve: str | None) -> bytes | None:
    image = khatt.word_art(text, effect=effect, font=font, size_px=140, curve=curve, padding=20)
    return _png(image)


@st.cache_data(max_entries=128, show_spinner=False)
def shape(text: str, outline: str, font: str, effect: str | None) -> bytes | None:
    image = khatt.calligram(text, outline, width=700, font=font, effect=effect, background="white")
    return _png(image)


@st.cache_data(max_entries=256, show_spinner=False)
def terminal(text: str, style: str, font: str) -> tuple[str, bytes | None]:
    drawing = khatt.render(text, font=font, style=style, width=80, size=None)
    picture = khatt.art_to_image(drawing, fg="#f5d76e", bg="#16161d", cell_width=10)
    return drawing, _png(picture)


def text_input(label: str, value: str, key: str, *, area: bool = False) -> str | None:
    widget = st.text_area if area else st.text_input
    text = (widget(label, value, key=key) or "").strip()[:MAX_CHARS]
    if not text:
        st.info("Type some Arabic text.")
        return None
    return text


st.set_page_config(page_title="khatt: Arabic text in Python images", page_icon="✒️", layout="wide")
# Arabic typed into the boxes reads right to left.
st.markdown(
    "<style>input, textarea { unicode-bidi: plaintext; text-align: start; }</style>",
    unsafe_allow_html=True,
)

st.title("khatt")
st.markdown(
    "Arabic text drawn correctly into Python images, joined and right to left, with nothing "
    "to install but `pip install khatt`. "
    "[GitHub](https://github.com/DrEssam97/khatt) · "
    "[Docs](https://dressam97.github.io/khatt/) · "
    "[PyPI](https://pypi.org/project/khatt/)"
)

compare_tab, art_tab, shape_tab, terminal_tab = st.tabs(
    ["Pillow vs khatt", "Word art", "Text in a shape", "Terminal art"]
)

with compare_tab:
    if features.check("raqm"):
        st.caption("Pillow on this server has Raqm, so it can shape Arabic too.")
    else:
        st.caption(
            "Pillow's wheels include Raqm, its text layout engine, but Raqm only works when the "
            "FriBiDi library is installed on the system. It isn't on this server, so Pillow draws "
            "each letter on its own, left to right. khatt needs neither."
        )
    example = st.pills("Examples", EXAMPLES, default=EXAMPLES[0])
    left, middle, right = st.columns([2, 1, 1])
    with left:
        text = text_input("Text", example or EXAMPLES[0], key=f"compare-{example}")
    font = middle.selectbox("Font", FONTS, index=FONTS.index("amiri"), key="compare-font")
    size = right.slider("Size (px)", 32, 120, 72, step=4)
    if text:
        before, after = compare(text, font, size)
        pillow_column, khatt_column = st.columns(2)
        pillow_column.markdown("**Pillow** `ImageDraw.text`")
        pillow_column.image(before)
        khatt_column.markdown("**khatt** `draw_text`")
        khatt_column.image(after)
        call = f'khatt.draw_text(image, (40, 40), "{_short(text)}", font="{font}", size_px={size})'
        st.code(call, language="python")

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
        if picture:
            st.image(picture)
        extra = "" if bend is None else f', curve="{bend}"'
        st.code(
            f'khatt.word_art("{_short(text)}", effect="{effect}", font="{font}"{extra})',
            language="python",
        )

with shape_tab:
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
        if picture:
            st.image(picture, width=560)
        st.caption(
            "Each line is stretched with kashida (ـ) to fill the shape, as a calligrapher would."
        )
        extra = "" if look is None else f', effect="{look}"'
        st.code(f'khatt.calligram(text, "{outline}", font="{font}"{extra})', language="python")

with terminal_tab:
    columns = st.columns([2, 1, 1])
    with columns[0]:
        text = text_input("Text (up to 20 characters)", "خط جميل", key="terminal-text")
    style = columns[1].selectbox(
        "Style", khatt.list_styles(), index=khatt.list_styles().index("blocks")
    )
    font = columns[2].selectbox("Font", FONTS, index=FONTS.index("amiri"), key="terminal-font")
    if text:
        text = text[:20]
        drawing, picture = terminal(text, style, font)
        if picture:
            st.image(picture)
        with st.expander("The text itself, to paste into a terminal"):
            st.code(drawing, language=None)
        st.code(f'print(khatt.render("{text}", font="{font}", style="{style}"))', language="python")
