#!/usr/bin/env python3
"""Regenerate Astral branding from its SVG; requires librsvg and Pillow."""

import copy
import io
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
LOGOS = ROOT / "assets/logos"
SOURCE = LOGOS / "logo-astral.svg"
SVG = "{http://www.w3.org/2000/svg}"


def render(size):
    result = subprocess.run(
        ["rsvg-convert", "-w", str(size), "-h", str(size), str(SOURCE)],
        check=True, capture_output=True,
    )
    return Image.open(io.BytesIO(result.stdout)).convert("RGBA")


def main():
    ET.register_namespace("", SVG[1:-1])
    badge = copy.deepcopy(ET.parse(SOURCE).getroot())
    mark = ET.Element(SVG + "g", {
        "transform": "translate(60 60) scale(0.86) translate(-60 -60)",
    })
    for element in list(badge):
        if element.tag not in {SVG + "defs", SVG + "title", SVG + "desc"}:
            badge.remove(element)
            mark.append(element)
    ET.SubElement(badge, SVG + "rect", {
        "width": "120", "height": "120", "rx": "26", "fill": "#141b2d",
    })
    badge.append(mark)
    ET.indent(badge, space="  ")
    (LOGOS / "logo-astral-badge.svg").write_bytes(
        ET.tostring(badge, encoding="utf-8", xml_declaration=True) + b"\n"
    )
    render(128).save(LOGOS / "watermark.png")

    sidebar_path = ROOT / "assets/iso/product/usr/share/anaconda/pixmaps/sidebar-logo.png"
    sidebar = Image.open(sidebar_path).convert("RGBA")
    sidebar.paste((0, 0, 0, 0), (0, 0, 43, 43))
    sidebar.alpha_composite(render(43))
    sidebar.save(sidebar_path)

    # Half-block glyphs compensate for terminal cells being twice as tall as wide.
    alpha = render(44).getchannel("A").crop((4, 4, 40, 40))
    rows = []
    for y in range(0, alpha.height, 2):
        line = ""
        for x in range(alpha.width):
            top = alpha.getpixel((x, y)) >= 96
            bottom = alpha.getpixel((x, y + 1)) >= 96
            line += " ▄▀█"[2 * top + bottom]
        rows.append("$1" + line.rstrip())
    (ROOT / "mkosi.extra/usr/share/astral/astral.txt").write_text(
        "\n".join(rows) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()
