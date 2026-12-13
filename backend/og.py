"""Open Graph share images (1200x630 PNG) for /u/<username>, drawn with Pillow.

Uses Pillow's bundled scalable font so no font files need to ship with the app.
Only data that is already public on the profile page is drawn.
"""
import io

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
NAVY = (19, 32, 58)        # brand ink, #13203a
NAVY_TEXT = (47, 75, 128)  # accent-600, for links and counts
NAVY_SOFT = (238, 242, 249)
SAFFRON = (246, 171, 46)
INK = NAVY
MUTED = (71, 85, 105)
GREEN = (4, 120, 87)
GREEN_SOFT = (236, 253, 245)
WHITE = (255, 255, 255)
PAD = 80


def _font(size):
    return ImageFont.load_default(size=size)


def _fit(draw, text, font, max_width):
    """Truncate with an ellipsis so text never runs off the card."""
    if draw.textlength(text, font=font) <= max_width:
        return text
    while text and draw.textlength(text + "…", font=font) > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def _initials(name):
    parts = [p for p in (name or "").split() if p[:1].isalpha()]
    return ("".join(p[0] for p in parts[:2]) or "N").upper()


def _header(draw):
    draw.rectangle([0, 0, W, 12], fill=SAFFRON)
    # The mark from favicon.svg (32-unit grid) scaled to 52px: N stroke ending in a saffron dot.
    k, ox, oy = 52 / 32, PAD, 56
    pt = lambda x, y: (ox + x * k, oy + y * k)
    draw.rounded_rectangle([ox, oy, ox + 52, oy + 52], radius=13, fill=NAVY)
    draw.line([pt(10, 22.5), pt(10, 9.5), pt(22, 22), pt(22, 14)], fill=WHITE, width=5, joint="curve")
    for x, y in ((10, 22.5), (10, 9.5), (22, 22), (22, 14)):  # round caps and corners
        cx, cy = pt(x, y)
        draw.ellipse([cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5], fill=WHITE)
    cx, cy = pt(22, 9.6)
    draw.ellipse([cx - 3.9, cy - 3.9, cx + 3.9, cy + 3.9], fill=SAFFRON)
    draw.text((PAD + 68, 82), "Nivaya", font=_font(34), fill=INK, anchor="lm", stroke_width=1, stroke_fill=INK)


def _pill(draw, x, y, text, fg, bg, check=False):
    font = _font(30)
    icon = 34 if check else 0  # the bundled font has no ✓ glyph, so draw one
    w = draw.textlength(text, font=font) + 48 + icon
    draw.rounded_rectangle([x, y, x + w, y + 60], radius=30, fill=bg)
    if check:
        draw.line([(x + 24, y + 31), (x + 32, y + 39), (x + 48, y + 21)], fill=fg, width=4, joint="curve")
    draw.text((x + 24 + icon, y + 30), text, font=font, fill=fg, anchor="lm")
    return x + w + 16


def render_profile(profile):
    """profile: the public_profile() dict, or None for a private/unknown profile."""
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    _header(draw)

    if not profile:
        draw.text((PAD, 260), "Student publications, verified.", font=_font(64), fill=INK,
                  stroke_width=1, stroke_fill=INK)
        draw.text((PAD, 350), "Find legit venues and see where students actually got published.",
                  font=_font(32), fill=MUTED)
        draw.text((PAD, H - 70), "nivaya.xyz", font=_font(30), fill=NAVY_TEXT, anchor="ls")
        return _png(img)

    # Initials avatar (we don't fetch the Google photo server-side).
    cx, cy, r = PAD + 70, 245, 70
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=NAVY_SOFT)
    draw.text((cx, cy), _initials(profile.get("full_name")), font=_font(56), fill=NAVY_TEXT, anchor="mm",
              stroke_width=1, stroke_fill=NAVY_TEXT)

    text_x = PAD + 170
    max_w = W - text_x - PAD
    name = profile.get("full_name") or profile["username"]
    draw.text((text_x, 215), _fit(draw, name, _font(64), max_w), font=_font(64), fill=INK, anchor="ls",
              stroke_width=1, stroke_fill=INK)
    year = profile.get("grad_year")
    sub = " · ".join(x for x in (profile.get("college"), profile.get("branch"),
                                 f"Class of {year}" if year else None) if x)
    if sub:
        draw.text((text_x, 270), _fit(draw, sub, _font(32), max_w), font=_font(32), fill=MUTED, anchor="ls")

    c = profile["counts"]
    x = PAD
    x = _pill(draw, x, 360, f"{c['papers']} paper{'s' if c['papers'] != 1 else ''}", NAVY_TEXT, NAVY_SOFT)
    if c["accepted"]:
        x = _pill(draw, x, 360, f"{c['accepted']} accepted", GREEN, GREEN_SOFT)
    if c["verified"]:
        _pill(draw, x, 360, f"{c['verified']} verified author", GREEN, GREEN_SOFT, check=True)

    latest = next((p for p in profile["papers"] if p["outcome"] == "accepted"), None)
    if latest:
        line = f"Latest: {latest['title']}"
        if latest.get("venue_name"):
            line += f" · {latest['venue_name']} {latest['year']}"
        draw.text((PAD, 480), _fit(draw, line, _font(28), W - 2 * PAD), font=_font(28), fill=MUTED)

    draw.text((PAD, H - 50), f"nivaya.xyz/u/{profile['username']}", font=_font(30), fill=NAVY_TEXT, anchor="ls")
    return _png(img)


def _png(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
