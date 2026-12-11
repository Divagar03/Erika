"""YouTube Data API v3 publisher for long-form episodes.
Handles resumable video upload, custom thumbnail upload, SRT captions upload,
timestamped description chapters, Creative Commons attribution, and pinned comments.
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any
import requests


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _sanitize_text(text: str) -> str:
    """Strip characters/patterns that cause YouTube 400 'invalid metadata' rejections.

    YouTube Data API rejects descriptions/titles containing:
    - Raw <> angle brackets (or unescaped &lt;/&gt; HTML entities)
    - Non-printable ASCII control characters
    - LLM special tokens like <|...|>
    """
    if not text:
        return ""
    # Remove LLM special tokens first
    text = re.sub(r"<\|.*?\|>", "", text)
    # Decode HTML entities (e.g. &amp;, &lt;) before stripping angle brackets
    text = html.unescape(text)
    # Strip angle brackets (strictly forbidden by YouTube metadata validator)
    text = text.replace("<", "").replace(">", "")
    # Strip invalid ASCII control characters
    text = _CONTROL_CHARS_RE.sub("", text)
    return text.strip()


def _clean_single_line(text: str, max_len: int = 80) -> str:
    """Normalize metadata fields (author, license, chapter title) to a single clean line."""
    cleaned = _sanitize_text(text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if max_len > 3 and len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def _enforce_youtube_desc_limit(text: str, max_chars: int = 4900) -> str:
    """Guarantee description fits well under YouTube's 5,000-char (and 5,000-byte) limit."""
    text = _sanitize_text(text)
    if len(text) > max_chars:
        text = text[:max_chars].rstrip()
    while len(text.encode("utf-8")) > max_chars and text:
        text = text[:-1].rstrip()
    return text


def _clean_source_for_description(source: str) -> str:
    """Convert a raw URL/path attribution source into a concise, human-readable label.

    Raw Wikimedia thumbnail URLs are 200-350+ chars long with utm_ tracking params;
    12 attributions of raw URLs + verbose artist metadata can push descriptions past
    YouTube's 5,000-char limit and trigger HTTP 400 'invalid video description'.
    """
    if not source:
        return "Wikimedia Commons"
    # Already a plain label (no protocol)
    if not source.startswith("http"):
        # e.g. 'in_house_fleet' → 'Zenith Motors In-House'
        if "in_house" in source:
            return "Zenith Motors (In-House)"
        return source
    # Wikimedia / Wikipedia
    if "wikimedia.org" in source or "wikipedia.org" in source:
        return "Wikimedia Commons"
    # Pexels / Pixabay / other known sources
    if "pexels.com" in source:
        return "Pexels"
    if "pixabay.com" in source:
        return "Pixabay"
    # Generic: strip protocol and query string, show domain
    domain = re.sub(r"^https?://", "", source).split("/")[0].split("?")[0]
    return domain


def _format_timestamp(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def get_youtube_access_token(env: dict) -> tuple[str | None, str]:
    """Refresh Google OAuth2 access token using client secrets and refresh token."""
    client_id = env.get("yt_client_id") or os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = env.get("yt_client_secret") or os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = env.get("yt_refresh_token") or os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()

    if not (client_id and client_secret and refresh_token):
        return None, "YouTube credentials not found in env"

    try:
        res = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=25,
        )
        if res.status_code == 200:
            return res.json().get("access_token"), ""
        return None, f"token_refresh_failed_{res.status_code}_{res.text[:120]}"
    except Exception as exc:
        return None, f"token_refresh_exception_{exc}"


def _format_subject(brand: str, model: str) -> str:
    b = re.sub(r"\s+", " ", (brand or "").strip())
    m = re.sub(r"\((?:all generations|1964 to present|all variants)\)", "", model or "", flags=re.IGNORECASE)
    m = re.sub(r"\s+", " ", m).strip()
    if not b:
        return m or "Automotive Icon"
    if not m:
        return b
    if m.lower() == b.lower() or m.lower().startswith(b.lower() + " ") or m.lower().startswith(b.lower() + "-"):
        return m
    return f"{b} {m}".strip()


