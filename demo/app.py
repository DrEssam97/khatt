"""khatt in the browser: the Hugging Face Space demo.

Run it locally with ``pip install -r demo/requirements.txt`` and
``python demo/app.py``.
"""

from __future__ import annotations

import gradio as gr
from PIL import Image, ImageDraw, ImageFont, features

import khatt

MAX_CHARS = 200
FONTS = khatt.list_fonts()
RAQM = features.check("raqm")

EXAMPLES = ["مرحبا بالعالم", "خط جميل", "السعر 25 ريالا", "الخط العربي فن جميل"]
POEM = (
    "الخيل والليل والبيداء تعرفني والسيف والرمح والقرطاس والقلم "
    "صحبت في الفلوات الوحش منفردا حتى تعجب مني القور والأكم"
)


def _text(text: str) -> str:
    text = (text or "").strip()
    if not text:
        raise gr.Error("Type some Arabic text first.")
    return text[:MAX_CHARS]


def _short(text: str, limit: int = 24) -> str:
    return text if len(text) <= limit else text[:limit] + "..."


def compare(text: str, font: str, size: int) -> tuple[Image.Image, Image.Image, str]:
    text = _text(text)
    pil_font = ImageFont.truetype(str(khatt.font_path(font)), size)
    shaped = khatt.text_bbox(text, font=font, size_px=size)
    plain = pil_font.getbbox(text)
    width = round(max(shaped[2] - shaped[0], plain[2] - plain[0])) + 80
    height = round(max(shaped[3] - shaped[1], plain[3] - plain[1])) + 80
    before = Image.new("RGB", (max(width, 300), max(height, 120)), "white")
    after = before.copy()
    ImageDraw.Draw(before).text((40, 40), text, font=pil_font, fill="black")
    khatt.draw_text(after, (40, 40), text, font=font, size_px=size)
    code = f'khatt.draw_text(image, (40, 40), "{_short(text)}", font="{font}", size_px={size})'
    return before, after, code


def art(text: str, effect: str, font: str, curve: str) -> tuple[Image.Image | None, str]:
    text = _text(text)
    bend = None if curve == "none" else curve
    image = khatt.word_art(text, effect=effect, font=font, size_px=140, curve=bend, padding=20)
    extra = "" if bend is None else f', curve="{bend}"'
    code = f'khatt.word_art("{_short(text)}", effect="{effect}", font="{font}"{extra})'
    return image, code


def shape(text: str, outline: str, font: str, effect: str) -> tuple[Image.Image | None, str]:
    text = _text(text)
    look = None if effect == "none" else effect
    image = khatt.calligram(text, outline, width=700, font=font, effect=look, background="white")
    extra = "" if look is None else f', effect="{look}"'
    return image, f'khatt.calligram(text, "{outline}", font="{font}"{extra})'


def terminal(text: str, style: str, font: str) -> tuple[Image.Image | None, str, str]:
    text = _text(text)[:20]
    drawing = khatt.render(text, font=font, style=style, width=80, size=None)
    picture = khatt.art_to_image(drawing, fg="#f5d76e", bg="#16161d", cell_width=10)
    return picture, drawing, f'print(khatt.render("{text}", font="{font}", style="{style}"))'


PILLOW_NOTE = (
    "Pillow on this server has Raqm, so it can shape Arabic too."
    if RAQM
    else "Pillow on this server has no Raqm (it needs libraqm and FriBiDi installed on the "
    "system), so it draws each letter on its own, left to right. khatt needs neither."
)

with gr.Blocks(title="khatt: Arabic text for Python images") as demo:
    gr.Markdown(
        "# khatt\n"
        "Arabic text drawn correctly into Python images, joined and right to left, "
        "with nothing to install but `pip install khatt`. "
        "[GitHub](https://github.com/DrEssam97/khatt) · "
        "[Docs](https://dressam97.github.io/khatt/) · "
        "[PyPI](https://pypi.org/project/khatt/)"
    )

    with gr.Tab("Pillow vs khatt"):
        gr.Markdown(PILLOW_NOTE)
        with gr.Row():
            c_text = gr.Textbox(value=EXAMPLES[0], label="Text", rtl=True)
            c_font = gr.Dropdown(FONTS, value="amiri", label="Font")
            c_size = gr.Slider(32, 120, value=72, step=4, label="Size (px)")
        with gr.Row():
            with gr.Column():
                gr.Markdown("**Pillow** `ImageDraw.text`")
                c_plain = gr.Image(show_label=False, format="png")
            with gr.Column():
                gr.Markdown("**khatt** `draw_text`")
                c_khatt = gr.Image(show_label=False, format="png")
        c_code = gr.Code(language="python", label="The khatt line")
        gr.Examples([[e] for e in EXAMPLES], inputs=[c_text])
        c_inputs = [c_text, c_font, c_size]
        for item in c_inputs:
            item.change(compare, c_inputs, [c_plain, c_khatt, c_code])
        demo.load(compare, c_inputs, [c_plain, c_khatt, c_code])

    with gr.Tab("Word art"):
        with gr.Row():
            a_text = gr.Textbox(value="خط جميل", label="Text", rtl=True)
            a_effect = gr.Dropdown(khatt.list_effects(), value="gold", label="Effect")
            a_font = gr.Dropdown(FONTS, value="lalezar", label="Font")
            a_curve = gr.Dropdown(["none", *khatt.list_curves()], value="none", label="Curve")
        a_out = gr.Image(show_label=False, format="png")
        a_code = gr.Code(language="python", label="The khatt line")
        a_inputs = [a_text, a_effect, a_font, a_curve]
        gr.Button("Draw", variant="primary").click(art, a_inputs, [a_out, a_code])
        demo.load(art, a_inputs, [a_out, a_code])

    with gr.Tab("Text in a shape"):
        with gr.Row():
            s_text = gr.Textbox(value=POEM, label="Text", rtl=True, lines=3)
            s_shape = gr.Dropdown(khatt.list_shapes(), value="heart", label="Shape")
            s_font = gr.Dropdown(FONTS, value="amiri", label="Font")
            s_effect = gr.Dropdown(["none", *khatt.list_effects()], value="none", label="Effect")
        s_out = gr.Image(show_label=False, format="png", height=560)
        gr.Markdown(
            "Each line is stretched with kashida (ـ) to fill the shape, as a calligrapher would."
        )
        s_code = gr.Code(language="python", label="The khatt line")
        s_inputs = [s_text, s_shape, s_font, s_effect]
        gr.Button("Draw", variant="primary").click(shape, s_inputs, [s_out, s_code])
        demo.load(shape, s_inputs, [s_out, s_code])

    with gr.Tab("Terminal art"):
        with gr.Row():
            t_text = gr.Textbox(value="خط جميل", label="Text (up to 20 characters)", rtl=True)
            t_style = gr.Dropdown(khatt.list_styles(), value="blocks", label="Style")
            t_font = gr.Dropdown(FONTS, value="amiri", label="Font")
        t_pic = gr.Image(show_label=False, format="png")
        with gr.Accordion("The text itself, to paste into a terminal", open=False):
            t_out = gr.Textbox(show_label=False, lines=20, max_lines=60, elem_id="art")
        t_code = gr.Code(language="python", label="The khatt line")
        t_inputs = [t_text, t_style, t_font]
        gr.Button("Render", variant="primary").click(terminal, t_inputs, [t_pic, t_out, t_code])
        demo.load(terminal, t_inputs, [t_pic, t_out, t_code])

CSS = "#art textarea { font-family: ui-monospace, Consolas, monospace; line-height: 1.05; }"

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=4).launch(css=CSS)
