"""Draw assets/icon.ico: an isometric cube. Run again only when the design changes."""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
FACES = [  # origin corner, two edge directions (screen units), sticker colors by row
    ((-1, -0.5), (1, -0.5), (1, 0.5), ["#F5F5F5", "#F5F5F5", "#FFD500"]),
    ((-1, -0.5), (1, 0.5), (0, 1.12), ["#009B48", "#0046AD", "#009B48"]),
    ((0, 0), (1, -0.5), (0, 1.12), ["#B71234", "#FF5800", "#B71234"]),
]


def point(x: float, y: float) -> tuple[float, float]:
    return SIZE / 2 + x * SIZE * 0.44, SIZE * 0.47 + y * SIZE * 0.44


def main() -> None:
    image = Image.new("RGBA", (SIZE, SIZE))
    draw = ImageDraw.Draw(image)
    outline = [(-1, -0.5), (0, -1), (1, -0.5), (1, 0.62), (0, 1.12), (-1, 0.62)]
    for x, y in outline:  # rounded silhouette
        px, py = point(x, y)
        draw.ellipse([px - 26, py - 26, px + 26, py + 26], "#14161A")
    ring = [point(x, y) for x, y in outline]
    draw.polygon(ring, "#14161A")
    for i in range(6):
        draw.line([ring[i], ring[(i + 1) % 6]], "#14161A", 52)
    gap = 0.09
    for (ox, oy), (ax, ay), (bx, by), colors in FACES:
        for i in range(3):
            for j in range(3):
                corners = [(i + gap, j + gap), (i + 1 - gap, j + gap)]
                corners += [(i + 1 - gap, j + 1 - gap), (i + gap, j + 1 - gap)]
                quad = [
                    point(ox + (ax * u + bx * v) / 3, oy + (ay * u + by * v) / 3)
                    for u, v in corners
                ]
                draw.polygon(quad, colors[(i + j) % 3])
    image = image.resize((256, 256), Image.Resampling.LANCZOS)
    target = Path(__file__).resolve().parents[1] / "assets" / "icon.ico"
    image.save(target, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
