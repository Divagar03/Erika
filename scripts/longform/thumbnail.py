"""High-impact 1280x720 YouTube thumbnail studio using Pillow.
Generates genuinely diverse, topic-grounded thumbnails across 6 distinct visual
archetypes, 10 high-contrast color palettes, 3 font profiles, multi-image selection,
and factual hook extraction—preventing repetitive channel-grid visuals.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent.parent.parent
THUMBNAIL_DIR = ROOT / "data" / "longform_thumbnails"
THUMB_HISTORY_FILE = ROOT / "data" / "thumbnail_history.json"

W, H = 1280, 720
YOUTUBE_TIMESTAMP_SAFE_X = 1040
YOUTUBE_TIMESTAMP_SAFE_Y = 595

ARCHETYPES = [
    "full_bleed_top_scrim",
    "diagonal_slash",
    "telemetry_blueprint",
    "bold_poster_frame",
    "spotlight_callout",
    "dual_split_panel",
]

PALETTES: list[dict[str, Any]] = [
    {
        "id": "racing_red",
        "accent": (232, 34, 45),
        "secondary": (255, 210, 63),
        "bg": (12, 14, 20),
        "text_main": (255, 255, 255),
        "text_accent": (255, 214, 51),
        "badge_text": (255, 255, 255),
        "sat": 1.18,
        "con": 1.12,
    },
    {
        "id": "gulf_cyan_orange",
        "accent": (0, 212, 255),
        "secondary": (255, 107, 26),
        "bg": (10, 16, 26),
        "text_main": (255, 255, 255),
        "text_accent": (0, 225, 255),
        "badge_text": (10, 14, 20),
        "sat": 1.15,
        "con": 1.14,
    },
    {
        "id": "volt_obsidian",
        "accent": (200, 255, 0),
        "secondary": (0, 240, 255),
        "bg": (11, 13, 18),
        "text_main": (255, 255, 255),
        "text_accent": (205, 255, 20),
        "badge_text": (12, 14, 18),
        "sat": 1.16,
        "con": 1.16,
    },
    {
        "id": "collector_cream",
        "accent": (244, 238, 224),
        "secondary": (217, 43, 43),
        "bg": (20, 20, 24),
        "text_main": (255, 255, 255),
        "text_accent": (255, 208, 70),
        "badge_text": (18, 18, 22),
        "sat": 1.12,
        "con": 1.15,
    },
    {
        "id": "heritage_gold",
        "accent": (244, 196, 48),
        "secondary": (220, 68, 55),
        "bg": (18, 12, 12),
        "text_main": (255, 250, 240),
        "text_accent": (248, 204, 64),
        "badge_text": (16, 12, 10),
        "sat": 1.10,
        "con": 1.14,
    },
    {
        "id": "cobalt_coral",
        "accent": (45, 127, 249),
        "secondary": (255, 77, 109),
        "bg": (9, 14, 24),
        "text_main": (255, 255, 255),
        "text_accent": (110, 195, 255),
        "badge_text": (255, 255, 255),
        "sat": 1.18,
        "con": 1.12,
    },
    {
        "id": "emerald_track",
        "accent": (22, 219, 101),
        "secondary": (255, 209, 102),
        "bg": (8, 18, 13),
        "text_main": (255, 255, 255),
        "text_accent": (65, 242, 135),
        "badge_text": (8, 16, 10),
        "sat": 1.16,
        "con": 1.14,
    },
    {
        "id": "amber_carbon",
        "accent": (255, 159, 28),
        "secondary": (0, 240, 255),
        "bg": (14, 14, 16),
        "text_main": (255, 255, 255),
        "text_accent": (255, 178, 56),
        "badge_text": (14, 12, 10),
        "sat": 1.14,
        "con": 1.15,
    },
    {
        "id": "sunset_magenta",
        "accent": (255, 42, 133),
        "secondary": (255, 230, 0),
        "bg": (15, 11, 30),
        "text_main": (255, 255, 255),
        "text_accent": (255, 232, 40),
        "badge_text": (255, 255, 255),
        "sat": 1.20,
        "con": 1.14,
    },
    {
        "id": "titanium_white",
        "accent": (255, 255, 255),
        "secondary": (255, 56, 66),
        "bg": (18, 21, 27),
        "text_main": (255, 255, 255),
        "text_accent": (255, 78, 86),
        "badge_text": (255, 255, 255),
        "sat": 1.14,
        "con": 1.16,
    },
]

FONT_PROFILES: dict[str, list[str]] = {
    "condensed": [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/ARIALNB.TTF",
        "/usr/share/fonts/truetype/bebas-neue/BebasNeue-Regular.ttf",
        "/usr/share/fonts/truetype/bebas-neue/BebasNeue-Bold.ttf",
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoCondensed-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
    ],
    "geometric": [
        "C:/Windows/Fonts/bahnschrift.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/roboto/Roboto-Black.ttf",
        "/usr/share/fonts/truetype/roboto/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "editorial": [
        "C:/Windows/Fonts/ROCKEB.TTF",
        "C:/Windows/Fonts/ROCKB.TTF",
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/trebucbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "mono": [
        "C:/Windows/Fonts/consolab.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}

BANNED_CLICHES = {
    "WHY IT WAS BANNED",
    "THE $6M TRUTH",
    "THE SECRET MANDATE",
    "ENGINEERING DISASTER",
    "BANNED FOR A REASON",
}

FORMAT_ARCHETYPE_AFFINITY: dict[str, list[str]] = {
    "top_10_countdown": ["bold_poster_frame", "diagonal_slash", "dual_split_panel", "full_bleed_top_scrim"],
    "brand_history_evolution": ["dual_split_panel", "full_bleed_top_scrim", "bold_poster_frame", "spotlight_callout"],
    "model_deep_dive": ["spotlight_callout", "full_bleed_top_scrim", "telemetry_blueprint", "diagonal_slash"],
    "head_to_head_comparison": ["dual_split_panel", "diagonal_slash", "bold_poster_frame"],
    "myths_and_facts": ["dual_split_panel", "spotlight_callout", "diagonal_slash", "bold_poster_frame"],
    "engineering_explained": ["telemetry_blueprint", "spotlight_callout", "diagonal_slash", "full_bleed_top_scrim"],
    "what_happened_to": ["full_bleed_top_scrim", "bold_poster_frame", "dual_split_panel", "spotlight_callout"],
    "buyers_guide_ownership": ["bold_poster_frame", "spotlight_callout", "full_bleed_top_scrim", "telemetry_blueprint"],
}

FORMAT_FALLBACK_HOOKS: dict[str, list[tuple[str, str]]] = {
    "model_deep_dive": [
        ("FULL BREAKDOWN", "BUILT WITHOUT LIMITS"),
        ("UNDER THE SKIN", "PURE MECHANICAL ART"),
        ("TRACK BENCHMARK", "ZERO COMPROMISE"),
        ("INSIDE THE SPEC", "BEYOND THE HYPE"),
    ],
    "engineering_explained": [
        ("AERO & CHASSIS", "HOW IT WORKS"),
        ("BLUEPRINT FILE", "RADICAL PHYSICS"),
        ("CLEVER ENGINEERING", "HIDDEN GENIUS"),
        ("INSIDE THE TECH", "MECHANICAL EDGE"),
    ],
    "myths_and_facts": [
        ("FACT CHECK", "REALITY VS CLAIM"),
        ("MYTH BUSTED", "THE REAL NUMBERS"),
        ("INTERNET LORE", "TESTED & PROVEN"),
        ("HYPE CHECK", "WHAT ACTUALLY HAPPENED"),
    ],
    "what_happened_to": [
        ("LOST ARCHIVE", "GONE TOO SOON"),
        ("END OF AN ERA", "WHY PRODUCTION STOPPED"),
        ("CULT CLASSIC", "FORGOTTEN GEM"),
        ("FINAL CHAPTER", "KILLED IN ITS PRIME"),
    ],
    "brand_history_evolution": [
        ("EVOLUTION", "HOW IT ALL STARTED"),
        ("MARQUE STORY", "BUILT FROM NOTHING"),
        ("DESIGN LEGACY", "AHEAD OF ITS ERA"),
        ("TURNING POINT", "REWRITING THE RULES"),
    ],
    "buyers_guide_ownership": [
        ("OWNERSHIP FILE", "WORTH THE RISK?"),
        ("BUYER REALITY", "TRUE RUNNING COSTS"),
        ("GARAGE CHECK", "BUY OR WALK AWAY?"),
        ("VALUE REPORT", "HIDDEN OWNERSHIP TRAP"),
    ],
    "top_10_countdown": [
        ("STANDOUT PICK", "RAISED THE BAR"),
        ("BENCHMARK LIST", "REDEFINED SPEED"),
        ("TOP TIER", "HARD TO BEAT"),
        ("RANKED", "EXTREME DESIGN"),
    ],
    "head_to_head_comparison": [
        ("HEAD TO HEAD", "TWO DIFFERENT WORLDS"),
        ("THE SHOWDOWN", "WHICH WINS ON ROAD?"),
        ("RIVAL CLASH", "CLOSER THAN YOU THINK"),
        ("SIDE BY SIDE", "DIFFERENT PHILOSOPHY"),
    ],
}


def format_subject_name(brand: str, model: str) -> str:
    """Build clean display name without duplicated brand prefixes or catalog notes."""
    b = re.sub(r"\s+", " ", (brand or "").strip())
    m = re.sub(r"\((?:all generations|1964 to present|all variants)\)", "", model or "", flags=re.IGNORECASE)
    m = re.sub(r"\s+", " ", m).strip()
    if not b:
        return m or "Automotive Icon"
    if not m:
        return b
    b_low = b.lower()
    m_low = m.lower()
    if m_low == b_low or m_low.startswith(b_low + " ") or m_low.startswith(b_low + "-"):
        return m
    return f"{b} {m}".strip()


def _sanitize_display_text(text: str) -> str:
    """Keep ASCII/basic typographic punctuation only so display fonts never render missing glyph boxes."""
    if not text:
        return ""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    text = re.sub(r"[^\x20-\x7E]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _get_font(size: int, profile: str = "condensed") -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load bold display font for requested typography profile on Windows or Linux."""
    candidates = FONT_PROFILES.get(profile, FONT_PROFILES["condensed"]) + FONT_PROFILES["geometric"]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont | ImageFont.FreeTypeFont) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    return int(bbox[2] - bbox[0]), int(bbox[3] - bbox[1])


