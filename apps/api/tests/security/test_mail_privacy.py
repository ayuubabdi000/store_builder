"""Who can delete a store at once, and who cannot (013, FR-1212 to FR-1214, SC-1207)."""

# ruff: noqa: F401, F811 (the fixtures come from other tests)

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.filled import PASSWORD, Owner, new_owner
from tests.integration.test_deleting_now import ask, code, link, owner, post, press, ready, work
from tests.integration.test_helpers import HELPER, key_of
from tests.letters import Mailbox
from tests.shop import API


def test_another_owner_with_the_link(
    app: FastAPI, client: TestClient, owner: Owner, post: Mailbox
) -> None:
    store = ready(owner, "Honey")
    other = new_owner(app, client, "yusuf@example.com")
    theirs = ready(other, "Dates")
    key = link(owner, store, post)
    assert ask(other, store).status_code == press(other, store, key).status_code == 404
    assert code(press(other, theirs, key)) == "not_your_link"
    # The link tells others only a number: not the store's name, and not what is in it.
    seen = other.post(f"{API}/auth/links/look", {"key": key})
    assert "Honey" not in seen.text
    assert other.client.get(f"{store.path}/deletion/now").status_code == 404
    work(owner)
    assert "closed_for" not in owner.record(store) and "closed_for" not in other.record(theirs)
    assert press(owner, store, key).status_code == 202  # it still works for its owner


def test_a_helper(app: FastAPI, client: TestClient, owner: Owner, post: Mailbox) -> None:
    store = ready(owner, "Honey")
    body = {"email": "hibo@example.com", "password": PASSWORD, "orders": True, "products": True}
    key = key_of(owner.post(f"{store.path}/helpers", body))
    helper = TestClient(app, headers=dict(client.headers))
    helper.portal = client.portal
    joined = helper.post(f"{HELPER}/join", json={"key": key, "password": PASSWORD})
    assert joined.status_code == 201, joined.text
    way = f"{store.path}/deletion/now"
    wish = {"name": "Honey", "password": PASSWORD}
    for answer in (
        helper.get(way),
        helper.post(way, json=wish),
        helper.post(f"{way}/confirm", json={"key": link(owner, store, post)}),
    ):
        assert answer.status_code == 403 and code(answer) == "only_owner"


def test_a_thief_with_the_password(owner: Owner, post: Mailbox) -> None:
    """The link goes only to the mailbox, and changing the address closes it for 7 days."""
    store = ready(owner, "Honey")
    asked = ask(owner, store)
    assert asked.status_code == 202 and asked.content in (b"", b"null")  # nothing to use here
    move = {"email": "thief@example.com", "password": PASSWORD}
    owner.post(f"{API}/account/email", move)
    key = post.key("thief@example.com")
    assert owner.post(f"{API}/auth/links", {"key": key}).status_code == 200
    assert code(ask(owner, store)) == "delete_now_closed"
    told = [one["subject"] for one in post.letters("amina@example.com")]
    assert "Your email address was changed" in told and "Delete a store for good?" in told
