"""What a browser test cannot do itself. It refuses every database that is not for tests.

From apps/api: uv run python -m tests.allow_real_orders [time | photos <folder>]
Without a word, the newest store gets the operator's yes. The real way needs approved terms, and
another browser test checks that it refuses without them. With "time", the time to pay is over for
every unpaid order. With "photos", every product of the newest store gets a photo in the usual size,
and five if there are enough, for measuring the speed.
"""

import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from PIL import Image, ImageOps

from store_builder.core.config import Settings
from store_builder.core.database import Database, connect
from store_builder.images.files import to_webp
from tests.security.test_store_isolation import EXAMPLES


def read_photos(folder: str) -> list[bytes]:
    files = sorted(Path(folder).glob("*.jpg"))
    return [to_webp(ImageOps.fit(Image.open(one).convert("RGB"), (1024, 1024))) for one in files]


async def show_photos(database: Database, store_id: UUID, photos: list[bytes]) -> None:
    print("photos in kilobytes:", *(len(one) // 1024 for one in photos))
    for product in await database["products"].find({"store_id": store_id}).to_list():
        ids = [uuid4() for _ in photos[:5]]
        for image_id, data in zip(ids, photos, strict=False):
            record = {**EXAMPLES["store_images"], "_id": image_id, "store_id": store_id}
            about = {"kind": "product", "product_id": product["_id"], "status": "kept"}
            size = {"width": 1024, "height": 1024, "data": data}
            await database["store_images"].insert_one({**record, **about, **size})
        shown = [{"ref": str(one), "alt": product["name"]} for one in ids]
        change = {"image": {"kind": "image", **shown[0]}, "pictures": shown[1:]}
        await database["products"].update_one({"_id": product["_id"]}, {"$set": change})


async def main(what: str, folder: str = "") -> None:
    settings = Settings()
    if settings.app_env != "test" or not settings.mongodb_database.endswith("_test"):
        raise SystemExit("This is only for the test database.")
    client = connect(settings.mongodb_uri.get_secret_value())
    database, now = client[settings.mongodb_database], datetime.now(UTC)
    try:
        if what == "time":
            await database["orders"].update_many({"step": "to_pay"}, {"$set": {"pay_until": now}})
            return
        newest = await database["stores"].find().sort("created_at", -1).limit(1).to_list()
        if not newest:
            raise SystemExit("There is no store.")
        if what == "photos":
            await show_photos(database, newest[0]["_id"], read_photos(folder))
            return
        real = {"real": {"state": "given", "decided_at": now}}
        await database["stores"].update_one({"_id": newest[0]["_id"]}, {"$set": real})
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main(*(sys.argv[1:] or [""])))