def _wrap_text(text: str, font: ImageFont.ImageFont | ImageFont.FreeTypeFont, max_width: int, draw: ImageDraw.ImageDraw, max_lines: int = 2) -> list[str]:
    """Word-wrap text cleanly to fit inside max_width without ever chopping mid-word."""
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        candidate = f"{cur} {w}"
        cw, _ = _measure_text(draw, candidate, font)
        if cw <= max_width:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)

    if len(lines) <= max_lines:
        return lines

    # Balance across max_lines or let caller shrink font size
    return lines[:max_lines]


def _fit_text_block(
    draw: ImageDraw.ImageDraw,
    text: str,
    profile: str,
    max_width: int,
    max_height: int,
    start_size: int = 96,
    min_size: int = 38,
    max_lines: int = 2,
    line_spacing: float = 1.08,
) -> tuple[ImageFont.ImageFont | ImageFont.FreeTypeFont, list[str], int]:
    """Find largest font size where all words fit cleanly within max_width x max_height."""
    words = text.split()
    if not words:
        return _get_font(min_size, profile), [], 0

    for size in range(start_size, min_size - 1, -4):
        font = _get_font(size, profile)
        # Re-wrap tracking all words
        lines: list[str] = []
        cur = words[0]
        too_wide_single = _measure_text(draw, cur, font)[0] > max_width
        for w in words[1:]:
            if _measure_text(draw, w, font)[0] > max_width:
                too_wide_single = True
                break
            cand = f"{cur} {w}"
            if _measure_text(draw, cand, font)[0] <= max_width:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)

        if too_wide_single or len(lines) > max_lines:
            continue

        line_heights = [_measure_text(draw, ln, font)[1] for ln in lines]
        total_h = int(sum(line_heights) * line_spacing)
        if total_h <= max_height and all(_measure_text(draw, ln, font)[0] <= max_width for ln in lines):
            return font, lines, total_h

    font = _get_font(min_size, profile)
    lines = _wrap_text(text, font, max_width, draw, max_lines=max_lines)
    total_h = sum(_measure_text(draw, ln, font)[1] for ln in lines)
    return font, lines, int(total_h * line_spacing)


def _draw_styled_text_lines(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    lines: list[str],
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
    stroke_fill: tuple[int, int, int] = (0, 0, 0),
    stroke_width: int = 5,
    shadow_offset: int = 6,
    line_gap: int = 8,
    align: str = "left",
    block_width: int = 0,
) -> int:
    """Draw multi-line text with clean drop shadow and crisp outline. Returns bottom y."""
    x0, y = pos
    for line in lines:
        lw, lh = _measure_text(draw, line, font)
        if align == "center" and block_width > 0:
            x = x0 + (block_width - lw) // 2
        elif align == "right" and block_width > 0:
            x = x0 + block_width - lw
        else:
            x = x0
        if shadow_offset > 0:
            draw.text((x + shadow_offset, y + shadow_offset), line, font=font, fill=(0, 0, 0))
        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill,
            stroke_width=stroke_width,
            stroke_fill=stroke_fill,
        )
        y += lh + line_gap
    return y


def _auto_contrast_text(fill: tuple[int, int, int]) -> tuple[int, int, int]:
    """Return dark or white text based on WCAG relative luminance of fill color."""
    r, g, b = fill
    luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (14, 16, 20) if luma > 155 else (255, 255, 255)


