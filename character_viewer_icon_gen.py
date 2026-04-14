"""Generate character_viewer_icon.ico — a character sheet icon in the Compendium palette."""

from PIL import Image, ImageDraw
from pathlib import Path

# Palette (RGB tuples)
HILLARY = (176, 167, 132)       # #B0A784 — parchment fill
BIRCH = (58, 52, 36)            # #3A3424 — dark detail
MILLBROOK = (91, 71, 48)        # #5B4730 — border
DARK_GOLDENROD = (184, 134, 11) # #B8860B — accent

OUTPUT = Path(__file__).parent / "character_viewer_icon.ico"


def generate_icon():
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Character sheet / scroll shape — rounded rectangle
    # Outer border (shadow)
    draw.rounded_rectangle(
        [(9, 5), (55, 59)], radius=3, fill=BIRCH, outline=BIRCH,
    )
    # Main parchment body
    draw.rounded_rectangle(
        [(8, 4), (54, 58)], radius=3, fill=HILLARY, outline=MILLBROOK, width=2,
    )

    # Header bar (character name area)
    draw.rectangle([(10, 6), (52, 18)], fill=BIRCH)

    # Gold accent line under header
    draw.line([(10, 19), (52, 19)], fill=DARK_GOLDENROD, width=2)

    # Ability score boxes (6 small squares)
    box_y = 23
    for i in range(6):
        bx = 12 + i * 7
        draw.rectangle(
            [(bx, box_y), (bx + 5, box_y + 6)],
            fill=BIRCH, outline=MILLBROOK, width=1,
        )

    # Text lines (features/details)
    for y in range(33, 54, 4):
        # Alternating line widths for visual interest
        w = 38 if (y - 33) % 8 == 0 else 30
        draw.line([(12, y), (12 + w, y)], fill=MILLBROOK, width=1)

    # Small shield/emblem in bottom-right corner
    shield = [(44, 44), (52, 44), (52, 52), (48, 56), (44, 52)]
    draw.polygon(shield, fill=DARK_GOLDENROD, outline=MILLBROOK, width=1)

    # Save as .ico with multiple sizes
    img.save(OUTPUT, format="ICO", sizes=[(16, 16), (32, 32), (64, 64)])
    print(f"Icon saved to {OUTPUT}")


if __name__ == "__main__":
    generate_icon()
