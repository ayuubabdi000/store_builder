"""Starts both services, prints the settings to copy, and runs until you stop it."""

import hashlib
import os
import re
import secrets
import subprocess
import time
import urllib.request

STOP_AFTER_QUIET = 45 * 60  # seconds without a request, so that GPU hours are not wasted
STOP_AFTER = 4 * 60 * 60
TUNNEL = (
    "https://github.com/cloudflare/cloudflared/releases/download/2026.12.2/cloudflared-linux-amd64"
)
TUNNEL_SHA256 = "758796d8fdea3c095a6899865e50a7a80b99d12d63a6e0e881ac14dcb1da51c2"


def get_tunnel_program(path="/tmp/cloudflared"):
    with urllib.request.urlopen(TUNNEL, timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != TUNNEL_SHA256:
        raise SystemExit("The tunnel program is not the expected file, so it was not started.")
    with open(path, "wb") as file:
        file.write(data)
    os.chmod(path, 0o700)
    return path


def find_address(log):
    found = re.search(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com", log)
    return found.group(0) if found else None


def open_tunnel(program, service):
    """An encrypted public address for one service. It ends together with this notebook."""
    log = f"/tmp/{service.name}-tunnel.log"
    with open(log, "w") as out:
        command = [
            program,
            "tunnel",
            "--no-autoupdate",
            "--url",
            f"http://127.0.0.1:{service.port}",
        ]
        process = subprocess.Popen(command, stdout=out, stderr=out)
    for _ in range(60):
        time.sleep(1)
        with open(log) as file:
            address = find_address(file.read())
        if address:
            return process, address
    process.terminate()
    raise SystemExit("No public address was given. Wait a few minutes, then run this cell again.")


def works(address):
    for _ in range(20):
        time.sleep(3)
        try:
            with urllib.request.urlopen(address + "/health", timeout=10) as response:
                if response.read() == b"ok":
                    return True
        except OSError:
            pass
    return False


def settings(text, text_address, images, images_address):
    return "\n".join(
        [
            "CODING_MODEL_PROVIDER=kaggle",
            f"CODING_MODEL_URL={text_address}",
            f"CODING_MODEL_TOKEN={text.token}",
            "IMAGE_MODEL_PROVIDER=kaggle",
            f"IMAGE_MODEL_URL={images_address}",
            f"IMAGE_MODEL_TOKEN={images.token}",
        ]
    )


def run():
    services, tunnels = [], []
    try:
        services.append(Service("text", 8001, secrets.token_urlsafe(32), {"/generate": generate}))
        services.append(
            Service("pictures", 8002, secrets.token_urlsafe(32), {"/create": create, "/edit": edit})
        )
        program, addresses = get_tunnel_program(), []
        for service in services:
            process, address = open_tunnel(program, service)
            tunnels.append(process)
            addresses.append(address)
        for service, address in zip(services, addresses):
            if not works(address):
                print(f"Note: the {service.name} address does not answer yet. Try it in a minute.")
        text, images = services
        line = "=" * 30
        print(f"\n{line} COPY INTO .env {line}")
        print(settings(text, addresses[0], images, addresses[1]))
        print(f"{line}==== END ====={line}\n")
        print("Keep this page open. To stop, press the Stop button of this cell.")
        started = time.time()
        while True:
            time.sleep(5)
            now = time.time()
            if any(process.poll() is not None for process in tunnels):
                print("A connection closed. Run this cell again and copy the new settings.")
                break
            if now - max(started, *(s.last_used for s in services)) > STOP_AFTER_QUIET:
                print("Stopped, because nothing was asked for 45 minutes.")
                break
            if now - started > STOP_AFTER:
                print("Stopped after 4 hours.")
                break
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        for process in tunnels:
            process.terminate()
        for service in services:
            service.stop()
    print("The addresses and tokens above no longer work. Turn off the session to save GPU hours.")


if __name__ == "__main__":
    run()
