"""Create a separate private lab configuration without printing its contents."""
from pathlib import Path
import secrets


def main():
    root = Path(__file__).resolve().parents[1]
    target = root / ".env.lab"
    content = (root / "lab" / ".env.lab.example").read_text(encoding="utf-8")
    content = content.replace("REPLACE_WITH_RANDOM_URL_SAFE_TOKEN_AT_LEAST_32_CHARACTERS",
                              secrets.token_urlsafe(32))
    content = content.replace("REPLACE_WITH_RANDOM_BRIDGE_ID", secrets.token_hex(12))
    try:
        with target.open("x", encoding="utf-8") as output:
            output.write(content)
    except FileExistsError:
        raise SystemExit("Existing .env.lab retained; no configuration overwritten") from None
    print("Created private .env.lab; outbound calling is disabled")


if __name__ == "__main__":
    main()
