from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PROJECT_DIR = Path(__file__).resolve().parents[1]
OUT_PATH = PROJECT_DIR / "docs" / "palette_preview.png"

PALETTES = [
    {
        "name": "Graphite + Ice + Coral",
        "desc": "чисто, современно, свежо",
        "colors": {
            "bg": "#0f1117",
            "panel": "#171a22",
            "card": "#222733",
            "text": "#eef4fb",
            "muted": "#9aa7b8",
            "accent": "#ff6b6b",
            "accent2": "#8ecae6",
        },
    },
    {
        "name": "Charcoal + Mint + Amber",
        "desc": "технологично, спокойно, мягко",
        "colors": {
            "bg": "#101214",
            "panel": "#181c1f",
            "card": "#23292d",
            "text": "#edf2ef",
            "muted": "#9fb2aa",
            "accent": "#6ee7b7",
            "accent2": "#f2c86b",
        },
    },
    {
        "name": "Dark Neutral + Soft Red",
        "desc": "строго, уверенно, без зелени",
        "colors": {
            "bg": "#111111",
            "panel": "#1b1b1d",
            "card": "#29292c",
            "text": "#f2f0ed",
            "muted": "#aaa6a0",
            "accent": "#d96459",
            "accent2": "#c9b18a",
        },
    },
    {
        "name": "Light Mode",
        "desc": "светло, понятно, без мрака",
        "colors": {
            "bg": "#f3f5f7",
            "panel": "#ffffff",
            "card": "#e8edf2",
            "text": "#20242a",
            "muted": "#66717f",
            "accent": "#e85d75",
            "accent2": "#2a9d8f",
        },
    },
]


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color: str, radius: int = 8) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=color)


def draw_mockup(draw: ImageDraw.ImageDraw, x: int, y: int, palette: dict) -> None:
    colors = palette["colors"]
    rounded(draw, (x, y, x + 310, y + 170), colors["bg"], 10)
    rounded(draw, (x + 12, y + 12, x + 82, y + 158), colors["panel"], 7)
    rounded(draw, (x + 96, y + 18, x + 294, y + 52), colors["panel"], 7)
    rounded(draw, (x + 96, y + 66, x + 190, y + 148), colors["card"], 7)
    rounded(draw, (x + 202, y + 66, x + 294, y + 148), colors["card"], 7)
    rounded(draw, (x + 24, y + 26, x + 70, y + 46), colors["accent"], 5)
    rounded(draw, (x + 24, y + 64, x + 70, y + 78), colors["card"], 4)
    rounded(draw, (x + 24, y + 88, x + 70, y + 102), colors["card"], 4)
    rounded(draw, (x + 108, y + 30, x + 178, y + 39), colors["text"], 4)
    rounded(draw, (x + 108, y + 80, x + 150, y + 90), colors["accent2"], 4)
    rounded(draw, (x + 108, y + 104, x + 176, y + 113), colors["muted"], 4)
    rounded(draw, (x + 214, y + 80, x + 252, y + 90), colors["accent"], 4)
    rounded(draw, (x + 214, y + 104, x + 280, y + 113), colors["muted"], 4)


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    width = 1400
    height = 1050
    image = Image.new("RGB", (width, height), "#f4f4f2")
    draw = ImageDraw.Draw(image)

    draw.text((44, 32), "Варианты палитры для Holy Hub", fill="#171717", font=font(34, True))
    draw.text((46, 78), "Слева цвета, справа мини-макет интерфейса.", fill="#666666", font=font(18))

    card_w = 640
    card_h = 420
    positions = [(44, 130), (716, 130), (44, 580), (716, 580)]

    for palette, (x, y) in zip(PALETTES, positions):
        colors = palette["colors"]
        rounded(draw, (x, y, x + card_w, y + card_h), "#ffffff", 12)
        draw.text((x + 28, y + 24), palette["name"], fill="#161616", font=font(24, True))
        draw.text((x + 28, y + 56), palette["desc"], fill="#6a6a6a", font=font(16))

        swatches = ["bg", "panel", "card", "text", "muted", "accent", "accent2"]
        sx = x + 28
        sy = y + 98
        for index, key in enumerate(swatches):
            cx = sx + index * 80
            rounded(draw, (cx, sy, cx + 58, sy + 58), colors[key], 7)
            draw.text((cx, sy + 68), key, fill="#333333", font=font(12, True))
            draw.text((cx, sy + 84), colors[key], fill="#777777", font=font(11))

        draw_mockup(draw, x + 28, y + 230, palette)

    image.save(OUT_PATH)
    print(OUT_PATH)


if __name__ == "__main__":
    main()
