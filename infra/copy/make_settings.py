"""Writes the settings of the test copy to .env.copy, for pasting into Dokploy.

Run it from the project folder, once, with the address of the copy and your email:
python infra/copy/make_settings.py copy.store.garaadcommerce.tech you@example.com
All passwords are new. It reads nothing from your own .env and nothing of the real website, so the
copy can never reach real data. Nothing is shown on the screen, and Git ignores the file.
"""

import base64
import re
import secrets
import sys
from pathlib import Path

RESULT = Path(__file__).resolve().parents[2] / ".env.copy"
PASSWORDS = (
    "MONGO_ROOT_PASSWORD",
    "MONGO_APP_PASSWORD",
    "MONGO_MIGRATE_PASSWORD",
    "MONGO_BACKUP_PASSWORD",
    "PREVIEW_SIGNING_SECRET",
    "ACCOUNT_SECRET",
)


def settings(domain: str, email: str) -> dict[str, str]:
    values = {"VERSION": "", "DOMAIN": domain, "SHOPS_DOMAIN": f"shops.{domain}"}
    values |= {name: secrets.token_hex(32) for name in PASSWORDS}
    values["ALLOWED_EMAILS"] = values["OPERATOR_ACCOUNT"] = email
    values["OPERATOR_SECRET"] = base64.b32encode(secrets.token_bytes(20)).decode()
    return values


def main() -> None:
    domain, email = (*sys.argv[1:], "", "")[:2]
    if not re.fullmatch(r"copy(\.[a-z0-9-]+){2,}", domain) or not re.fullmatch(r"[^\s,@]+@\S+", email):
        raise SystemExit("make_settings.py copy.store.example.com you@example.com")
    if RESULT.exists():
        # The database keeps its first passwords, so new ones would lock it.
        raise SystemExit(".env.copy exists already. New passwords would not fit the database.")
    lines = [f"{name}={value}" for name, value in settings(domain, email).items()]
    RESULT.write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    print(f"Written: {RESULT.name}. Fill in VERSION: the number of the version to try.")


if __name__ == "__main__":
    main()
