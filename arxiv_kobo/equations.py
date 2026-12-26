"""Render standalone equations as images and inline formulas as HTML text."""

from __future__ import annotations

import io
from pathlib import Path
from urllib.parse import urljoin

from bs4 import Tag
from PIL import Image, ImageChops


def inline_math_parts(element: Tag) -> list[str | Tag]:
    """Translate presentation MathML into ordinary inline HTML."""
    if element.name in {"mi", "mn", "mo", "mtext", "ms"}:
        return [element.get_text()]
    if element.name in {"annotation", "annotation-xml", "mphantom"}:
        return []
    children = element.find_all(recursive=False)
    if element.name in {"math", "semantics", "mrow", "mstyle", "mpadded"}:
        return [part for child in children for part in inline_math_parts(child)]
    if element.name == "mspace":
        return [" "]
    script_tags = {"msub": ("sub",), "msup": ("sup",), "msubsup": ("sub", "sup")}
    if element.name in script_tags:
        base, *scripts = children
        parts = inline_math_parts(base)
        for name, script in zip(script_tags[element.name], scripts, strict=True):
            tag = Tag(name=name)
            tag.extend(inline_math_parts(script))
            parts.append(tag)
        return parts
    if element.name == "mfrac" and len(children) == 2:
        numerator, denominator = children
        return ["(", *inline_math_parts(numerator), ")/(", *inline_math_parts(denominator), ")"]
    if element.name == "msqrt":
        return ["√(", *[part for child in children for part in inline_math_parts(child)], ")"]
    raise ValueError(f"Unsupported inline MathML element: {element.name}")


def formula_text(math: Tag) -> str:
    annotation = math.find("annotation")
    return math.get("alttext") or (annotation.get_text() if annotation else math.get_text())


def equation_image_alt(math: Tag) -> str:
    try:
        return "".join(str(part) for part in inline_math_parts(math)) if not math.find(
            ["msub", "msup", "msubsup"]
        ) else formula_text(math)
    except ValueError:
        return formula_text(math)


def render_equations(article: Tag, assets: Path, asset_base_url: str) -> None:
    equations = []
    for math in article.find_all("math"):
        if math.get("display") == "block":
            equations.append(math)
            continue
        inline = Tag(name="span")
        if math.get("id"):
            inline["id"] = math["id"]
        try:
            inline.extend(inline_math_parts(math))
        except ValueError:
            inline.append(formula_text(math))
        math.replace_with(inline)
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
                alt = equation_image_alt(math)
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
                        "class": "display-equation",
                    }
                    rendered[key] = attributes
                replacement = Tag(name="img", attrs={**attributes, "alt": alt})
                if anchor:
                    replacement["id"] = anchor
                math.replace_with(replacement)
    except Error as error:
        raise ValueError(f"Could not capture equations with Chromium: {error}") from error
