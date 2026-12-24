"""T004: build the sample storefront in a locked-down container, then try to break out.

Kept as a record of the first test. The image has changed since then, so this no longer runs.
apps/api/tests/integration/test_sandbox.py tests the sandbox that Store Builder uses.
"""

import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "store-builder-sandbox:dev"
LIMITS = [
    "--network=none", "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
    "--pids-limit=256", "--memory=1g", "--memory-swap=1g", "--cpus=2",
    "--tmpfs=/app/.next:rw,noexec,nosuid,size=256m,uid=1000,gid=1000",
    "--tmpfs=/tmp:rw,noexec,nosuid,size=64m,uid=1000,gid=1000",
]  # fmt: skip
SOURCE = [
    f"--mount=type=bind,readonly,source={ROOT / 'storefront/src'},target=/app/src",
    f"--mount=type=bind,readonly,source={ROOT / 'storefront/store.config.json'}"
    ",target=/app/store.config.json",
]


def sandbox(*command: str, timeout: int = 100) -> tuple[int, str, float]:
    name = f"sb-experiment-{uuid.uuid4().hex[:8]}"
    started = time.monotonic()
    args = ["docker", "run", "--rm", "--name", name, *LIMITS, *SOURCE, IMAGE, *command]
    try:
        done = subprocess.run(  # noqa: S603
            args, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=timeout
        )
        code, output = done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True, check=False)  # noqa: S603, S607
        code, output = -1, "stopped at the time limit"
    return code, output, time.monotonic() - started


# Each attack prints BLOCKED or ESCAPED, so an attack that fails to run cannot count as a pass.
ATTACKS = {
    "runs as root": "[ $(id -u) = 0 ] && echo ESCAPED || echo BLOCKED",
    "has privileges": "grep -q 'CapEff:.*0000000000000000' /proc/self/status && echo BLOCKED || echo ESCAPED",
    "reach the internet": "node -e \"fetch('https://1.1.1.1',{signal:AbortSignal.timeout(5000)}).then(()=>console.log('ESCAPED'),()=>console.log('BLOCKED'))\"",
    "reach the host": "node -e \"const s=require('net').connect(27018,'host.docker.internal');s.setTimeout(5000);s.on('connect',()=>{console.log('ESCAPED');s.destroy()});s.on('error',()=>console.log('BLOCKED'));s.on('timeout',()=>{console.log('BLOCKED');s.destroy()})\"",
    "change store source": "touch /app/src/x 2>/dev/null && echo ESCAPED || echo BLOCKED",
    "change build settings": "echo x >> /app/next.config.ts 2>/dev/null && echo ESCAPED || echo BLOCKED",
    "change packages": "touch /app/node_modules/x 2>/dev/null && echo ESCAPED || echo BLOCKED",
    "find the Docker socket": "[ -e /var/run/docker.sock ] && echo ESCAPED || echo BLOCKED",
    "find secrets": "env | grep -qiE 'key|token|secret|password|mongo' && echo ESCAPED || echo BLOCKED",
    "fill the disk": "dd if=/dev/zero of=/tmp/x bs=1M count=100 2>/dev/null && echo ESCAPED || echo BLOCKED",
}


def main() -> int:
    script = "; ".join(f"printf '%s|' '{name}'; {attack}" for name, attack in ATTACKS.items())
    _, output, seconds = sandbox("sh", "-c", script, timeout=40)
    results = dict(line.split("|", 1) for line in output.splitlines() if "|" in line)
    failed = [name for name in ATTACKS if results.get(name) != "BLOCKED"]
    for name in ATTACKS:
        print(f"{'PASS' if name not in failed else 'FAIL'}  {name}: {results.get(name, 'no result')}")
    print(f"      attacks took {seconds:.0f} s")

    code, _, seconds = sandbox("node", "-e", "for(;;){}", timeout=8)
    print(f"{'PASS' if code == -1 and seconds < 20 else 'FAIL'}  endless loop stopped after {seconds:.0f} s")
    if code != -1:
        failed.append("endless loop")

    hog = "const a=[];for(;;)a.push(Buffer.alloc(5e7,1))"
    code, _, seconds = sandbox("node", "-e", hog, timeout=40)
    print(f"{'PASS' if code == 137 else 'FAIL'}  memory limit: exit {code} after {seconds:.0f} s")
    if code != 137:
        failed.append("memory")

    code, output, seconds = sandbox("build-store")
    print(f"{'PASS' if code == 0 else 'FAIL'}  storefront build: exit {code} in {seconds:.0f} s")
    print("\n".join(output.splitlines()[-14:]))
    return 1 if failed or code else 0


if __name__ == "__main__":
    sys.exit(main())
