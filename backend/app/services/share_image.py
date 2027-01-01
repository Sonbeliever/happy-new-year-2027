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


def create_share_image(public_id, recipient_name, sender_name):
    seed = int(hashlib.sha256(public_id.encode("ascii")).hexdigest()[:8], 16)
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    for y in range(HEIGHT):
        shade = 7 + int(9 * (1 - abs(y - HEIGHT / 2) / (HEIGHT / 2)))
        draw.line((0, y, WIDTH, y), fill=(shade, shade, shade + 5))

    _draw_firework(draw, 125, 118, 64, seed)
    _draw_firework(draw, 1075, 120, 76, seed >> 4)
    _draw_firework(draw, 180, 492, 40, seed >> 8)
    _draw_firework(draw, 1020, 488, 42, seed >> 12)

    draw.rounded_rectangle(
        (34, 34, WIDTH - 34, HEIGHT - 34),
        radius=28,
        outline="#8b672b",
        width=2,
    )
    draw.rounded_rectangle(
        (47, 47, WIDTH - 47, HEIGHT - 47),
        radius=22,
        outline="#332814",
        width=1,
    )

    headline = "HAPPY NEW YEAR 2027"
    draw.text(
        (WIDTH // 2, 137),
        headline,
        font=_fit_font(draw, headline, 880, 48, bold=True, serif=True),
        fill="#f0d48a",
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
    draw.rounded_rectangle(button, radius=18, fill="#d3a84f", outline="#f2db9d", width=2)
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
