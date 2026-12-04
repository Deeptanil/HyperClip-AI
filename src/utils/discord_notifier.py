"""
HyperClip AI - Discord Webhook Notifier.
Sends rich color-coded Discord embeds for:
  - Every successful post (YouTube Shorts, IG Solvikz, IG Loopablez)
  - All errors, token expirations, upload failures, and pipeline crashes
  - Warnings (storage watermarks, fallbacks)
"""

import os
import json
from datetime import datetime, timezone
import requests

COLOR_SUCCESS = 0x22C55E  # Green
COLOR_WARNING = 0xF59E0B  # Amber
COLOR_ERROR = 0xEF4444    # Red


def _get_webhook_url() -> str:
    return (os.getenv("DISCORD_WEBHOOK_URL") or "").strip()


def send_discord_embed(
    title: str,
    description: str = "",
    color: int = COLOR_SUCCESS,
    fields: list[dict] = None,
    footer: str = "HyperClip AI",
) -> bool:
    """Posts an embed payload to DISCORD_WEBHOOK_URL. Never raises."""
    url = _get_webhook_url()
    if not url:
        return False

    embed = {
        "title": str(title)[:256],
        "description": str(description)[:4000],
        "color": color,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {"text": footer},
    }
    if fields:
        embed["fields"] = [
            {
                "name": str(f.get("name", ""))[:256],
                "value": str(f.get("value", ""))[:1024],
                "inline": bool(f.get("inline", False)),
            }
            for f in fields[:25]
        ]

    try:
        resp = requests.post(
            url,
            json={"username": "HyperClip AI", "embeds": [embed]},
            timeout=10,
        )
        return resp.status_code in (200, 204)
    except Exception as e:
        print(f"[!] Discord webhook send failed: {e}")
        return False


def notify_discord_post(uploads: dict, upload_clip_map: dict = None, clips_used: list = None) -> bool:
    """Sends a Discord notification summarizing all posts (and any partial errors) in a publish cycle."""
    if not _get_webhook_url() or not uploads:
        return False

    clip_map = upload_clip_map or {}
    fields = []
    has_failure = False

    label_map = {
        "youtube": "YouTube Shorts",
        "instagram_1_regular": "IG Slot 1 (Solvikz)",
        "instagram_1_trial": "IG Slot 1 (Solvikz Trial)",
        "instagram_2_regular": "IG Slot 2 (Loopablez)",
        "instagram_2_trial": "IG Slot 2 (Loopablez Trial)",
    }

    for slot, val in uploads.items():
        label = label_map.get(slot, slot)
        clip_name = clip_map.get(slot) or (clips_used[0] if clips_used and len(clips_used) == 1 else "clip")
        val_str = str(val)
        if val_str.lower().startswith("failed"):
            has_failure = True
            fields.append({"name": f"❌ {label} Failed", "value": f"`{clip_name}`\n{val_str[:500]}", "inline": False})
        else:
            fields.append({"name": f"✅ {label}", "value": f"{val_str}\nClip: `{clip_name}`", "inline": False})

    title = "⚠️ Post Completed with Partial Errors" if has_failure else "🚀 New Post Published"
    color = COLOR_WARNING if has_failure else COLOR_SUCCESS
    return send_discord_embed(title=title, color=color, fields=fields)


def notify_discord_error(component: str, action: str, details=None) -> bool:
    """Sends a red error alert embed to Discord."""
    if not _get_webhook_url():
        return False
    desc = json.dumps(details, indent=2) if isinstance(details, dict) else str(details or "")
    if len(desc) > 1800:
        desc = desc[:1800] + "..."
    return send_discord_embed(
        title=f"🚨 Error in {component}: {action}",
        description=f"```json\n{desc}\n```" if desc else "No additional details.",
        color=COLOR_ERROR,
    )


def notify_discord_warning(component: str, action: str, details=None) -> bool:
    """Sends an amber warning embed to Discord."""
    if not _get_webhook_url():
        return False
    desc = json.dumps(details, indent=2) if isinstance(details, dict) else str(details or "")
    if len(desc) > 1800:
        desc = desc[:1800] + "..."
    return send_discord_embed(
        title=f"⚠️ Warning in {component}: {action}",
        description=f"```json\n{desc}\n```" if desc else "No additional details.",
        color=COLOR_WARNING,
    )