def _draw_pill_badge(
    draw: ImageDraw.ImageDraw,
    pos: tuple[int, int],
    text: str,
    fill: tuple[int, int, int],
    text_fill: tuple[int, int, int] | None = None,
    outline: tuple[int, int, int] | None = (255, 255, 255),
    font_size: int = 32,
    profile: str = "geometric",
    pad_x: int = 20,
    pad_y: int = 10,
    radius: int = 8,
    max_width: int = 580,
    align_right_x: int | None = None,
) -> tuple[int, int, int, int]:
    """Draw an auto-sized pill badge that NEVER overflows its text bounds and guarantees legible contrast."""
    clean = _sanitize_display_text(text).upper()
    if not clean:
        return (pos[0], pos[1], pos[0], pos[1])

    font = _get_font(font_size, profile)
    tw, th = _measure_text(draw, clean, font)
    while tw + pad_x * 2 > max_width and font_size > 20:
        font_size -= 2
        font = _get_font(font_size, profile)
        tw, th = _measure_text(draw, clean, font)

    box_w = tw + pad_x * 2
    box_h = th + pad_y * 2 + 4
    y1 = pos[1]
    x1 = (align_right_x - box_w) if align_right_x is not None else pos[0]
    x2 = x1 + box_w
    y2 = y1 + box_h

    # Ensure readable contrast between fill and text_fill
    resolved_text_fill = text_fill if text_fill is not None else _auto_contrast_text(fill)
    fill_luma = 0.2126 * fill[0] + 0.7152 * fill[1] + 0.0722 * fill[2]
    txt_luma = 0.2126 * resolved_text_fill[0] + 0.7152 * resolved_text_fill[1] + 0.0722 * resolved_text_fill[2]
    if abs(fill_luma - txt_luma) < 95:
        resolved_text_fill = _auto_contrast_text(fill)

    draw.rounded_rectangle([x1, y1, x2, y2], radius=radius, fill=fill, outline=outline, width=2 if outline else 0)
    bbox = draw.textbbox((0, 0), clean, font=font)
    tx = x1 + pad_x - bbox[0]
    ty = y1 + pad_y - bbox[1] + 1
    draw.text((tx, ty), clean, font=font, fill=resolved_text_fill)
    return (x1, y1, x2, y2)


def _score_photo_for_thumbnail(path: Path) -> float:
    """Rank candidate photos for aspect fitness, resolution, colorfulness, and sharpness."""
    try:
        with Image.open(path) as im:
            w, h = im.size
            if w < 500 or h < 350:
                return -1.0
            ar = w / float(h)
            # Prefer horizontal/landscape ~1.4-1.85 over tall portrait photos
            if ar < 1.0:
                ar_score = 0.25
            elif 1.3 <= ar <= 1.9:
                ar_score = 1.0 - abs(ar - 1.65) * 0.25
            else:
                ar_score = 0.75

            res_score = min(1.0, (w * h) / (1600 * 900))
            thumb = im.convert("RGB").resize((160, 90), Image.Resampling.BILINEAR)
            edges = thumb.filter(ImageFilter.FIND_EDGES)
            edge_mean = sum(ImageStat.Stat(edges).mean) / 3.0
            hsv = thumb.convert("HSV")
            sat_mean = ImageStat.Stat(hsv).mean[1]
            luma_std = ImageStat.Stat(thumb.convert("L")).stddev[0]

            # Penalize nearly black or washed-out frames
            luma_mean = ImageStat.Stat(thumb.convert("L")).mean[0]
            exposure_penalty = 0.0 if 35 <= luma_mean <= 220 else -0.35

            return (
                ar_score * 3.5
                + res_score * 1.5
                + min(1.0, edge_mean / 45.0) * 1.5
                + min(1.0, sat_mean / 120.0) * 1.2
                + min(1.0, luma_std / 65.0) * 1.0
                + exposure_penalty
            )
    except Exception:
        return -1.0


def _select_best_car_images(
    car_image_path: Path | None,
    car_image_paths: list[Path] | None,
    max_count: int = 3,
) -> list[Path]:
    """Select the highest-quality distinct landscape candidate images."""
    candidates: list[Path] = []
    seen: set[str] = set()
    for p in ([car_image_path] if car_image_path else []) + list(car_image_paths or []):
        if not p:
            continue
        p_obj = Path(p)
        key = str(p_obj.resolve()) if p_obj.exists() else str(p_obj)
        if p_obj.exists() and key not in seen:
            seen.add(key)
            candidates.append(p_obj)

    scored = []
    for c in candidates:
        sc = _score_photo_for_thumbnail(c)
        if sc >= 0:
            scored.append((sc, c))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [c for _, c in scored[:max_count]]


def _prepare_cover_image(
    path: Path | None,
    size: tuple[int, int],
    centering: tuple[float, float] = (0.5, 0.55),
    saturation: float = 1.15,
    contrast: float = 1.12,
    brightness: float = 1.0,
) -> Image.Image:
    """Load and full-bleed cover-crop image cleanly (zero empty borders) with subtle studio grading."""
    tw, th = size
    if path and path.exists():
        try:
            with Image.open(path) as raw:
                img = ImageOps.exif_transpose(raw).convert("RGB")
            img = ImageOps.fit(img, (tw, th), method=Image.Resampling.LANCZOS, centering=centering)
            if saturation != 1.0:
                img = ImageEnhance.Color(img).enhance(saturation)
            if contrast != 1.0:
                img = ImageEnhance.Contrast(img).enhance(contrast)
            if brightness != 1.0:
                img = ImageEnhance.Brightness(img).enhance(brightness)
            return img
        except Exception:
            pass
    return Image.new("RGB", (tw, th), color=(18, 22, 32))


