"""Stores that are published on our own server: their address, and what it shows."""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    stores = (await database["stores"].options())["validator"]
    fields = stores["$jsonSchema"]["properties"]
    # The first part of the public address. A store keeps it.
    fields["public_name"] = {"bsonType": "string", "minLength": 1, "maxLength": 60}
    fields["shown_deployment_id"] = {"bsonType": "binData"}
    await database.command("collMod", "stores", validator=stores)
    await database["stores"].create_index(
        "public_name",
        name="one_store_per_address",
        unique=True,
        partialFilterExpression={"public_name": {"$exists": True}},
    )
    await database["deployments"].create_index("status")
