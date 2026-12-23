"""
Facebook Page Reels Uploader via official Meta Graph API (v21.0).
Uses resumable upload (rupload.facebook.com) so no public video URL is needed.
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()


def _resolve_page_token(page_id: str, account_slot: int, explicit_token: str = None) -> str:
    """Returns a Page Access Token from explicit arg, env, or META_ACCESS_TOKEN fallback."""
    if explicit_token:
        return explicit_token
    env_tok = os.getenv(f"FB_PAGE_TOKEN_{account_slot}" if account_slot > 1 else "FB_PAGE_TOKEN")
    if env_tok:
        return env_tok
    user_tok = os.getenv("META_ACCESS_TOKEN")
    if user_tok and page_id:
        res = requests.get(
            f"https://graph.facebook.com/v21.0/{page_id}",
            params={"fields": "access_token", "access_token": user_tok},
            timeout=15,
        ).json()
        if res.get("access_token"):
            return res["access_token"]
    return ""


def upload_facebook_reel(
    video_path: str,
    description: str,
    account_slot: int = 1,
    page_id: str = None,
    page_token: str = None,
) -> str:
    """
    Uploads a local MP4 as a Facebook Page Reel via Meta Graph API v21.0.
    Returns the Facebook Reel URL.
    """
    pid = page_id or os.getenv(f"FB_PAGE_ID_{account_slot}" if account_slot > 1 else "FB_PAGE_ID")
    token = _resolve_page_token(pid, account_slot, page_token)
    if not pid or not token:
        raise ValueError(f"Missing Facebook Page credentials for slot {account_slot} (FB_PAGE_ID / FB_PAGE_TOKEN).")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    api_ver = "v21.0"
    reels_endpoint = f"https://graph.facebook.com/{api_ver}/{pid}/video_reels"
    file_size = os.path.getsize(video_path)

    print(f"[*] Initializing Facebook Page Reel upload (Slot {account_slot}, Page ID {pid})...")
    start_res = requests.post(
        reels_endpoint,
        data={"upload_phase": "start", "access_token": token},
        timeout=30,
    ).json()
    if "video_id" not in start_res:
        raise RuntimeError(f"Failed to start Facebook Reel upload: {start_res}")

    video_id = start_res["video_id"]
    upload_url = start_res.get("upload_url") or f"https://rupload.facebook.com/video-upload/{api_ver}/{video_id}"

    print(f"[*] Uploading video ({file_size / (1024 * 1024):.2f} MB) to Facebook Ruploader...")
    with open(video_path, "rb") as f:
        up_res = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            data=f,
            timeout=300,
        ).json()

    if not up_res.get("success"):
        raise RuntimeError(f"Facebook Reel binary upload failed: {up_res}")

    print(f"[*] Publishing Facebook Reel ({video_id})...")
    fin_res = requests.post(
        reels_endpoint,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": description,
            "access_token": token,
        },
        timeout=30,
    ).json()

    if not fin_res.get("success"):
        raise RuntimeError(f"Failed to publish Facebook Reel: {fin_res}")

    fb_url = f"https://www.facebook.com/reel/{video_id}"
    print(f"[+] Published Facebook Page Reel (Slot {account_slot}): {fb_url}")
    return fb_url
