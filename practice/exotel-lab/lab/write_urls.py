"""Write private provider endpoint URLs to a local ignored file, never stdout."""
from pathlib import Path
import re
from urllib.parse import urlsplit

from dotenv import dotenv_values


def main():
    root = Path(__file__).resolve().parents[1]
    values = dotenv_values(root / ".env.lab")
    parsed = urlsplit(values.get("LAB_PUBLIC_BASE_URL") or "")
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")):
        raise SystemExit("Set LAB_PUBLIC_BASE_URL to the lab's public HTTPS origin")
    token, bridge_id = values.get("LAB_TOKEN", ""), values.get("LAB_BRIDGE_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token or ""):
        raise SystemExit("LAB_TOKEN is invalid")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", bridge_id or ""):
        raise SystemExit("LAB_BRIDGE_ID is invalid")
    base = "wss://" + parsed.netloc
    target = root / ".lab-private" / "urls.txt"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        "Private lab URLs. Do not publish or paste into chat.\n\n"
        f"Single-call echo:\n{base}/lab/echo/{token}\n\n"
        f"Bridge A (incoming Voicebot):\n{base}/lab/bridge/{token}/{bridge_id}/A\n\n"
        f"Bridge B (outbound API StreamUrl):\n{base}/lab/bridge/{token}/{bridge_id}/B\n",
        encoding="utf-8",
    )
    print("Wrote private endpoints to .lab-private/urls.txt; no provider setting changed")


if __name__ == "__main__":
    main()