def build_episode_title(brand: str, model: str, format_name: str = "") -> str:
    """Build a varied, non-duplicated YouTube title under 70 chars matched to the episode format."""
    subject = _format_subject(brand, model)
    fmt = (format_name or "").lower()
    if "myth" in fmt:
        options = [
            f"{subject}: Separating Fact From Automotive Lore",
            f"{subject}: The Engineering Myths & Reality",
        ]
    elif "what happened" in fmt:
        options = [
            f"What Really Happened to the {subject}?",
            f"The Untold Story Behind the {subject}",
        ]
    elif "buyer" in fmt or "ownership" in fmt:
        options = [
            f"Owning the {subject}: Real Costs & Engineering Risks",
            f"{subject} Ownership: Worth It or Warning Sign?",
        ]
    elif "brand history" in fmt or "evolution" in fmt:
        options = [
            f"How the {subject} Changed Automotive History",
            f"The Evolution and Legacy of the {subject}",
        ]
    elif "engineering" in fmt:
        options = [
            f"Inside the {subject}: Radical Engineering Explained",
            f"How {subject} Pushed Mechanical Limits",
        ]
    elif "top 10" in fmt or "countdown" in fmt:
        options = [
            f"{subject}: Why It Stands Above the Rest",
            f"{subject}: Benchmark Moments & Engineering Breakdown",
        ]
    elif "comparison" in fmt:
        options = [
            f"{subject} vs Its Fiercest Rivals: Telemetry Duel",
            f"{subject}: How It Compares On Track & Road",
        ]
    else:
        options = [
            f"{subject}: Full Engineering & Telemetry Breakdown",
            f"{subject}: The Design Story Beneath the Bodywork",
        ]

    for cand in options:
        cleaned = _clean_single_line(cand, max_len=100)
        if len(cleaned) <= 70:
            return cleaned
    return _clean_single_line(f"{subject}: Engineering Breakdown", max_len=70)


def build_description_with_chapters(
    brand: str,
    model: str,
    summary: str,
    chapter_timings: list[dict[str, Any]],
    attributions: list[dict[str, str]]
) -> str:
    """Build full YouTube description with timestamp chapters and CC attributions, strictly <= 4,900 chars."""
    subject = _format_subject(brand, model)
    header_lines = [
        f"An in-depth documentary exploring the engineering, telemetry, and hidden history of the {subject}.",
        "",
        "CHAPTER TIMESTAMPS:",
    ]
    for ch in chapter_timings:
        ts_str = _format_timestamp(ch["start_seconds"])
        ch_title = _clean_single_line(str(ch.get("title", "")), max_len=95)
        if ch_title:
            header_lines.append(f"{ts_str} - {ch_title}")

    attr_header = [
        "",
        "---",
        "AUTOMOTIVE ARCHIVES & ATTRIBUTIONS:",
        "Visuals and documentation referenced under Creative Commons and public domain:",
    ]
    attr_lines: list[str] = []
    seen_attr = set()
    for att in attributions[:12]:
        author = _clean_single_line(str(att.get("author", "Contributor")), max_len=80) or "Contributor"
        license_type = _clean_single_line(str(att.get("license", "CC-BY-SA")), max_len=40) or "CC-BY-SA"
        raw_source = str(att.get("source", "Wikimedia Commons"))
        source_label = _clean_single_line(_clean_source_for_description(raw_source), max_len=60)
        key = (author, license_type, source_label)
        if key in seen_attr:
            continue
        seen_attr.add(key)
        attr_lines.append(f"• {author} ({license_type}) via {source_label}")

    brand_tag = re.sub(r"[^a-zA-Z0-9]", "", brand) or "Supercars"
    model_tag = re.sub(r"[^a-zA-Z0-9]", "", model) or "Automotive"
    footer_lines = [
        "",
        "DISCLOSURE: This documentary utilizes factual historical archives and AI-assisted production tools (synthetic narration and telemetric graphics) in compliance with YouTube Community Guidelines.",
        "",
        f"#{brand_tag} #{model_tag} #Supercars #Documentary #EngineeringExplained #ZenithMotors",
    ]

    # Trim attribution lines first if ever needed so total length stays strictly under YouTube's 5,000-char limit
    while True:
        candidate = "\n".join(header_lines + attr_header + attr_lines + footer_lines)
        sanitized = _sanitize_text(candidate)
        if len(sanitized) <= 4900 and len(sanitized.encode("utf-8")) <= 4900:
            return sanitized
        if attr_lines:
            attr_lines.pop()
        else:
            return _enforce_youtube_desc_limit(sanitized, max_chars=4900)


def _clean_tags(raw_tags: list[str], max_total_chars: int = 400) -> list[str]:
    """Sanitize and enforce YouTube's 500-char combined tag limit (accounting for multi-word quotes)."""
    cleaned: list[str] = []
    seen = set()
    total = 0
    for tag in raw_tags:
        t = _clean_single_line(tag, max_len=60).replace(",", "")
        if not t or t.lower() in seen:
            continue
        # Multi-word tags count as quoted ("tag") toward YouTube's 500-char budget
        quoted_overhead = 2 if " " in t else 0
        added = len(t) + quoted_overhead + (1 if cleaned else 0)
        if total + added > max_total_chars:
            break
        cleaned.append(t)
        seen.add(t.lower())
        total += added
    return cleaned


