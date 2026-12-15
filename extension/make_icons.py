"""Draw the toolbar icons from the buddy's own palette.

The extension cannot load the app's SVG (an extension page cannot reach into the
project), so the lantern is drawn here with the same six colours and the same
shapes: handle, amber glass, two eyes, a smile, two small feet. Run this after
changing the mascot and the toolbar will match it again:

    .venv/bin/python extension/make_icons.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "icons"
SIZES = (16, 32, 48, 128)
SCALE = 4  # drawn big, then reduced, so 16 px stays clean

RIM_DARK = "#8A5A16"
RIM = "#C97F23"
RIM_LIGHT = "#E79C37"
GLASS = "#FFB347"
GLASS_LIGHT = "#FFCF8A"
FLAME = "#FFD79B"
FACE = "#2A1F3A"
GLOW = "#FFB347"


def draw(size: int) -> Image.Image:
    box = size * SCALE
    unit = box / 128.0

    def p(value: float) -> float:
        return value * unit

    image = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Halo: a few rings at low alpha read as a soft glow at every size.
    for step, alpha in ((58, 14), (50, 20), (42, 30)):
        draw.ellipse((p(64 - step), p(64 - step), p(64 + step), p(64 + step)),
                     fill=(255, 179, 71, alpha))

    stroke = max(2, round(p(5)))
    # Handle and the little knob it hangs from.
    draw.arc((p(40), p(12), p(88), p(56)), 180, 360, fill=RIM_DARK, width=stroke + 2)
    draw.arc((p(40), p(12), p(88), p(56)), 180, 360, fill=RIM_LIGHT, width=max(2, stroke - 2))
    draw.rounded_rectangle((p(56), p(22), p(72), p(33)), radius=p(4), fill=RIM)

    # Feet, behind the body.
    for x0, x1 in ((44, 37), (84, 91)):
        draw.line((p(x0), p(109), p(x1), p(119)), fill=RIM_DARK, width=stroke, joint="curve")
        draw.line((p(x0), p(109), p(x1), p(119)), fill=RIM, width=max(2, stroke - 2), joint="curve")

    # Case then glass.
    draw.rounded_rectangle((p(28), p(34), p(100), p(112)), radius=p(18), fill=RIM_DARK)
    draw.rounded_rectangle((p(31), p(37), p(97), p(109)), radius=p(16), fill=RIM)
    draw.rounded_rectangle((p(36), p(42), p(92), p(104)), radius=p(14), fill=GLASS)
    draw.rounded_rectangle((p(39), p(45), p(89), p(90)), radius=p(12), fill=GLASS_LIGHT)

    # The cheeky face, the same two dots and curve as the big buddy.
    eye = p(5.5)
    for cx in (52, 76):
        draw.ellipse((p(cx) - eye, p(66) - eye, p(cx) + eye, p(66) + eye), fill=FACE)
    draw.arc((p(50), p(70), p(78), p(86)), 15, 165, fill=FACE, width=max(2, round(p(4))))

    # Flame, low in the glass.
    flame = [(64, 90), (69, 98), (67, 103), (61, 103), (59, 98)]
    draw.polygon([(p(x), p(y)) for x, y in flame], fill=FLAME)
    draw.ellipse((p(60), p(97), p(68), p(103)), fill=FLAME)

    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for size in SIZES:
        draw(size).save(OUT / f"icon-{size}.png")
    print("wrote " + ", ".join(f"icon-{size}.png" for size in SIZES) + f" in {OUT}")


if __name__ == "__main__":
    main()
