"""Measure real text contrast for every biome theme, in a real browser.

For each theme it renders a page at three screen sizes with the page content hidden, finds the
worst-case background pixel behind the reading column (the lightest for light text, the darkest
for dark text) and checks the theme's text, muted and link colours against it (WCAG AA = 4.5).
With --write it records that worst-case colour in each theme file's header, which is what the
unit test checks the palette against.

Needs: pip install playwright pillow numpy && playwright install chromium
Run a dev server with demo data first (python manage.py seed_demo; python manage.py runserver).

    python tools/measure_theme_contrast.py --url http://127.0.0.1:8000 --user gm --password gm-dev-only --write
"""
import argparse
import io
import re
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

THEMES = Path(__file__).resolve().parent.parent / "static" / "css" / "themes"
SIZES = [(1100, 760), (390, 780), (1440, 900)]


def hex_to_rgb(value):
    value = value.lstrip("#")
    return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], float)


def luminance(rgb):
    c = np.array(rgb, float) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    worst_by_theme, failures = {}, 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in SIZES:
            page = browser.new_context(viewport={"width": width, "height": height}).new_page()
            page.goto(f"{args.url}/accounts/login/")
            page.fill("#id_username", args.user)
            page.fill("#id_password", args.password)
            page.click("button.button")
            page.wait_for_load_state()
            for css in sorted(THEMES.glob("*.css")):
                theme = css.stem
                page.goto(f"{args.url}/gm/themes/")
                page.click(f'button[name="theme"][value="{theme}"]')
                page.goto(f"{args.url}/gm/themes/")
                text = css.read_text()
                palette = dict(re.findall(r"--(text|muted|silver|ground):\s*(#[0-9a-fA-F]{6});", text))
                page.add_style_tag(content=".page > * { visibility: hidden !important; }")
                top = int(page.eval_on_selector(".page", "e => e.getBoundingClientRect().top"))
                pixels = np.array(Image.open(io.BytesIO(page.screenshot())).convert("RGB"))[top:].reshape(-1, 3)
                order = np.argsort(luminance(pixels))
                light_theme = luminance(hex_to_rgb(palette["ground"])) > 0.5
                worst = pixels[order[int(len(order) * (0.005 if light_theme else 0.995))]]
                previous = worst_by_theme.get(theme)
                if previous is None or (luminance(worst) < luminance(previous) if light_theme else luminance(worst) > luminance(previous)):
                    worst_by_theme[theme] = worst
        browser.close()

    for css in sorted(THEMES.glob("*.css")):
        text = css.read_text()
        palette = dict(re.findall(r"--(text|muted|silver):\s*(#[0-9a-fA-F]{6});", text))
        worst = worst_by_theme[css.stem]
        results = {k: ratio(hex_to_rgb(palette[k]), worst) for k in ("text", "muted", "silver")}
        ok = min(results.values()) >= 4.5
        failures += not ok
        hex_worst = "#%02x%02x%02x" % tuple(int(v) for v in worst)
        print(f"{css.stem:15s} worst {hex_worst}  text {results['text']:.1f}  muted {results['muted']:.1f}  link {results['silver']:.1f}  {'ok' if ok else 'BELOW AA'}")
        if args.write:
            css.write_text(re.sub(r"worst-case background: #[0-9a-fA-F]{6}", f"worst-case background: {hex_worst}", text))
    print(f"{failures} theme(s) below AA")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