def upload_longform_video(
    video_path: Path,
    thumbnail_path: Path,
    srt_path: Path,
    brand: str,
    model: str,
    format_name: str,
    chapter_timings: list[dict[str, Any]],
    attributions: list[dict[str, str]],
    env: dict,
    is_dry_run: bool = False
) -> tuple[str | None, str]:
    """Publish long-form documentary episode to YouTube with chapters, thumbnail, and captions."""
    title = build_episode_title(brand, model, format_name)

    description = build_description_with_chapters(brand, model, "", chapter_timings, attributions)
    subject = _format_subject(brand, model)
    tags = _clean_tags([brand, model, subject, "Supercar", "Hypercar", "Engineering", "Documentary", "Automotive", "Review"])

    if is_dry_run:
        print(f"  [Uploader] [DRY RUN] Would upload {video_path.name} ('{title}', desc={len(description)} chars, tags={len(tags)}).")
        return "DRY_RUN_YT_ID_12345", ""

    token, err = get_youtube_access_token(env)
    if not token:
        return None, f"Auth failed: {err}"

    snippet = {
        "title": title,
        "description": description,
        "tags": tags,
        "categoryId": "2",  # Autos & Vehicles
    }
    status = {
        "privacyStatus": "public",
        "selfDeclaredMadeForKids": False,
    }

    file_size = video_path.stat().st_size
    print(f"  [Uploader] Uploading '{title}' ({file_size // (1024 * 1024)} MB, desc={len(description)} chars)...")

    # Step 1: Resumable upload initialization
    init_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": "video/mp4",
        "X-Upload-Content-Length": str(file_size),
    }
    init_res = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers=init_headers,
        json={"snippet": snippet, "status": status},
        timeout=30,
    )
    if init_res.status_code not in (200, 201):
        return None, f"init_upload_failed_{init_res.status_code}_{init_res.text[:500]}"

    upload_url = init_res.headers.get("Location")
    if not upload_url:
        return None, "missing_upload_location_header"

    # Step 2: Upload binary stream
    with open(video_path, "rb") as f:
        up_res = requests.put(
            upload_url,
            data=f,
            headers={"Content-Type": "video/mp4"},
            timeout=600,
        )

    if up_res.status_code not in (200, 201):
        return None, f"binary_upload_failed_{up_res.status_code}_{up_res.text[:150]}"

    video_id = up_res.json().get("id")
    print(f"  [Uploader] ✓ Successfully published video! ID: {video_id} (https://youtube.com/watch?v={video_id})")

    # Step 3: Upload Custom Thumbnail
    if thumbnail_path and thumbnail_path.exists():
        try:
            print("  [Uploader] Uploading custom high-contrast thumbnail...")
            with open(thumbnail_path, "rb") as tf:
                thumb_res = requests.post(
                    f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
                    data=tf,
                    timeout=30,
                )
            if not thumb_res.ok:
                print(f"  [Uploader] Warning thumbnail upload HTTP {thumb_res.status_code}: {thumb_res.text[:200]}")
        except Exception as e:
            print(f"  [Uploader] Notice thumbnail upload: {e}")

    # Step 4: Upload SRT Captions
    if srt_path and srt_path.exists():
        try:
            print("  [Uploader] Attaching timed SRT subtitles...")
            caption_snippet = {
                "snippet": {
                    "videoId": video_id,
                    "language": "en",
                    "name": "English (Original)",
                    "isDraft": False
                }
            }
            with open(srt_path, "rb") as sf:
                requests.post(
                    f"https://www.googleapis.com/upload/youtube/v3/captions?part=snippet",
                    headers={"Authorization": f"Bearer {token}"},
                    files={
                        "snippet": (None, json.dumps(caption_snippet), "application/json"),
                        "media": ("captions.srt", sf, "text/plain")
                    },
                    timeout=30,
                )
        except Exception as e:
            print(f"  [Uploader] Notice captions upload: {e}")

    # Step 5: Pin initial comment
    try:
        pinned_comment_text = f"Which aspect of the {subject} surprised you most? Drop your perspective below! Full documentary playlist linked in bio."
        requests.post(
            "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {
                        "snippet": {
                            "textOriginal": pinned_comment_text
                        }
                    }
                }
            },
            timeout=20,
        )
    except Exception as e:
        print(f"  [Uploader] Notice pinning comment: {e}")

    return video_id, ""