def _apply_directional_scrim(
    base: Image.Image,
    direction: str = "top",
    span_px: int = 360,
    max_alpha: int = 230,
    color: tuple[int, int, int] = (6, 8, 12),
) -> Image.Image:
    """Blend smooth alpha gradient scrim onto base image for effortless text readability."""
    w, h = base.size
    alpha_mask = Image.new("L", (w, h), 0)
    mask_draw = ImageDraw.Draw(alpha_mask)

    if direction == "top":
        lim = min(span_px, h)
        for y in range(lim):
            t = 1.0 - (y / float(max(1, lim)))
            a = int(max_alpha * (t ** 1.35))
            mask_draw.line([(0, y), (w, y)], fill=a)
    elif direction == "bottom":
        lim = min(span_px, h)
        start_y = h - lim
        for i in range(lim):
            t = i / float(max(1, lim))
            a = int(max_alpha * (t ** 1.25))
            mask_draw.line([(0, start_y + i), (w, start_y + i)], fill=a)
    elif direction == "left":
        lim = min(span_px, w)
        for x in range(lim):
            t = 1.0 - (x / float(max(1, lim)))
            a = int(max_alpha * (t ** 1.35))
            mask_draw.line([(x, 0), (x, h)], fill=a)
    elif direction == "right":
        lim = min(span_px, w)
        start_x = w - lim
        for i in range(lim):
            t = i / float(max(1, lim))
            a = int(max_alpha * (t ** 1.35))
            mask_draw.line([(start_x + i, 0), (start_x + i, h)], fill=a)

    overlay = Image.new("RGBA", (w, h), (*color, 255))
    overlay.putalpha(alpha_mask)
    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def _extract_verified_cues(brand: str, model: str, facts: dict[str, Any] | None) -> dict[str, str]:
    """Extract real verified year, HP, top speed, engine, and limited run numbers from Wikipedia summary."""
    cues: dict[str, str] = {}
    summary = ""
    if facts:
        summary = f"{facts.get('model_summary', '')} {facts.get('brand_summary', '')}"
    corpus = f"{brand} {model} {summary}"

    year_m = re.search(r"\b(19[1-9]\d|20[0-2]\d)\b", f"{model} {summary[:400]}")
    if year_m:
        cues["year"] = year_m.group(1)

    hp_m = re.search(r"\b(\d{3,4}(?:,\d{3})?)\s*(?:hp|bhp|horsepower|ps|kw)\b", summary, re.IGNORECASE)
    if hp_m:
        unit = hp_m.group(0).split()[-1].upper()
        if unit in ("HP", "BHP", "PS", "KW"):
            cues["power"] = f"{hp_m.group(1)} {unit}"
        else:
            cues["power"] = f"{hp_m.group(1)} HP"

    mph_m = re.search(r"\b(\d{3})\s*(?:mph|km/h)\b", summary, re.IGNORECASE)
    if mph_m:
        cues["speed"] = mph_m.group(0).upper()

    eng_m = re.search(
        r"\b(W16|V12|V10|V8|V6|W12|flat-6|boxer|twin-turbo|supercharged|rotary|hybrid|electric)\b",
        summary,
        re.IGNORECASE,
    )
    if eng_m:
        cues["engine"] = eng_m.group(1).upper()

    units_m = re.search(r"\b(?:only|just)\s+(\d{1,3})\s+(?:units?|cars?|vehicles?|examples?|built|made|produced)\b", summary, re.IGNORECASE)
    if units_m:
        cues["units"] = f"ONLY {units_m.group(1)} BUILT"

    return cues


