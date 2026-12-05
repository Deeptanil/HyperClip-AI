"""
Helper tool to generate YOUTUBE_REFRESH_TOKEN.
Opens authorization flow and automatically saves YOUTUBE_REFRESH_TOKEN into .env.
"""

import os
import sys
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def update_env_file(refresh_token):
    env_path = os.path.abspath(".env")
    if not os.path.exists(env_path):
        with open(env_path, "w") as f:
            f.write(f"YOUTUBE_REFRESH_TOKEN={refresh_token}\n")
        return

    with open(env_path, "r") as f:
        lines = f.readlines()

    updated = False
    new_lines = []
    for line in lines:
        if line.startswith("YOUTUBE_REFRESH_TOKEN="):
            new_lines.append(f"YOUTUBE_REFRESH_TOKEN={refresh_token}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"YOUTUBE_REFRESH_TOKEN={refresh_token}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)
    print(f"[+] Successfully saved YOUTUBE_REFRESH_TOKEN to {env_path}", flush=True)

def main():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    default_secrets = os.path.join(repo_root, "client_secrets.json")
    secrets_file = sys.argv[1] if len(sys.argv) > 1 else (
        "client_secrets.json" if os.path.exists("client_secrets.json") else default_secrets
    )

    if os.path.exists(secrets_file):
        flow = InstalledAppFlow.from_client_secrets_file(secrets_file, SCOPES)
    else:
        try:
            from dotenv import load_dotenv
            load_dotenv(os.path.join(repo_root, ".env"))
        except ImportError:
            pass
        cid = os.getenv("YOUTUBE_CLIENT_ID")
        csec = os.getenv("YOUTUBE_CLIENT_SECRET")
        if not (cid and csec):
            print(f"[-] Error: {secrets_file} not found and YOUTUBE_CLIENT_ID/SECRET not in .env.", flush=True)
            sys.exit(1)
        client_config = {
            "installed": {
                "client_id": cid,
                "client_secret": csec,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        }
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)

    print("[*] Starting local OAuth server...", flush=True)
    
    # access_type='offline' and prompt='consent' forces Google to issue a refresh_token
    creds = flow.run_local_server(
        port=0,
        open_browser=True,
        access_type="offline",
        prompt="consent"
    )

    print("\n" + "=" * 60, flush=True)
    print("SUCCESSFULLY AUTHORIZED!", flush=True)
    print(f"REFRESH_TOKEN: {creds.refresh_token}", flush=True)
    print("=" * 60 + "\n", flush=True)

    if creds.refresh_token:
        update_env_file(creds.refresh_token)
        try:
            import shutil, subprocess
            if shutil.which("gh"):
                res = subprocess.run(
                    ["gh", "secret", "set", "YOUTUBE_REFRESH_TOKEN", "--body", creds.refresh_token],
                    capture_output=True, text=True
                )
                if res.returncode == 0:
                    print("[+] Automatically updated YOUTUBE_REFRESH_TOKEN in GitHub Actions Secrets!", flush=True)
        except Exception as e:
            print(f"[!] Could not auto-update GitHub Secret ({e}). Update YOUTUBE_REFRESH_TOKEN manually in GitHub Secrets.", flush=True)

if __name__ == "__main__":
    main()
