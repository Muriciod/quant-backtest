"""Reproducí la marca vectorial de ui/mark.svg a resolución múltiple para Windows."""
from pathlib import Path

from PIL import Image, ImageDraw


def make_icon():
    size = 16
    canvas = Image.new("RGBA", (64 * size, 64 * size))
    paint = ImageDraw.Draw(canvas)
    ink = "#56d5bb"

    def rect(*args):
        return tuple(round(i * size) for i in args)

    paint.rounded_rectangle(rect(0, 0, 63.95, 63.95), 14 * size, fill="#102421")
    paint.ellipse(rect(4.5, 4.5, 55.5, 55.5), outline=ink, width=7 * size)
    for x, y, end_x, end_y, width in [(38, 38, 57, 57, 7), (21, 29, 21, 36, 4.5),
                                      (30, 23, 30, 33, 4.5), (39, 19, 39, 27, 4.5)]:
        paint.line(rect(x, y, end_x, end_y), fill=ink, width=int(width * size))
        r = width / 2
        for a, b in [(x, y), (end_x, end_y)]:
            paint.ellipse(rect(a - r, b - r, a + r, b + r), fill=ink)
    sizes = [(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
    canvas.save(Path(__file__).with_name("icon.ico"), sizes=sizes)


if __name__ == "__main__":
    make_icon()