def _load_thumb_history() -> list[dict[str, str]]:
    if not THUMB_HISTORY_FILE.exists():
        return []
    try:
        data = json.loads(THUMB_HISTORY_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data[-20:]
    except Exception:
        pass
    return []


def _save_thumb_history(entry: dict[str, str]) -> None:
    try:
        THUMB_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        hist = _load_thumb_history()
        hist = [h for h in hist if h.get("episode_id") != entry.get("episode_id")]
        hist.append(entry)
        THUMB_HISTORY_FILE.write_text(json.dumps(hist[-25:], indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        print(f"  [Thumbnail] Notice saving history: {exc}")


def _is_clean_hook(eyebrow: str, hook: str, recent_hooks: set[str]) -> bool:
    e_up = eyebrow.upper().strip()
    h_up = hook.upper().strip()
    if not h_up or len(h_up) > 26 or len(e_up) > 22:
        return False
    if h_up in BANNED_CLICHES or e_up in BANNED_CLICHES:
        return False
    if h_up in recent_hooks or e_up in recent_hooks:
        return False
    if "WHY IT WAS BANNED" in h_up or "$6M TRUTH" in h_up or "SECRET MANDATE" in e_up or "ENGINEERING DISASTER" in e_up:
        return False
    return True


def _generate_thumbnail_copy(
    brand: str,
    model: str,
    format_id: str,
    format_name: str,
    hook_style_id: str,
    facts: dict[str, Any] | None,
    env: dict[str, Any] | None,
    history: list[dict[str, str]],
) -> dict[str, str]:
    """Produce short, factual, non-repeating eyebrow badge + punchy thumbnail hook + spec chip."""
    subject = format_subject_name(brand, model)
    cues = _extract_verified_cues(brand, model, facts)
    recent_hooks = {
        str(h.get("hook", "")).upper().strip() for h in history[-10:] if h.get("hook")
    } | {
        str(h.get("eyebrow", "")).upper().strip() for h in history[-6:] if h.get("eyebrow")
    }

    # Optional crisp LLM call when Gemini key is available (strict JSON, 10s timeout)
    gemini_key = (env or {}).get("gemini_key") or os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        model_name = (env or {}).get("gemini_model") or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        summary_snippet = ((facts or {}).get("model_summary") or "")[:450]
        avoid_list = sorted(list(recent_hooks | BANNED_CLICHES))[:14]
        prompt = (
            f"Design short text for a YouTube thumbnail about '{subject}'.\n"
            f"Video format: {format_name} ({format_id}).\n"
            f"Verified context: {summary_snippet or 'Automotive engineering documentary'}\n"
            f"Rules:\n"
            f"1. eyebrow: 1-3 words, MAX 18 characters (e.g. '1948 PROTOTYPE', 'JDM BENCHMARK', 'SPEC DOSSIER').\n"
            f"2. hook: 2-4 words, MAX 22 characters, strong curiosity grounded ONLY in real facts (no fake $6M/banned clickbait, do NOT repeat car name).\n"
            f"3. NEVER use any phrase in: {avoid_list}\n"
            f"Return STRICT JSON ONLY: {{\"eyebrow\": \"...\", \"hook\": \"...\"}}"
        )
        try:
            import requests
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            res = requests.post(
                url,
                headers={"x-goog-api-key": gemini_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.85, "maxOutputTokens": 120, "responseMimeType": "application/json"},
                },
                timeout=10,
            )
            if res.status_code == 200:
                raw_txt = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                start, end = raw_txt.find("{"), raw_txt.rfind("}") + 1
                if start >= 0 and end > start:
                    parsed = json.loads(raw_txt[start:end])
                    eb = _sanitize_display_text(parsed.get("eyebrow", "")).upper()
                    hk = _sanitize_display_text(parsed.get("hook", "")).upper()
                    if _is_clean_hook(eb, hk, recent_hooks):
                        stat_chip = cues.get("power") or cues.get("speed") or cues.get("units") or cues.get("engine") or cues.get("year") or ""
                        return {"subject": subject, "eyebrow": eb, "hook": hk, "stat_chip": stat_chip}
        except Exception:
            pass

    # Fact-grounded curated templates (strictly matching active format + extracted facts)
    fact_candidates: list[tuple[str, str]] = []
    if cues.get("units"):
        fact_candidates.append((f"{cues.get('year', 'RARE')} ARCHIVE".strip(), cues["units"]))
    if cues.get("power") and cues.get("engine"):
        fact_candidates.append((cues["engine"], f"{cues['power']} MACHINE"))
    elif cues.get("power"):
        fact_candidates.append(("VERIFIED SPEC", f"{cues['power']} REALITY"))
    if cues.get("speed"):
        fact_candidates.append(("TOP SPEED TEST", f"{cues['speed']} CAPABLE"))
    if cues.get("year"):
        y = int(cues["year"])
        if y < 1975:
            fact_candidates.append((f"{y} CLASSIC", "AHEAD OF ITS TIME"))
        elif y >= 2024:
            fact_candidates.append((f"{y} ARRIVAL", "THE NEW BENCHMARK"))
        else:
            fact_candidates.append((f"{y} EDITION", "STILL HOLDS UP?"))

    bank = list(FORMAT_FALLBACK_HOOKS.get(format_id, FORMAT_FALLBACK_HOOKS["model_deep_dive"]))
    primary_pool = fact_candidates + bank

    # Rotate strictly within THIS format's pool first so unrelated formats never bleed across
    seed = int(hashlib.md5(f"{subject}_{format_id}_{hook_style_id}".encode("utf-8")).hexdigest()[:8], 16)
    offset = seed % len(primary_pool)
    rotated_primary = primary_pool[offset:] + primary_pool[:offset]

    neutral_pool = FORMAT_FALLBACK_HOOKS["model_deep_dive"] + FORMAT_FALLBACK_HOOKS["engineering_explained"]
    search_order = rotated_primary + neutral_pool

    chosen_eb, chosen_hk = rotated_primary[0]
    for eb, hk in search_order:
        eb_c = _sanitize_display_text(eb).upper()
        hk_c = _sanitize_display_text(hk).upper()
        if _is_clean_hook(eb_c, hk_c, recent_hooks):
            chosen_eb, chosen_hk = eb_c, hk_c
            break

    stat_chip = cues.get("power") or cues.get("speed") or cues.get("units") or cues.get("engine") or cues.get("year") or ""
    stat_chip_clean = _sanitize_display_text(stat_chip).upper()
    eb_up = _sanitize_display_text(chosen_eb).upper()
    hk_up = _sanitize_display_text(chosen_hk).upper()
    # Never duplicate the main hook or eyebrow text inside stat_chip
    if stat_chip_clean and (stat_chip_clean in hk_up or stat_chip_clean in eb_up):
        alt = (cues.get("engine") or cues.get("year") or "").upper()
        stat_chip_clean = alt if (alt and alt not in hk_up and alt not in eb_up) else ""

    return {
        "subject": _sanitize_display_text(subject),
        "eyebrow": _sanitize_display_text(chosen_eb).upper(),
        "hook": _sanitize_display_text(chosen_hk).upper(),
        "stat_chip": stat_chip_clean,
    }


def _render_full_bleed_top_scrim(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 1: Full-bleed hero pushed slightly down, dark upper scrim, clean car below."""
    primary = images[0] if images else None
    canvas = _prepare_cover_image(
        primary, (W, H), centering=(0.5, 0.72), saturation=palette["sat"], contrast=palette["con"]
    )
    canvas = _apply_directional_scrim(canvas, direction="top", span_px=340, max_alpha=235, color=palette["bg"])
    canvas = _apply_directional_scrim(canvas, direction="bottom", span_px=155, max_alpha=185, color=(6, 8, 12))
    draw = ImageDraw.Draw(canvas)

    # Top accent bar + eyebrow pill
    draw.rectangle([0, 0, W, 8], fill=palette["accent"])
    eb_box = _draw_pill_badge(
        draw, (52, 28), copy["eyebrow"], fill=palette["accent"], text_fill=palette["badge_text"],
        outline=(255, 255, 255), font_size=30, profile="geometric"
    )
    if copy.get("stat_chip"):
        _draw_pill_badge(
            draw, (eb_box[2] + 14, 28), copy["stat_chip"], fill=(24, 28, 36), text_fill=palette["text_accent"],
            outline=palette["accent"], font_size=30, profile="mono"
        )

    # Giant top hook headline (stays clear above y=275)
    font_hk, hk_lines, _ = _fit_text_block(
        draw, copy["hook"], font_profile, max_width=1160, max_height=170, start_size=102, min_size=52, max_lines=2
    )
    _draw_styled_text_lines(
        draw, (52, 96), hk_lines, font_hk, fill=palette["text_main"], stroke_width=6, shadow_offset=6
    )

    # Bottom-left sleek subject plate (safely left of YouTube timestamp corner)
    subj = copy["subject"].upper()
    font_sub, sub_lines, sub_h = _fit_text_block(
        draw, subj, "geometric", max_width=860, max_height=66, start_size=44, min_size=26, max_lines=1
    )
    sub_y = H - sub_h - 32
    draw.rectangle([52, sub_y, 62, sub_y + sub_h + 4], fill=palette["secondary"])
    _draw_styled_text_lines(
        draw, (76, sub_y - 2), sub_lines, font_sub, fill=palette["text_accent"], stroke_width=4, shadow_offset=4
    )
    return canvas


def _render_diagonal_slash(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 2: High-energy diagonal slash splitting studio text panel from full-height car photo."""
    text_on_left = (seed % 2 == 0)
    primary = images[0] if images else None
    secondary = images[1] if len(images) > 1 else primary

    # Base textured dark studio side
    base = Image.new("RGB", (W, H), palette["bg"])
    if secondary:
        tex = _prepare_cover_image(secondary, (W, H), centering=(0.5, 0.5), saturation=0.35, contrast=1.15, brightness=0.32)
        tex = tex.filter(ImageFilter.GaussianBlur(radius=4))
        base = Image.blend(base, tex, 0.45)

    # Sharp hero car for the visible polygon
    car_crop_center = (0.35, 0.52) if text_on_left else (0.65, 0.52)
    hero = _prepare_cover_image(primary, (W, H), centering=car_crop_center, saturation=palette["sat"] * 1.05, contrast=palette["con"])

    mask = Image.new("L", (W, H), 0)
    m_draw = ImageDraw.Draw(mask)
    if text_on_left:
        top_x, bot_x = 575, 435
        poly = [(top_x, 0), (W, 0), (W, H), (bot_x, H)]
    else:
        top_x, bot_x = 705, 845
        poly = [(0, 0), (top_x, 0), (bot_x, H), (0, H)]
    m_draw.polygon(poly, fill=255)

    canvas = Image.composite(hero, base, mask)
    draw = ImageDraw.Draw(canvas)

    # Razor-sharp diagonal accent divider + inner bright core
    draw.line([(top_x, 0), (bot_x, H)], fill=palette["accent"], width=16)
    draw.line([(top_x, 0), (bot_x, H)], fill=(255, 255, 255), width=4)

    # Text block cleanly inside dark studio side (never crosses diagonal or bottom-right YouTube badge)
    if text_on_left:
        tx, max_tw = 42, 370
        subj_y_safe = H - 110
    else:
        tx, max_tw = 868, 370
        subj_y_safe = H - 175  # extra clearance above bottom-right 20:00 YouTube badge!

    # Eyebrow badge
    eb_box = _draw_pill_badge(
        draw, (tx, 46), copy["eyebrow"], fill=palette["accent"], text_fill=palette["badge_text"],
        outline=(255, 255, 255), font_size=28, profile="geometric", max_width=max_tw
    )

    # Subject label cleanly below eyebrow
    font_subj, subj_lines, subj_h = _fit_text_block(
        draw, copy["subject"].upper(), "geometric", max_width=max_tw, max_height=120, start_size=42, min_size=24, max_lines=2
    )
    y_after_subj = _draw_styled_text_lines(
        draw, (tx, eb_box[3] + 22), subj_lines, font_subj, fill=palette["text_accent"], stroke_width=4, shadow_offset=4
    )

    # Main giant hook filling middle/lower dark zone
    avail_h = max(140, subj_y_safe - y_after_subj - 20)
    font_hk, hk_lines, _ = _fit_text_block(
        draw, copy["hook"], font_profile, max_width=max_tw, max_height=avail_h, start_size=84, min_size=40, max_lines=3
    )
    _draw_styled_text_lines(
        draw, (tx, y_after_subj + 18), hk_lines, font_hk, fill=palette["text_main"], stroke_width=6, shadow_offset=6, line_gap=10
    )

    if copy.get("stat_chip") and text_on_left:
        _draw_pill_badge(
            draw, (tx, H - 82), copy["stat_chip"], fill=(28, 32, 42), text_fill=palette["secondary"],
            outline=palette["secondary"], font_size=26, profile="mono", max_width=max_tw
        )
    return canvas


def _render_telemetry_blueprint(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 3: Motorsport CAD/Telemetry HUD left panel with crisp reticle callout onto full-bleed car."""
    primary = images[0] if images else None
    canvas = _prepare_cover_image(
        primary, (W, H), centering=(0.74, 0.54), saturation=palette["sat"], contrast=palette["con"]
    )
    canvas = _apply_directional_scrim(canvas, direction="left", span_px=760, max_alpha=245, color=(7, 11, 18))
    draw = ImageDraw.Draw(canvas)

    # Subtle engineering grid inside left dark zone
    for gx in range(40, 560, 80):
        draw.line([(gx, 20), (gx, H - 20)], fill=(22, 34, 52), width=1)
    for gy in range(40, H, 80):
        draw.line([(20, gy), (560, gy)], fill=(22, 34, 52), width=1)

    # Corner camera/HUD brackets
    b_col = palette["accent"]
    for (cx, cy, dx, dy) in [(26, 26, 1, 1), (W - 26, 26, -1, 1), (26, H - 26, 1, -1)]:
        draw.line([(cx, cy), (cx + 42 * dx, cy)], fill=b_col, width=4)
        draw.line([(cx, cy), (cx, cy + 42 * dy)], fill=b_col, width=4)

    # Top CAD header with crisp dark pill backing for bright skies
    draw.rectangle([52, 48, 60, 98], fill=b_col)
    _draw_pill_badge(
        draw, (68, 46), f"SPEC FILE // {copy['eyebrow'][:18]}", fill=(12, 18, 28),
        text_fill=palette["text_accent"], outline=b_col, font_size=26, profile="mono", max_width=540
    )

    # Subject name
    font_sub, sub_lines, _ = _fit_text_block(
        draw, copy["subject"].upper(), "geometric", max_width=540, max_height=110, start_size=48, min_size=28, max_lines=2
    )
    y_next = _draw_styled_text_lines(
        draw, (52, 122), sub_lines, font_sub, fill=palette["text_main"], stroke_width=4, shadow_offset=4
    )

    # Bold engineering hook
    font_hk, hk_lines, _ = _fit_text_block(
        draw, copy["hook"], font_profile, max_width=560, max_height=240, start_size=92, min_size=46, max_lines=2
    )
    y_next = _draw_styled_text_lines(
        draw, (52, y_next + 18), hk_lines, font_hk, fill=palette["text_accent"], stroke_width=6, shadow_offset=6
    )

    # Horizontal HUD divider + callout line pointing to car center-right
    line_y = max(y_next + 22, 500)
    draw.line([(52, line_y), (610, line_y)], fill=b_col, width=3)
    target_x, target_y = 860, 390
    draw.line([(610, line_y), (740, line_y), (target_x - 36, target_y)], fill=b_col, width=3)
    draw.ellipse([target_x - 38, target_y - 38, target_x + 38, target_y + 38], outline=b_col, width=4)
    draw.ellipse([target_x - 10, target_y - 10, target_x + 10, target_y + 10], fill=palette["secondary"])

    if copy.get("stat_chip"):
        _draw_pill_badge(
            draw, (52, line_y + 24), copy["stat_chip"], fill=b_col, text_fill=palette["badge_text"],
            outline=None, font_size=30, profile="mono"
        )
    return canvas


def _render_bold_poster_frame(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 4: High-contrast collector magazine border frame + unobstructed car + clean bottom headline bar."""
    border = 14
    footer_h = 195
    car_area_w = W - border * 2
    car_area_h = H - border * 2 - footer_h

    canvas = Image.new("RGB", (W, H), palette["accent"])
    primary = images[0] if images else None
    car_photo = _prepare_cover_image(
        primary, (car_area_w, car_area_h), centering=(0.5, 0.56), saturation=palette["sat"], contrast=palette["con"]
    )
    canvas.paste(car_photo, (border, border))

    draw = ImageDraw.Draw(canvas)
    # Dark footer panel cleanly below car frame
    footer_top = border + car_area_h
    draw.rectangle([border, footer_top, W - border, H - border], fill=palette["bg"])
    draw.line([(border, footer_top), (W - border, footer_top)], fill=palette["secondary"], width=6)

    # Top-left clean eyebrow badge tucked inside upper frame corner
    _draw_pill_badge(
        draw, (border + 22, border + 20), copy["eyebrow"], fill=palette["bg"],
        text_fill=palette["text_accent"], outline=palette["accent"], font_size=28, profile="geometric"
    )
    if copy.get("stat_chip"):
        _draw_pill_badge(
            draw, (0, border + 20), copy["stat_chip"], fill=palette["secondary"],
            text_fill=(12, 12, 14), outline=(255, 255, 255), font_size=26, profile="mono",
            align_right_x=W - border - 22
        )

    # Footer text kept strictly left of YouTube bottom-right duration badge (x <= 1020)
    text_max_w = YOUTUBE_TIMESTAMP_SAFE_X - 75
    font_sub, sub_lines, sub_h = _fit_text_block(
        draw, copy["subject"].upper(), "geometric", max_width=text_max_w, max_height=46, start_size=34, min_size=24, max_lines=1
    )
    y_s = _draw_styled_text_lines(
        draw, (border + 28, footer_top + 18), sub_lines, font_sub, fill=palette["text_accent"], stroke_width=2, shadow_offset=0
    )

    rem_h = (H - border) - y_s - 10
    font_hk, hk_lines, _ = _fit_text_block(
        draw, copy["hook"], font_profile, max_width=text_max_w, max_height=max(70, rem_h), start_size=82, min_size=42, max_lines=1
    )
    _draw_styled_text_lines(
        draw, (border + 28, y_s + 4), hk_lines, font_hk, fill=palette["text_main"], stroke_width=4, shadow_offset=4
    )
    return canvas


def _render_spotlight_callout(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 5: Full-bleed vibrant hero with localized spotlight focus ring, sleek arrow, & corner hook."""
    top_right = (seed % 2 == 1)
    primary = images[0] if images else None
    canvas = _prepare_cover_image(
        primary, (W, H), centering=(0.5, 0.58), saturation=palette["sat"] * 1.08, contrast=palette["con"]
    )
    canvas = _apply_directional_scrim(canvas, direction="top", span_px=285, max_alpha=220, color=(8, 10, 14))
    canvas = _apply_directional_scrim(canvas, direction="bottom", span_px=130, max_alpha=180, color=(8, 10, 14))
    draw = ImageDraw.Draw(canvas)

    # Focus ring over interesting middle-lower area
    ring_cx = 760 if not top_right else 480
    ring_cy = 435
    draw.ellipse([ring_cx - 72, ring_cy - 72, ring_cx + 72, ring_cy + 72], outline=(255, 255, 255), width=7)
    draw.ellipse([ring_cx - 64, ring_cy - 64, ring_cx + 64, ring_cy + 64], outline=palette["accent"], width=5)

    # Curved/angled geometric arrow from upper headline toward spotlight ring (placed strictly below hook text)
    arrow_color = palette["text_accent"]
    if not top_right:
        eb_box = _draw_pill_badge(
            draw, (48, 28), copy["eyebrow"], fill=palette["secondary"], text_fill=palette["badge_text"],
            outline=(255, 255, 255), font_size=30, profile="geometric"
        )
        if copy.get("stat_chip"):
            _draw_pill_badge(
                draw, (eb_box[2] + 12, 28), copy["stat_chip"], fill=(16, 20, 28), text_fill=palette["text_accent"],
                outline=palette["secondary"], font_size=30, profile="mono"
            )
        font_hk, hk_lines, _ = _fit_text_block(
            draw, copy["hook"], font_profile, max_width=1140, max_height=165, start_size=96, min_size=50, max_lines=2
        )
        y_hook_end = _draw_styled_text_lines(
            draw, (48, eb_box[3] + 12), hk_lines, font_hk, fill=palette["text_main"], stroke_width=6, shadow_offset=6
        )
        arr_y0 = min(max(245, y_hook_end + 8), ring_cy - 65)
        pts = [(360, arr_y0), (520, (arr_y0 + ring_cy - 20) // 2), (ring_cx - 88, ring_cy - 26)]
        draw.line(pts, fill=arrow_color, width=10, joint="curve")
        ax, ay = pts[-1]
        draw.polygon([(ax + 18, ay + 6), (ax - 16, ay - 20), (ax - 22, ay + 18)], fill=arrow_color)
    else:
        eb_box = _draw_pill_badge(
            draw, (52, 28), copy["eyebrow"], fill=palette["accent"], text_fill=palette["badge_text"],
            outline=(255, 255, 255), font_size=30, profile="geometric"
        )
        if copy.get("stat_chip"):
            _draw_pill_badge(
                draw, (0, 28), copy["stat_chip"], fill=(16, 20, 28), text_fill=palette["text_accent"],
                outline=palette["accent"], font_size=30, profile="mono", align_right_x=W - 52
            )
        font_hk, hk_lines, _ = _fit_text_block(
            draw, copy["hook"], font_profile, max_width=1160, max_height=165, start_size=96, min_size=50, max_lines=2
        )
        y_hook_end = _draw_styled_text_lines(
            draw, (68, eb_box[3] + 12), hk_lines, font_hk, fill=palette["text_main"], stroke_width=6, shadow_offset=6,
            align="right", block_width=1160
        )
        arr_y0 = min(max(245, y_hook_end + 8), ring_cy - 65)
        pts = [(880, arr_y0), (720, (arr_y0 + ring_cy - 20) // 2), (ring_cx + 88, ring_cy - 26)]
        draw.line(pts, fill=arrow_color, width=10, joint="curve")
        ax, ay = pts[-1]
        draw.polygon([(ax - 18, ay + 6), (ax + 18, ay - 20), (ax + 22, ay + 18)], fill=arrow_color)

    # Bottom nameplate badge bar (left-aligned)
    font_sub, sub_lines, sub_h = _fit_text_block(
        draw, copy["subject"].upper(), "geometric", max_width=860, max_height=55, start_size=38, min_size=26, max_lines=1
    )
    sub_y = H - sub_h - 30
    draw.rectangle([50, sub_y, 58, sub_y + sub_h + 2], fill=palette["accent"])
    _draw_styled_text_lines(
        draw, (72, sub_y - 2), sub_lines, font_sub, fill=palette["text_accent"], stroke_width=5, shadow_offset=5
    )
    return canvas


def _render_dual_split_panel(
    images: list[Path],
    copy: dict[str, str],
    palette: dict[str, Any],
    font_profile: str,
    seed: int,
) -> Image.Image:
    """Archetype 6: 50/50 split comparing two angles/images (or full hero vs detail/contrast crop)."""
    left_img = images[0] if images else None
    right_img = images[1] if len(images) > 1 else left_img
    same_source = (right_img == left_img)

    half_w = 636
    left_panel = _prepare_cover_image(
        left_img, (half_w, H), centering=(0.45, 0.55), saturation=palette["sat"], contrast=palette["con"]
    )
    if same_source and right_img:
        # Dramatic zoomed detail crop with distinct cool/desaturated contrast for visual duality
        with Image.open(right_img) as raw:
            im = ImageOps.exif_transpose(raw).convert("RGB")
            rw, rh = im.size
            box = (int(rw * 0.25), int(rh * 0.25), int(rw * 0.85), int(rh * 0.85))
            zoomed = im.crop(box)
            zoomed = ImageOps.fit(zoomed, (half_w, H), method=Image.Resampling.LANCZOS)
            zoomed = ImageEnhance.Color(zoomed).enhance(0.45)
            right_panel = ImageEnhance.Contrast(zoomed).enhance(1.28)
    else:
        right_panel = _prepare_cover_image(
            right_img, (half_w, H), centering=(0.55, 0.55), saturation=palette["sat"] * 1.05, contrast=palette["con"]
        )

    canvas = Image.new("RGB", (W, H), palette["bg"])
    canvas.paste(left_panel, (0, 0))
    canvas.paste(right_panel, (W - half_w, 0))

    canvas = _apply_directional_scrim(canvas, direction="top", span_px=150, max_alpha=185, color=(6, 8, 12))
    canvas = _apply_directional_scrim(canvas, direction="bottom", span_px=275, max_alpha=240, color=(6, 8, 12))
    draw = ImageDraw.Draw(canvas)

    # Center split divider
    draw.rectangle([half_w, 0, W - half_w, H], fill=palette["accent"])

    # Corner pills on left & right halves
    _draw_pill_badge(
        draw, (32, 26), copy["eyebrow"], fill=palette["accent"], text_fill=palette["badge_text"],
        outline=(255, 255, 255), font_size=28, profile="geometric", max_width=540
    )
    right_chip = copy.get("stat_chip") or "THE VERDICT"
    _draw_pill_badge(
        draw, (0, 26), right_chip, fill=palette["secondary"],
        text_fill=(12, 14, 18), outline=(255, 255, 255), font_size=28, profile="mono", max_width=540,
        align_right_x=W - 32
    )

    # Lower band centered/left-balanced headline strictly clear of bottom-right timestamp
    safe_w = YOUTUBE_TIMESTAMP_SAFE_X - 60
    font_sub, sub_lines, _ = _fit_text_block(
        draw, copy["subject"].upper(), "geometric", max_width=safe_w, max_height=54, start_size=40, min_size=24, max_lines=1
    )
    y_s = _draw_styled_text_lines(
        draw, (46, H - 196), sub_lines, font_sub, fill=palette["text_accent"], stroke_width=4, shadow_offset=4
    )
    font_hk, hk_lines, _ = _fit_text_block(
        draw, copy["hook"], font_profile, max_width=safe_w, max_height=115, start_size=88, min_size=46, max_lines=1
    )
    _draw_styled_text_lines(
        draw, (46, y_s + 4), hk_lines, font_hk, fill=palette["text_main"], stroke_width=6, shadow_offset=6
    )
    return canvas


ARCHETYPE_RENDERERS = {
    "full_bleed_top_scrim": _render_full_bleed_top_scrim,
    "diagonal_slash": _render_diagonal_slash,
    "telemetry_blueprint": _render_telemetry_blueprint,
    "bold_poster_frame": _render_bold_poster_frame,
    "spotlight_callout": _render_spotlight_callout,
    "dual_split_panel": _render_dual_split_panel,
}


def _score_thumbnail_quality(image: Image.Image) -> float:
    """Evaluate clickability using contrast, color vibrancy, and dynamic tonal range."""
    luma_stat = ImageStat.Stat(image.convert("L"))
    luma_std = float(luma_stat.stddev[0])
    hsv = image.convert("HSV").resize((160, 90), Image.Resampling.BILINEAR)
    sat_mean = float(ImageStat.Stat(hsv).mean[1])
    edges = image.convert("RGB").resize((160, 90), Image.Resampling.BILINEAR).filter(ImageFilter.FIND_EDGES)
    edge_mean = float(ImageStat.Stat(edges).mean[0])
    return luma_std * 0.55 + sat_mean * 0.30 + edge_mean * 0.35


def _choose_two_variants(
    format_id: str,
    images: list[Path],
    history: list[dict[str, str]],
    seed: int,
) -> tuple[tuple[str, dict[str, Any], str], tuple[str, dict[str, Any], str]]:
    """Select two genuinely distinct (archetype, palette, font_profile) combinations avoiding recent repeats."""
    recent_archs = [h.get("archetype") for h in history[-4:] if h.get("archetype")]
    recent_pals = [h.get("palette") for h in history[-5:] if h.get("palette")]

    affinities = [a for a in FORMAT_ARCHETYPE_AFFINITY.get(format_id, ARCHETYPES) if a in ARCHETYPE_RENDERERS]
    ordered_archs = affinities + [a for a in ARCHETYPES if a not in affinities]
    if len(images) < 2 and "dual_split_panel" in ordered_archs:
        # Prefer dual_split_panel later when only 1 image exists
        ordered_archs = [a for a in ordered_archs if a != "dual_split_panel"] + ["dual_split_panel"]

    fresh_archs = [a for a in ordered_archs if a not in recent_archs] or [
        a for a in ordered_archs if a != (recent_archs[-1] if recent_archs else "")
    ]
    arch_a = fresh_archs[seed % len(fresh_archs)]
    remaining_archs = [a for a in fresh_archs if a != arch_a] or [a for a in ARCHETYPES if a != arch_a]
    arch_b = remaining_archs[(seed + 1) % len(remaining_archs)]

    fresh_pals = [p for p in PALETTES if p["id"] not in recent_pals] or PALETTES
    pal_a = fresh_pals[seed % len(fresh_pals)]
    rem_pals = [p for p in fresh_pals if p["id"] != pal_a["id"]] or [p for p in PALETTES if p["id"] != pal_a["id"]]
    pal_b = rem_pals[(seed + 3) % len(rem_pals)]

    fonts_list = ["condensed", "geometric", "editorial"]
    font_a = fonts_list[seed % len(fonts_list)]
    font_b = fonts_list[(seed + 1) % len(fonts_list)]
    return (arch_a, pal_a, font_a), (arch_b, pal_b, font_b)


def generate_thumbnail(
    brand: str,
    model: str,
    format_name: str,
    car_image_path: Path | None,
    episode_id: str,
    car_image_paths: list[Path] | None = None,
    facts: dict[str, Any] | None = None,
    format_id: str = "model_deep_dive",
    hook_style_id: str = "provocative_claim",
    env: dict[str, Any] | None = None,
) -> Path:
    """Generate two distinct 1280x720 thumbnail archetypes, pick highest score, and persist anti-repeat history."""
    THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
    out_a = THUMBNAIL_DIR / f"{episode_id}_thumb_varA.jpg"
    out_b = THUMBNAIL_DIR / f"{episode_id}_thumb_varB.jpg"
    final_out = THUMBNAIL_DIR / f"{episode_id}_thumb.jpg"

    selected_images = _select_best_car_images(car_image_path, car_image_paths, max_count=3)
    history = _load_thumb_history()
    copy = _generate_thumbnail_copy(
        brand=brand,
        model=model,
        format_id=format_id,
        format_name=format_name,
        hook_style_id=hook_style_id,
        facts=facts,
        env=env,
        history=history,
    )

    seed = int(hashlib.md5(f"{episode_id}_{copy['subject']}".encode("utf-8")).hexdigest()[:8], 16)
    (arch_a, pal_a, font_a), (arch_b, pal_b, font_b) = _choose_two_variants(
        format_id=format_id,
        images=selected_images,
        history=history,
        seed=seed,
    )

    img_a = ARCHETYPE_RENDERERS[arch_a](selected_images, copy, pal_a, font_a, seed)
    img_b = ARCHETYPE_RENDERERS[arch_b](selected_images, copy, pal_b, font_b, seed + 1)

    img_a.save(out_a, "JPEG", quality=95)
    img_b.save(out_b, "JPEG", quality=95)

    score_a = _score_thumbnail_quality(img_a)
    score_b = _score_thumbnail_quality(img_b)

    if score_b > score_a:
        chosen_variant, chosen_arch, chosen_pal = out_b, arch_b, pal_b["id"]
        print(
            f"  [Thumbnail] Variant B ({arch_b}/{pal_b['id']}) chosen over A ({arch_a}/{pal_a['id']}) "
            f"[Score: {score_b:.1f} vs {score_a:.1f}] | Hook: '{copy['eyebrow']} / {copy['hook']}'"
        )
    else:
        chosen_variant, chosen_arch, chosen_pal = out_a, arch_a, pal_a["id"]
        print(
            f"  [Thumbnail] Variant A ({arch_a}/{pal_a['id']}) chosen over B ({arch_b}/{pal_b['id']}) "
            f"[Score: {score_a:.1f} vs {score_b:.1f}] | Hook: '{copy['eyebrow']} / {copy['hook']}'"
        )

    shutil.copyfile(chosen_variant, final_out)
    _save_thumb_history({
        "episode_id": episode_id,
        "subject": copy["subject"],
        "archetype": chosen_arch,
        "palette": chosen_pal,
        "eyebrow": copy["eyebrow"],
        "hook": copy["hook"],
    })
    return final_out
