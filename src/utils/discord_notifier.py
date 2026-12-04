"""
HyperClip AI - Discord Webhook Notifier.
Formats crisp, notification-friendly Discord messages (readable on lockscreen/toast via `content`)
paired with clean, scannable color-coded embeds.
"""

import os
import json
from datetime import datetime, timezone, timedelta
import requests

COLOR_SUCCESS = 0x22C55E  # Green
COLOR_WARNING = 0xF59E0B  # Amber
COLOR_ERROR = 0xEF4444    # Red
IST = timezone(timedelta(hours=5, minutes=30))


def _get_webhook_url() -> str:
    return (os.getenv("DISCORD_WEBHOOK_URL") or "").strip()


def _short_clip_name(name: str) -> str:
    base = os.path.splitext(str(name or "clip"))[0]
    if len(base) > 42:
        return base[:39] + "..."
    return base


def _summarize_error(raw: str) -> str:
    s = str(raw or "").strip()
    low = s.lower()
    if "invalid_grant" in low or "expired or revoked" in low:
        return "🔑 YouTube refresh token expired or revoked — update `YOUTUBE_REFRESH_TOKEN`."
    if "oauthexception" in low or "access token" in low or "error validating" in low:
        return "🔑 Meta/Instagram access token invalid or expired — refresh `META_ACCESS_TOKEN`."
    if "challenge" in low or "login_required" in low:
        return "🛡️ Instagram login/challenge required — refresh session data."
    if "timed out" in low or "timeout" in low:
        return "⏱️ Request timed out while uploading or processing."
    if len(s) > 180:
        return s[:177] + "..."
    return s


def send_discord_embed(
    title: str,
    description: str = "",
    color: int = COLOR_SUCCESS,
    fields: list[dict] = None,
    content: str = None,
    footer: str = None,
) -> bool:
    """Posts a notification + embed payload to DISCORD_WEBHOOK_URL. Never raises."""
    url = _get_webhook_url()
    if not url:
        return False

    now_ist = datetime.now(IST).strftime("%d %b, %I:%M %p IST")
    embed = {
        "title": str(title)[:256],
        "color": color,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "footer": {"text": footer or f"HyperClip AI • {now_ist}"},
    }
    if description:
        embed["description"] = str(description)[:2000]
    if fields:
        embed["fields"] = [
            {
                "name": str(f.get("name", ""))[:256],
                "value": str(f.get("value", ""))[:1024],
                "inline": bool(f.get("inline", False)),
            }
            for f in fields[:25]
        ]

    payload = {"username": "HyperClip AI", "embeds": [embed]}
    if content:
        payload["content"] = str(content)[:200]

    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code in (200, 204)
    except Exception as e:
        print(f"[!] Discord webhook send failed: {e}")
        return False


def notify_discord_post(uploads: dict, upload_clip_map: dict = None, clips_used: list = None) -> bool:
    """Sends a clean, fast-to-read Discord notification for published clips."""
    if not _get_webhook_url() or not uploads:
        return False

    clip_map = upload_clip_map or {}
    fields = []
    ok_tags = []
    fail_tags = []

    label_map = {
        "youtube": ("📺 YouTube Shorts", "YT"),
        "instagram_1_regular": ("📸 IG Solvikz", "IG1"),
        "instagram_1_trial": ("🧪 IG Solvikz (Trial)", "IG1 Trial"),
        "instagram_2_regular": ("🎬 IG Loopablez", "IG2"),
        "instagram_2_trial": ("🧪 IG Loopablez (Trial)", "IG2 Trial"),
    }

    for slot, val in uploads.items():
        full_label, short_tag = label_map.get(slot, (slot, slot))
        clip_name = _short_clip_name(
            clip_map.get(slot) or (clips_used[0] if clips_used and len(clips_used) == 1 else "clip")
        )
        val_str = str(val)
        if val_str.lower().startswith("failed"):
            fail_tags.append(f"{short_tag} ❌")
            fields.append({
                "name": f"❌ {full_label} Failed",
                "value": f"{_summarize_error(val_str)}\n`{clip_name}`",
                "inline": False,
            })
        else:
            ok_tags.append(short_tag)
            fields.append({
                "name": full_label,
                "value": f"[Watch Post]({val_str}) • `{clip_name}`",
                "inline": True,
            })

    if fail_tags and ok_tags:
        notif_line = f"⚠️ **Posted:** {', '.join(ok_tags)}  |  **Failed:** {', '.join(fail_tags)}"
        title = "Post Published (Partial Errors)"
        color = COLOR_WARNING
    elif fail_tags:
        notif_line = f"🚨 **Upload Failed:** {', '.join(fail_tags)}"
        title = "Upload Failed"
        color = COLOR_ERROR
    else:
        notif_line = f"🚀 **Posted:** {' + '.join(ok_tags)}"
        title = "New Post Published"
        color = COLOR_SUCCESS

    return send_discord_embed(title=title, color=color, fields=fields, content=notif_line)


def notify_discord_error(component: str, action: str, details=None) -> bool:
    """Sends a clean, scannable red error alert to Discord."""
    if not _get_webhook_url():
        return False

    summary = ""
    fields = []
    if isinstance(details, dict):
        if "uploads" in details and isinstance(details["uploads"], dict):
            for slot, err in details["uploads"].items():
                fields.append({"name": slot, "value": _summarize_error(err), "inline": False})
            first_err = next(iter(details["uploads"].values()), "")
            summary = _summarize_error(first_err)
        else:
            err_msg = details.get("error") or details.get("message") or json.dumps(details)
            summary = _summarize_error(err_msg)
            for k, v in list(details.items())[:5]:
                if k == "traceback":
                    val = f"```\n{str(v)[-500:]}\n```"
                else:
                    val = str(v)[:300]
                fields.append({"name": str(k), "value": val, "inline": k != "traceback"})
    else:
        summary = _summarize_error(details)

    notif_line = f"🚨 **{component} Error:** {summary[:140]}"
    return send_discord_embed(
        title=f"🚨 {component} • {action}",
        description=summary,
        color=COLOR_ERROR,
        fields=fields or None,
        content=notif_line,
    )


def notify_discord_warning(component: str, action: str, details=None) -> bool:
    """Sends a clean amber warning alert to Discord."""
    if not _get_webhook_url():
        return False
    msg = json.dumps(details) if isinstance(details, dict) else str(details or "")
    short_msg = msg[:160] + ("..." if len(msg) > 160 else "")
    notif_line = f"⚠️ **{component}:** {short_msg}"
    return send_discord_embed(
        title=f"⚠️ {component} • {action}",
        description=msg[:1500] if msg else "Warning triggered.",
        color=COLOR_WARNING,
        content=notif_line,
    )
