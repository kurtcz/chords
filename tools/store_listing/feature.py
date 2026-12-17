#!/usr/bin/env python3
"""Render the Google Play feature graphic (branding/feature.svg) and the cross-promo graphic
(branding/promo.svg) in every listing language.

Writes branding/store/google-play-feature/<lang>.png (1024x500) and branding/store/promo/<lang>.png
(1024x330, tight margins), both RGB, plus feature.png (English feature graphic). The promo graphic is the one other
apps show in their "my other apps" dialog: it is drawn well under full size there, so its tagline
and feature line are larger.
Text comes from tools/store_listing/feature_text.py; lines that are too wide are shrunk to fit.
Needs Google Chrome (headless) and Pillow.

Run from anywhere:  python3 tools/store_listing/feature.py [lang ...]
"""
import html
import pathlib
import re
import subprocess
import sys
import tempfile

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
from feature_text import FEATURE, RTL  # noqa: E402

STORE = ROOT / "branding" / "store"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class Variant:
    def __init__(self, svg, out, height, text_left, text_right):
        self.svg = ROOT / "branding" / svg
        self.out = STORE / out
        self.height = height
        self.text_right = text_right  # text column; the pick sits to the left of it
        # Fit every <text> into the text column by shrinking its font, never growing it.
        self.fit_js = f"""
for (const t of document.querySelectorAll('text')) {{
  let size = parseFloat(t.getAttribute('font-size'));
  while (t.getComputedTextLength() > {text_right - text_left} && size > 12) {{
    size -= 1;
    t.setAttribute('font-size', size);
  }}
}}
"""


FEATURE_GRAPHIC = Variant("feature.svg", "google-play-feature", 500, 490, 990)
PROMO = Variant("promo.svg", "promo", 330, 328, 1000)


def localized_svg(variant, lang):
    svg = variant.svg.read_text(encoding="utf-8")
    texts = list(re.finditer(r"<text ([^>]*)>([^<]*)</text>", svg))
    assert len(texts) == 4, f"{variant.svg.name} should have title, two tagline lines and a feature line"
    lines = ["Chord Expert", *FEATURE[lang]]
    rtl = lang in RTL
    for m, line in reversed(list(zip(texts, lines))):
        attrs = m.group(1)
        if rtl:  # right-align in the same column, reading right to left
            attrs = re.sub(r'x="\d+"', f'x="{variant.text_right}"', attrs).replace(' letter-spacing="-1"', "") + ' direction="rtl"'
        svg = svg[: m.start()] + f"<text {attrs}>{html.escape(line)}</text>" + svg[m.end():]
    return re.sub(r"<!--.*?-->", "", svg, flags=re.S)


def render(variant, lang, tmp):
    page = tmp / f"{variant.out.name}-{lang}.html"
    page.write_text(
        "<!doctype html><meta charset='utf-8'>"
        "<style>html,body{margin:0;background:#000;overflow:hidden}svg{display:block}</style>"
        f"<body>{localized_svg(variant, lang)}<script>{variant.fit_js}</script></body>",
        encoding="utf-8",
    )
    shot = tmp / f"{variant.out.name}-{lang}.png"
    subprocess.run(
        [CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
         f"--window-size=1024,{variant.height}", f"--screenshot={shot}", page.as_uri()],
        check=True, capture_output=True,
    )
    variant.out.mkdir(parents=True, exist_ok=True)
    out = variant.out / f"{lang}.png"
    Image.open(shot).convert("RGB").crop((0, 0, 1024, variant.height)).save(out, optimize=True)
    return out


def main():
    langs = sys.argv[1:] or list(FEATURE)
    with tempfile.TemporaryDirectory() as d:
        for variant in (FEATURE_GRAPHIC, PROMO):
            for lang in langs:
                print(render(variant, lang, pathlib.Path(d)).relative_to(ROOT))
    en = FEATURE_GRAPHIC.out / "en.png"
    if en.exists():
        (ROOT / "feature.png").write_bytes(en.read_bytes())


if __name__ == "__main__":
    main()
