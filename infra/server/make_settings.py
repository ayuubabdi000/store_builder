"""Writes the server's settings to .env.server, for pasting into Dokploy.

Run it from the project folder, once, with your domain and email:
python infra/server/make_settings.py store.garaadcommerce.tech you@example.com
The email is who may create an account. Put commas between several.
It makes new random passwords, and copies the addresses and keys of the AI and marketplace services
from your own .env. Nothing is shown on the screen, and Git ignores the file. Delete it afterwards.
"""

import base64
import re
import secrets
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
RESULT = PROJECT / ".env.server"
COPIED = (
    "CODING_MODEL_URL",
    "CODING_MODEL_TOKEN",
    "IMAGE_MODEL_URL",
    "IMAGE_MODEL_TOKEN",
    "MARKETPLACE_TOKEN",
)
PASSWORDS = (
    "MONGO_ROOT_PASSWORD",
    "MONGO_APP_PASSWORD",
    "MONGO_MIGRATE_PASSWORD",
    "MONGO_BACKUP_PASSWORD",
    "PREVIEW_SIGNING_SECRET",
)


def read(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text("utf-8-sig").splitlines() if path.is_file() else []:
        name, found, value = line.partition("=")
        if found and not name.lstrip().startswith("#"):
            values[name.strip()] = value.strip().strip("\"'")
    return values


def main() -> None:
    domain, emails = (*sys.argv[1:], "", "")[:2]
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", domain) or "@" not in emails:
        raise SystemExit("Name your domain and email: make_settings.py example.com you@example.com")
    if RESULT.exists():
        # The database keeps its first passwords, so new ones would lock it.
        raise SystemExit(".env.server exists already. New passwords would not fit the database.")
    mine = read(PROJECT / ".env")
    values = {"DOMAIN": domain, "ALLOWED_EMAILS": emails}
    values |= {name: secrets.token_hex(32) for name in PASSWORDS}
    values["OPERATOR_ACCOUNT"] = emails.split(",")[0].strip()
    # For an authenticator app. It shows the codes that open the operator's overview.
    values["OPERATOR_SECRET"] = base64.b32encode(secrets.token_bytes(20)).decode()
    values |= {name: mine.get(name, "") for name in COPIED}
    if mine.get("CODING_MODEL_PROVIDER") == "compatible":
        values["CODING_MODEL_PROVIDER"] = "compatible"
        values["CODING_MODEL_NAME"] = mine.get("CODING_MODEL_NAME", "")
        values["CODING_MODEL_PER_MINUTE"] = mine.get("CODING_MODEL_PER_MINUTE", "0")
    pictures = mine.get("IMAGE_MODEL_URL") and mine.get("IMAGE_MODEL_PROVIDER") != "off"
    values["IMAGE_MODEL_PROVIDER"] = "kaggle" if pictures else "off"
    if mine.get("IMAGE_MODEL_PROVIDER") == "cloudflare":
        values["IMAGE_MODEL_PROVIDER"] = "cloudflare"
        values["IMAGE_MODEL_ACCOUNT"] = mine.get("IMAGE_MODEL_ACCOUNT", "")
        del values["IMAGE_MODEL_URL"]
    values["DEPLOYMENT_PROVIDER"] = "server"
    values["SHOPS_DOMAIN"] = f"shops.{domain}"  # published stores get their addresses below it
    lines = [f"{name}={value}" for name, value in values.items()]
    RESULT.write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(f"Written: {RESULT.name}. It holds secrets, so do not share it.")
    missing = [name for name in values if not re.fullmatch(r"[^\s*]+", values[name])]
    if missing:
        print("Fill these in yourself: " + ", ".join(missing))


if __name__ == "__main__":
    main()
