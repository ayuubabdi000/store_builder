"""The text that sets up another server (010, FR-914, NFR-902).

It goes to a fresh Ubuntu or Debian, and may run again after it has stopped halfway. The server gets
our two finished programs and its own secret, and nothing else: no key, no password of the database,
and no data of people. Whoever has this text has the secret of that one server, so it is shown to
the operator, and never written down or logged.
"""

import re
from ipaddress import IPv4Address

from store_builder.sandbox.door import SHORTEST

PORT = 8443  # DOOR in sandbox/runner.py, which this program never starts
PROGRAMS = "ghcr.io/ayuubabdi000/store-builder"
VERSION = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
SECRET = re.compile(rf"[0-9a-f]{{{SHORTEST},}}")

# All of it is inside of ( ), so that a shell reads it to the end before it does anything. Otherwise
# a program that is installed could swallow the rest of a pasted text.
TEXT = r"""#!/bin/bash
# Sets up this server for stores of Store Builder. It needs an empty server with Ubuntu or Debian.
# At the end every way in is closed, also SSH, except for Store Builder's own server.
(
set -euo pipefail
umask 077
export DEBIAN_FRONTEND=noninteractive
RUNNER=@PROGRAMS@-runner:@VERSION@
SANDBOX=@PROGRAMS@-sandbox:@VERSION@
get() { apt-get -o DPkg::Lock::Timeout=600 "$@" < /dev/null; }

echo "1 of 5: programs"
[ "$(id -u)" = 0 ] || { echo "Please run this as root."; exit 1; }
get update
get install -y ca-certificates curl gnupg ufw
command -v docker > /dev/null || get install -y docker.io

echo "2 of 5: stronger isolation"
KEY=/usr/share/keyrings/gvisor-archive-keyring.gpg
curl -fsSL --retry 5 https://gvisor.dev/archive.key | gpg --batch --yes --dearmor -o "$KEY"
chmod 644 "$KEY"
FROM=https://storage.googleapis.com/gvisor/releases
LIST=/etc/apt/sources.list.d/gvisor.list
echo "deb [arch=$(dpkg --print-architecture) signed-by=$KEY] $FROM release main" > "$LIST"
chmod 644 "$LIST"
get update
get install -y runsc
runsc install
systemctl enable docker
systemctl restart docker

echo "3 of 5: Store Builder's programs"
docker pull -q "$RUNNER"
docker pull -q "$SANDBOX"
docker run --rm --runtime=runsc --network=none "$SANDBOX" true

echo "4 of 5: start"
SETTINGS=$(mktemp)
trap 'rm -f "$SETTINGS"' EXIT
cat > "$SETTINGS" << 'END_OF_SETTINGS'
RUNNER_SECRET=@SECRET@
SANDBOX_IMAGE=@PROGRAMS@-sandbox:@VERSION@
SANDBOX_RUNTIME=runsc
MOST_SHOPS=@MOST@
END_OF_SETTINGS
docker rm -f store-builder-runner > /dev/null 2>&1 || true
# In the server's own network, because Docker would open a port past the firewall.
docker run -d --name store-builder-runner --restart unless-stopped --network host \
  --cap-drop ALL --security-opt no-new-privileges:true --memory 512m \
  --log-opt max-size=10m --log-opt max-file=3 --env-file "$SETTINGS" \
  -v /var/run/docker.sock:/var/run/docker.sock "$RUNNER" > /dev/null

echo "5 of 5: firewall"
ufw --force reset > /dev/null
ufw default deny incoming
ufw default allow outgoing
ufw allow proto tcp from @MAIN@ to any port @PORT@
ufw --force enable

echo "Done. Store Builder now tests this server by itself."
)
"""


def script_for(*, secret: str, main: IPv4Address, version: str, most: int) -> str:
    """Raises ValueError for anything that a shell could read as something else."""
    if not SECRET.fullmatch(secret):
        raise ValueError("The secret of a server is written in hexadecimal digits.")
    if not VERSION.fullmatch(version):
        raise ValueError("This is no version of our programs.")
    if not 1 <= most <= 50:
        raise ValueError("A server has 1 to 50 places.")
    values = {"PROGRAMS": PROGRAMS, "VERSION": version, "SECRET": secret, "MAIN": str(main)}
    values |= {"MOST": str(most), "PORT": str(PORT)}
    return re.sub(r"@([A-Z]+)@", lambda found: values[found[1]], TEXT)
