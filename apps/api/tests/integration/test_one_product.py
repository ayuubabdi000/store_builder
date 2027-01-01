"""A store that sells one thing, from the idea to the public address."""

from store_builder.models_gateway.stand_in import StandInModel
from tests.integration.test_deployments import publish, view
from tests.integration.test_provisioning import approve, build
from tests.shop import Shop


def test_one_product_is_enough(shop: Shop) -> None:
    shop.start()
    shop.work(StandInModel())
    plan = shop.summary()
    assert plan
    [first, *_] = plan["plan"]["categories"]
    said = {
        "revision": plan["revision"],
        "identity": {k: v for k, v in plan["identity"].items() if k != "given_name"},
        "delivery_area": plan["commerce"]["delivery_area"],
        "quantity_limit": None,
        "categories": [{**first, "count": 1}],
    }
    saved = shop.client.put(f"{shop.path}/brief/summary", json=said)
    assert saved.status_code == 200, saved.text
    shop.post("brief/summary/confirm", {"revision": saved.json()["revision"]})
    assert shop.work(StandInModel())["status"] == "succeeded"
    assert len(shop.catalog()["products"]) == 1
    approve(shop)
    assert build(shop, StandInModel())["status"] == "succeeded"
    version = shop.client.get(f"{shop.path}/versions").json()[0]["id"]
    assert publish(shop, version)["status"] == "succeeded" and view(shop)["url"]
