"""Writes compose.yaml of the test copy from the one of the real website.

So the copy is always the same as the real one, apart from what is listed here. Run it after each
change of infra/server/compose.yaml, from the project folder: python infra/copy/make.py
A test compares the result, and every line below must fit, so nothing can be forgotten.
"""

import re
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "server" / "compose.yaml"
RESULT = Path(__file__).with_name("compose.yaml")
FINISHED = "ghcr.io/ayuubabdi000/store-builder"

HEAD = """# The test copy of Store Builder. Written by make.py from ../server/compose.yaml, so do not change
# it here. The steps are in infra/server/README.md, under "The test copy".
# It has names, networks, passwords, and a database of its own, and nothing of the real website.
name: store-copy
"""

# (what is there, what the copy has, how often it is there)
CHANGES = (
    # Finished programs, the same ones that the real website gets afterwards.
    (
        "image: store-builder-api:server\n  build: &build\n    context: ../..\n"
        "    dockerfile: infra/server/api.Dockerfile\n",
        f"image: {FINISHED}-api:${{VERSION:?}}\n",
        1,
    ),
    (
        "image: store-builder-runner:server\n    build: { <<: *build, target: runner }\n",
        f"image: {FINISHED}-runner:${{VERSION:?}}\n",
        1,
    ),
    (
        "image: store-builder-sandbox:server\n"
        "    build: { context: ../.., dockerfile: sandbox/Dockerfile }\n",
        f"image: {FINISHED}-sandbox:${{VERSION:?}}\n",
        1,
    ),
    (
        "SANDBOX_IMAGE: store-builder-sandbox:server",
        f"SANDBOX_IMAGE: {FINISHED}-sandbox:${{VERSION:?}}",
        1,
    ),
    ("build: { context: ., ", "build: { context: ../server, ", 2),
    # Nothing real: no AI, no marketplace, no pictures, no emails, and no key for any of them.
    (
        "  APP_ENV: production\n",
        '  APP_ENV: production\n  TEST_COPY: "on"\n  MAIL_FOLDER: /tmp/letters\n',
        1,
    ),
    ("${CODING_MODEL_PROVIDER:-compatible}", "stand_in", 1),
    ("MARKETPLACE_PROVIDER: apish", "MARKETPLACE_PROVIDER: fake", 1),
    ("${IMAGE_MODEL_PROVIDER:-off}", "stand_in", 1),
    ("${SEEING_MODEL_PROVIDER:-off}", "stand_in", 1),
    ("${DEPLOYMENT_PROVIDER:-off}", "server", 1),
    ("${MAIL_PROVIDER:-off}", "pretend", 1),
    ("${OWN_ADDRESSES:-off}", "off", 1),
    (
        "  PAYMENT_PROVIDER: ${PAYMENT_PROVIDER:-off}\n"
        "  CHAINPAYMENTS_ENVIRONMENT: ${CHAINPAYMENTS_ENVIRONMENT:-live}\n"
        "  CHAINPAYMENTS_API_KEY: ${CHAINPAYMENTS_API_KEY:-}\n"
        "  CHAINPAYMENTS_COINS: ${CHAINPAYMENTS_COINS:-tron/usdt,polygon/usdc}\n",
        "  PAYMENT_PROVIDER: pretend\n",
        1,
    ),
    ("      CHAINPAYMENTS_WEBHOOK_SECRET: ${CHAINPAYMENTS_WEBHOOK_SECRET:-}\n", "", 1),
    (" || Path(`/hooks/chainpayments`) || Path(`/hooks/lettr`)", "", 1),
    # It can never reach the account in which servers are bought.
    ("HOSTING_PROVIDER: ${HOSTING_PROVIDER:-off}", 'HOSTING_PROVIDER: "off"', 1),
    (
        "      # What a new server gets, and the key that can buy one. No other program has this key.\n"
        "      HOSTING_ADDRESS: ${HOSTING_ADDRESS:-}\n"
        "      HOSTING_VERSION: ${HOSTING_VERSION:-${VERSION:-}}\n"
        "      HOSTINGER_TOKEN: ${HOSTINGER_TOKEN:-}\n",
        "",
        1,
    ),
    ("${OWN_ADDRESSES_RULE:-^switched-off$$}", "^switched-off$$", 2),
    # Small, because it runs beside the real website.
    ('MOST_SHOPS: "6"', 'MOST_SHOPS: "1"', 2),
    ('MOST_SANDBOXES: "4"', 'MOST_SANDBOXES: "2"', 1),
    ('WORKER_CONCURRENCY: "${WORKER_CONCURRENCY:-2}"', 'WORKER_CONCURRENCY: "1"', 1),
    # The website says on every page that it is the copy.
    (
        "      API_URL: http://store-builder-api:8000\n",
        '      TEST_COPY: "on"\n      API_URL: http://store-builder-api:8000\n',
        1,
    ),
    (
        "      PREVIEW_DOMAIN: preview.${DOMAIN}\n",
        "      PREVIEW_DOMAIN: preview.${DOMAIN}\n      PREVIEWS: store-builder-previews\n"
        "      SHOPS: store-builder-shops\n",
        1,
    ),
    # It has no backups, so nothing looks for them either.
    ("      BACKUP_SIGN: /signs/backup\n    volumes: [signs:/signs:ro]\n", "", 1),
    ("  backups:\n  signs: # when the last good backup was made\n", "", 1),
)


def _without(text: str, pattern: str, new: str = "") -> str:
    changed, times = re.subn(pattern, lambda _: new, text, flags=re.DOTALL | re.MULTILINE)
    if times != 1:
        raise SystemExit(f"make.py does not fit any more: {pattern}")
    return changed


def make(text: str) -> str:
    for old, new, times in CHANGES:
        if text.count(old) != times:
            raise SystemExit(f"make.py does not fit any more: {old.strip()[:80]}")
        text = text.replace(old, new)
    text = _without(text, r"\A.*?^name: store-builder-server\n", HEAD)
    text = _without(text, r"^  store-builder-backup:\n.*?(?=^networks:)")
    text = _without(
        text,
        r"^    image: store-builder-workspace:server\n    build:\n.*?(?=^    environment:)",
        f"    image: {FINISHED}-workspace:${{VERSION:?}}\n",
    )
    # The keys of the services that the copy does not use.
    text = re.sub(r"^      (CODING_MODEL|IMAGE_MODEL|MARKETPLACE|MAIL|LETTR)_\w+: \$.*\n", "", text, flags=re.M)
    # Other names, so that both can run on one server. The web server knows its rules by name, and a
    # program is found by its name, so none may be there twice.
    kept = text.replace(FINISHED, "FINISHED")
    kept = kept.replace("store-builder-", "store-copy-")
    kept = re.sub(r"\bsb-(?=[a-z])", "sc-", kept)
    return kept.replace("FINISHED", FINISHED)


def main() -> None:
    RESULT.write_text(make(SERVER.read_text("utf-8")), "utf-8", newline="\n")
    print(f"Written: {RESULT.name}")


if __name__ == "__main__":
    main()
