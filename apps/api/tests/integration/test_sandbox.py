"""Real sandboxes. Build the image first, as the README says (NFR-004, NFR-005, FR-028)."""

import asyncio
import subprocess

import pytest

from store_builder.commerce.versions import Files
from store_builder.sandbox.checks import check_store, passed
from store_builder.sandbox.provider import DockerSandbox, RemoteSandbox, SandboxUnavailable
from store_builder.sandbox.runner import Runner
from store_builder.sandbox.selftest import example_store, try_to_escape

SANDBOXES = DockerSandbox("store-builder-sandbox:dev")


@pytest.fixture
async def files() -> Files:
    return await example_store()


def left_behind() -> str:
    listing = ["docker", "ps", "--all", "--quiet", "--filter", "name=store-builder-check-"]
    return subprocess.run(listing, capture_output=True, text=True, check=True).stdout  # noqa: S603


async def test_a_good_store_passes_and_problems_can_be_read(files: Files) -> None:
    bad_type = {**files, "src/sections/Extra.tsx": b'export const size: number = "big";\n'}
    bad_import = {
        **files,
        "src/sections/About.tsx": files["src/sections/About.tsx"]
        + b'\n// @ts-ignore\nimport "./missing-file";\n',
    }
    good, wrong, broken = await asyncio.gather(
        *(check_store(SANDBOXES, source) for source in (files, bad_type, bad_import))
    )
    assert passed(good), good
    assert [r.name for r in wrong] == ["types"] and not passed(wrong)
    assert wrong[0].problems == [
        "src/sections/Extra.tsx, line 1: Type 'string' is not assignable to type 'number'."
    ]
    assert not passed(broken) and broken[-1].name == "build"
    assert "missing-file" in " ".join(broken[-1].problems), broken
    assert "/app/work" not in " ".join(broken[-1].problems)
    assert not left_behind()


async def test_a_store_cannot_get_out(files: Files) -> None:
    blocked, report = await try_to_escape(SANDBOXES, files)
    assert blocked, report


async def test_a_slow_or_stopped_check_leaves_nothing(files: Files) -> None:
    endless = {**files, "next.config.ts": b"while (true) {}\nexport default {};\n"}
    [slow] = await check_store(SANDBOXES, endless, longest=4)
    assert slow.problems == ["It took longer than 4 seconds."]
    work = asyncio.create_task(check_store(SANDBOXES, endless))
    await asyncio.sleep(2)
    work.cancel()
    with pytest.raises(asyncio.CancelledError):
        await work
    assert not left_behind()


async def test_the_image_must_exist_and_fit(files: Files) -> None:
    with pytest.raises(SandboxUnavailable):
        await check_store(DockerSandbox("store-builder-sandbox:missing"), files)
    with pytest.raises(SandboxUnavailable, match="older"):
        await check_store(SANDBOXES, {**files, "package-lock.json": b"{}"})


async def test_the_runner_builds_and_isolates_for_others(files: Files) -> None:
    """The worker on a server cannot control Docker, and gets the same results without it."""
    server = await asyncio.start_server(Runner(SANDBOXES).serve, "127.0.0.1", 0, limit=32_000_000)
    async with server:
        remote = RemoteSandbox(f"127.0.0.1:{server.sockets[0].getsockname()[1]}")
        good, (blocked, report) = await asyncio.gather(
            check_store(remote, files), try_to_escape(remote, files)
        )
        assert passed(good), good
        assert blocked, report
        # Leaving in the middle removes the sandbox.
        endless = {**files, "next.config.ts": b"while (true) {}\nexport default {};\n"}
        [slow] = await check_store(remote, endless, longest=4)
        assert slow.problems == ["It took longer than 4 seconds."]
        for _ in range(40):
            if not left_behind():
                break
            await asyncio.sleep(0.5)
        assert not left_behind()
