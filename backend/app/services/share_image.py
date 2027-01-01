import hashlib
import io
import math
import os

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1200
HEIGHT = 630


def _font(size, bold=False, serif=False):
    names = []
    if os.name == "nt":
        names.append(
            r"C:\Windows\Fonts\georgiab.ttf"
            if serif and bold
            else r"C:\Windows\Fonts\georgia.ttf"
            if serif
            else r"C:\Windows\Fonts\arialbd.ttf"
            if bold
            else r"C:\Windows\Fonts\arial.ttf"
        )
    names.extend([
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
        if serif and bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
        if serif
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSerif-Bold.ttf" if serif and bold else
        "DejaVuSerif.ttf" if serif else
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ])
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _fit_font(draw, text, max_width, size, bold=False, serif=False):
    font = _font(size, bold=bold, serif=serif)
    while draw.textbbox((0, 0), text, font=font)[2] > max_width and size > 16:
        size -= 2
        font = _font(size, bold=bold, serif=serif)
    return font


def _draw_firework(draw, x, y, radius, seed):
    golds = ["#d9ad54", "#f2db9d", "#a97a2e", "#fff1bd"]
    for index in range(24):
        angle = (math.tau * index / 24) + (seed % 37) / 100
        end_x = x + math.cos(angle) * radius
        end_y = y + math.sin(angle) * radius
        color = golds[(index + seed) % len(golds)]
        draw.line((x, y, end_x, end_y), fill=color, width=2)
        dot_radius = 2 if index % 3 else 3
        draw.ellipse(
            (end_x - dot_radius, end_y - dot_radius,
             end_x + dot_radius, end_y + dot_radius),
            fill=color,
        )


THEMES = {
    "loved_one": {"background": (35, 10, 20), "accent": "#d58f9f", "gold": "#efcf9a", "symbol": "♥"},
    "family": {"background": (38, 24, 16), "accent": "#dba878", "gold": "#f0d59a", "symbol": "⌂"},
    "father": {"background": (12, 25, 38), "accent": "#7893aa", "gold": "#d8b66a", "symbol": "◆"},
    "mother": {"background": (42, 22, 31), "accent": "#dba1ad", "gold": "#efdaaa", "symbol": "❀"},
    "friend": {"background": (24, 27, 18), "accent": "#dd9d50", "gold": "#f3d990", "symbol": "★"},
    "brother": {"background": (12, 28, 35), "accent": "#77a1a8", "gold": "#ddb95f", "symbol": "◆"},
    "sister": {"background": (38, 18, 42), "accent": "#c999b7", "gold": "#efd58f", "symbol": "❀"},
    "mentor": {"background": (10, 22, 38), "accent": "#718db0", "gold": "#e0be67", "symbol": "✦"},
    "teacher": {"background": (13, 30, 43), "accent": "#8da9b5", "gold": "#dfc270", "symbol": "▣"},
    "colleague": {"background": (15, 24, 29), "accent": "#86a0a5", "gold": "#d8ba69", "symbol": "✓"},
    "general": {"background": (8, 9, 13), "accent": "#a97a2e", "gold": "#f0d48a", "symbol": "✦"},
}


def create_share_image(public_id, recipient_name, sender_name, recipient_category="general"):
    theme = THEMES.get(recipient_category, THEMES["general"])
    seed = int(hashlib.sha256(public_id.encode("ascii")).hexdigest()[:8], 16)
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    base = theme["background"]
    for y in range(HEIGHT):
        shade = y / HEIGHT
        draw.line((0, y, WIDTH, y), fill=tuple(
            int(channel + (18 - channel) * shade * 0.15)
            for channel in base
        ))

    _draw_firework(draw, 125, 118, 64, seed)
    _draw_firework(draw, 1075, 120, 76, seed >> 4)
    _draw_firework(draw, 180, 492, 40, seed >> 8)
    _draw_firework(draw, 1020, 488, 42, seed >> 12)
    symbol = theme["symbol"]
    symbol_font = _font(38, bold=True)
    draw.text((118, 210), symbol, font=symbol_font, fill=theme["accent"], anchor="mm")
    draw.text((1082, 210), symbol, font=symbol_font, fill=theme["accent"], anchor="mm")

    draw.rounded_rectangle(
        (34, 34, WIDTH - 34, HEIGHT - 34),
        radius=28,
        outline=theme["gold"],
        width=2,
    )
    draw.rounded_rectangle(
        (47, 47, WIDTH - 47, HEIGHT - 47),
        radius=22,
        outline=theme["accent"],
        width=1,
    )

    headline = "HAPPY NEW YEAR 2027"
    draw.text(
        (WIDTH // 2, 137),
        headline,
        font=_fit_font(draw, headline, 880, 48, bold=True, serif=True),
        fill=theme["gold"],
        anchor="mm",
    )
    draw.line((365, 181, 835, 181), fill="#a97a2e", width=2)

    recipient = recipient_name.strip() or "Someone Special"
    draw.text(
        (WIDTH // 2, 284),
        recipient,
        font=_fit_font(draw, recipient, 900, 62, bold=True, serif=True),
        fill="#fff5dc",
        anchor="mm",
    )
    draw.text(
        (WIDTH // 2, 358),
        f"WITH LOVE FROM {sender_name.strip()}",
        font=_fit_font(draw, f"WITH LOVE FROM {sender_name.strip()}", 900, 23, bold=True),
        fill="#d2bd8c",
        anchor="mm",
    )

    button = (370, 442, 830, 510)
    draw.rounded_rectangle(button, radius=18, fill=theme["gold"], outline=theme["accent"], width=2)
    call_to_action = "OPEN YOUR SPECIAL LETTER"
    draw.text(
        (WIDTH // 2, 476),
        call_to_action,
        font=_fit_font(draw, call_to_action, 410, 23, bold=True),
        fill="#17130c",
        anchor="mm",
    )

    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    output.seek(0)
    return output
