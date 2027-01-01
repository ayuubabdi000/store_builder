"""From many photos to products, without any AI (012, User Story 2)."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI

from store_builder.own import drafts as code_under_test
from tests.integration.test_accounts import browser
from tests.integration.test_images import code
from tests.integration.test_own_photos import photo
from tests.integration.test_own_way import Own
from tests.shop import API, Shop


@pytest.fixture
def own(shop: Shop) -> Own:
    made = Own(shop)
    assert made.save().status_code == 200
    assert made.client.post(f"{made.path}/own/photos-allowed").status_code == 204
    return made


def send(own: Own, number: int, photo_id: UUID | None = None, data: bytes | None = None) -> Any:
    address = f"{own.path}/photo-drafts?id={photo_id or uuid4()}&at={number}"
    return own.client.post(address, content=photo(number) if data is None else data)


def post(own: Own, path: str, body: Any = None) -> Any:
    return own.client.post(f"{own.path}/photo-drafts/{path}", json=body)


def drafts(own: Own) -> list[dict]:
    found: list[dict] = own.read("photo-drafts")["drafts"]
    return found


def edit(own: Own, draft: dict, **changes: Any) -> Any:
    fields = ("revision", "name", "description", "category", "price_minor", "options")
    body = {**{name: draft[name] for name in fields}, **changes}
    return own.client.patch(f"{own.path}/photo-drafts/{draft['id']}", json=body)


def test_photos_become_products_with_names_and_prices(own: Own) -> None:
    for number in range(1, 4):
        assert send(own, number).status_code == 201
    found = drafts(own)
    assert [one["missing"] for one in found] == [["name", "price"]] * 3
    refused = post(own, "finish")
    assert code(refused) == "drafts_incomplete" and "3 products" in refused.text
    for number, one in enumerate(found):
        assert edit(own, one, name=f"Dress {number}").status_code == 200
    first = edit(own, drafts(own)[0], price_minor=2500).json()
    assert first["missing"] == []
    after = post(own, "price", {"price_minor": 1200}).json()["drafts"]
    assert [one["price_minor"] for one in after] == [2500, 1200, 1200]  # only the empty ones

    catalog = post(own, "finish").json()
    assert catalog["waiting"] == 3 and not catalog["approved"] and catalog["blocked_by"] == []
    assert [one["name"] for one in catalog["products"]] == ["Dress 0", "Dress 1", "Dress 2"]
    product = catalog["products"][0]
    assert (product["id"], product["image_id"]) == (found[0]["id"], found[0]["photos"][0])
    assert (product["description"], product["category"]) == ("Dress 0", "Products")
    assert drafts(own) == []
    assert post(own, "finish").json()["waiting"] == 3  # a second click changes nothing
    approved = own.client.post(
        f"{own.path}/catalog/approve", json={"version": catalog["version"]}
    ).json()
    assert approved["approved"]
    assert own.read()["next"] == "selling"
    assert not own.shop.records("jobs")


def test_the_order_is_the_one_in_which_they_were_chosen(own: Own) -> None:
    numbers = {at: uuid4() for at in range(1, 7)}
    with ThreadPoolExecutor(2) as two:  # as the page does
        answers = list(two.map(lambda at: send(own, at, numbers[at]), (2, 1, 4, 3, 6, 5)))
    assert {one.status_code for one in answers} == {201}
    assert [one["photos"] for one in drafts(own)] == [[str(numbers[at])] for at in range(1, 7)]


def test_one_bad_photo_and_a_lost_answer(own: Own) -> None:
    assert send(own, 1).status_code == 201
    assert code(send(own, 2, data=b"a list, and no picture")) == "photo_unusable"
    number = uuid4()
    first, again = send(own, 3, number).json(), send(own, 3, number).json()
    assert first == again
    assert code(send(own, 4, data=photo(1))) == "photo_there_already"
    assert len(drafts(own)) == 2


def test_put_together_and_taken_apart(own: Own) -> None:
    for number in range(1, 5):
        send(own, number)
    one, two, three, four = drafts(own)
    edit(own, two, name="Red dress", price_minor=900)
    edit(own, three, name="Another name", description="With long sleeves.")
    joined = post(own, "join", {"drafts": [one["id"], two["id"], three["id"]]}).json()["drafts"]
    assert len(joined) == 2
    whole = joined[0]
    assert whole["photos"] == [*one["photos"], *two["photos"], *three["photos"]]
    assert (whole["name"], whole["price_minor"]) == ("Red dress", 900)  # the first that says it
    assert whole["description"] == "With long sleeves."
    images = own.shop.records("store_images", {"product_id": UUID(whole["id"])})
    assert len(images) == 3

    apart = post(own, f"{whole['id']}/split", {"photo": two["photos"][0]}).json()["drafts"]
    assert [one["photos"] for one in apart] == [
        [*one["photos"], *three["photos"]], two["photos"], four["photos"],
    ]  # fmt: skip
    assert apart[0]["name"] == "Red dress" and apart[1]["name"] == ""
    assert post(own, f"{four['id']}/split", {"photo": four["photos"][0]}).status_code == 404
    for draft in apart:
        for each in draft["photos"]:
            [image] = own.shop.records("store_images", {"_id": UUID(each)})
            assert str(image["product_id"]) == draft["id"]  # no photo is lost or in two


def test_as_many_photos_of_one_as_the_owner_wants(own: Own) -> None:
    for number in range(1, 9):
        send(own, number)
    ids = [one["id"] for one in drafts(own)]
    assert post(own, "join", {"drafts": ids[:7]}).status_code == 200
    assert post(own, "join", {"drafts": [ids[0], ids[0]]}).status_code == 404
    edit(own, drafts(own)[0], name="Bag", price_minor=500)
    edit(own, drafts(own)[1], name="Belt", price_minor=500)
    post(own, "finish")
    bag = next(one for one in own.read("images")["places"] if one["label"] == "Bag")
    assert bag["current"]["alt"] == "Bag" and len(bag["more"]) == 6


def test_sizes_only_if_wanted(own: Own) -> None:
    for number in range(1, 3):
        send(own, number)
    plain, sized = drafts(own)
    edit(own, plain, name="Bag", price_minor=500)
    sizes = [{"name": "Size", "values": ["S", "M"]}, {"name": "Color", "values": ["Red", "Blue"]}]
    assert edit(own, sized, name="Dress", price_minor=900, options=sizes).status_code == 200
    bag, dress = post(own, "finish").json()["products"]
    assert bag["variants"] == [] and not bag["needs_size"]
    assert len(dress["variants"]) == 4 and {v["price_minor"] for v in dress["variants"]} == {900}


@pytest.mark.parametrize(
    "options",
    [
        [{"name": "Size", "values": ["S", "S"]}],
        [{"name": "Size", "values": ["S"]}, {"name": "size", "values": ["M"]}],
        [
            {"name": "Size", "values": list(map(str, range(30)))},
            {"name": "C", "values": ["a", "b"]},
        ],
    ],
)
def test_versions_that_cannot_be_sold(own: Own, options: list) -> None:
    send(own, 1)
    assert edit(own, drafts(own)[0], options=options).status_code == 422


def test_a_newer_change_is_never_written_over(own: Own) -> None:
    send(own, 1)
    [seen] = drafts(own)
    assert edit(own, seen, name="From the phone").status_code == 200
    late = edit(own, seen, name="From the computer")
    assert (late.status_code, code(late)) == (409, "draft_changed")
    [now] = drafts(own)
    assert now["name"] == "From the phone"
    assert edit(own, now).json()["revision"] == now["revision"]  # nothing new, nothing saved
    assert edit(own, now, name="").json()["missing"] == ["name", "price"]


def test_what_is_typed_is_no_suggestion_any_more(own: Own) -> None:
    send(own, 1)
    [draft] = drafts(own)

    async def suggest() -> None:
        words = {"name": "Dress", "category": "Dresses", "suggested": ["name", "category"]}
        await own.shop.db["photo_drafts"].update_one({"_id": UUID(draft["id"])}, {"$set": words})

    own.shop.call(suggest)
    [draft] = drafts(own)
    assert draft["suggested"] == ["name", "category"]
    assert edit(own, draft, name="Red dress").json()["suggested"] == ["category"]


def test_removing_takes_its_photos_along(own: Own) -> None:
    send(own, 1)
    [draft] = drafts(own)
    assert own.client.delete(f"{own.path}/photo-drafts/{draft['id']}").json()["drafts"] == []
    [image] = own.shop.records("store_images", {"own": True})
    assert image["status"] == "discarded" and "data" not in image


def test_products_and_drafts_together_are_at_most_a_hundred(
    own: Own, monkeypatch: pytest.MonkeyPatch
) -> None:
    """More photos can come all the same, because some of them show the same product."""
    monkeypatch.setattr(code_under_test, "MOST", 2)
    for number in (1, 2, 3):
        assert send(own, number).status_code == 201
    seen = own.read("photo-drafts")
    assert (seen["room"], seen["over"], seen["to_look_at"]) == (0, 1, 2)
    ids = [one["id"] for one in seen["drafts"]]
    for number, one in enumerate(seen["drafts"]):
        edit(own, one, name=f"Dress {number}", price_minor=500)
    refused = post(own, "finish")
    assert code(refused) == "too_many_products" and len(drafts(own)) == 3  # nothing is lost
    assert post(own, "join", {"drafts": ids[:2]}).json()["over"] == 0
    assert post(own, "finish").status_code == 200
    assert code(send(own, 4)) == "too_many_products"  # now no photo could help any more


def test_forbidden_goods_are_held_as_always(own: Own) -> None:
    send(own, 1)
    edit(own, drafts(own)[0], name="Cocaine", price_minor=100)
    assert post(own, "finish").json()["products"][0]["held"]


def test_a_table_and_typing_by_hand_work_beside_it(own: Own) -> None:
    file = b"name,price\nTable dress,12.50\n"
    seen = own.client.post(f"{own.path}/products/table/look", content=file).json()
    assert seen["currency"] == own.read("photo-drafts")["currency"]
    saved = own.client.post(
        f"{own.path}/products/table", params={"mark": seen["mark"], "known": "leave"}, content=file
    )
    assert saved.json()["added"] == 1
    send(own, 1)
    edit(own, drafts(own)[0], name="Photo dress", price_minor=100)
    names = [one["name"] for one in post(own, "finish").json()["products"]]
    assert names == ["Table dress", "Photo dress"]
    # Suppliers can be looked for without a business plan.
    search = own.client.post(f"{own.path}/product-searches", json={"words": "red dress"})
    assert search.status_code == 202, search.text


def test_nobody_else_sees_or_changes_a_draft(app: FastAPI, own: Own) -> None:
    send(own, 1)
    [draft] = drafts(own)
    person = browser(app, own.client)
    account = {"email": "other@example.com", "password": "a long test password"}
    person.post(f"{API}/auth/register", json=account)
    theirs = person.post(f"{API}/workspaces", json={"way": "own"}).json()["id"]
    for path in (own.path, f"{API}/workspaces/{theirs}"):
        one = f"{path}/photo-drafts/{draft['id']}"
        assert person.patch(one, json={"revision": 1, "name": "Mine"}).status_code == 404
        assert person.delete(one).status_code == 404
        assert person.post(f"{one}/split", json={"photo": draft["photos"][0]}).status_code == 404
    both = {"drafts": [draft["id"], str(uuid4())]}
    path = f"{API}/workspaces/{theirs}/photo-drafts/join"
    assert person.post(path, json=both).status_code == 404
    [store] = own.shop.records("stores", {"photos_allowed": {"$exists": True}})
    public = f"/storefront/v1/stores/{store['public_id']}/images/{draft['photos'][0]}"

    async def open_it() -> None:
        fields = {"public_name": "hodan", "public_access": True, "status": "live"}
        await own.shop.db["stores"].update_one({"_id": store["_id"]}, {"$set": fields})

    own.shop.call(open_it)
    assert person.get(public).status_code == 404  # also while the store is open
