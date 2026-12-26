"""Render MathML as Kobo-compatible images with text alternatives."""

from __future__ import annotations

import io
from pathlib import Path
from urllib.parse import urljoin

from bs4 import Tag
from PIL import Image, ImageChops


def render_equations(article: Tag, assets: Path, asset_base_url: str) -> None:
    equations = article.find_all("math")
    if not equations:
        return

    from playwright.sync_api import Error, sync_playwright

    # Render only the formulas. The browser has no scripts or network access.
    markup = "".join(f'<div class="formula">{math}</div>' for math in equations)
    html = (
        '<!doctype html><meta charset="utf-8"><style>'
        'body{background:white;color:black;font-size:18px}'
        '.formula{width:max-content;padding:3px}'
        '</style>' + markup
    )
    scale = 3
    rendered: dict[str, dict[str, str]] = {}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(device_scale_factor=scale, java_script_enabled=False)
            page.route("**/*", lambda route: route.abort())
            page.set_content(html)
            formulas = page.locator(".formula")
            for index, math in enumerate(equations):
                alt = math.get("alttext") or math.get_text(" ", strip=True)
                display = math.get("display") == "block"
                anchor = math.attrs.pop("id", None)
                key = str(math)
                attributes = rendered.get(key)
                if attributes is None:
                    screenshot = formulas.nth(index).screenshot()
                    with Image.open(io.BytesIO(screenshot)) as png:
                        rgb = png.convert("RGB")
                    ink = ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white"))
                    if not ink.getbbox():
                        raise ValueError(f"Equation screenshot is empty: {alt}")
                    width, height = rgb.size
                    rgb.thumbnail((1200, 1600), Image.Resampling.LANCZOS)
                    filename = f"equation-{index + 1}.jpg"
                    rgb.save(assets / filename, quality=92, progressive=False, subsampling=0)
                    attributes = {
                        "src": urljoin(asset_base_url, filename),
                        "width": str(round(width / scale)),
                        "height": str(round(height / scale)),
                        "class": "display-equation" if display else "inline-equation",
                    }
                    rendered[key] = attributes
                replacement = Tag(name="img", attrs={**attributes, "alt": alt})
                if anchor:
                    replacement["id"] = anchor
                math.replace_with(replacement)
    except Error as error:
        raise ValueError(f"Could not capture equations with Chromium: {error}") from error
