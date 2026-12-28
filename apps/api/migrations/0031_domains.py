"""A store's own web address (006, FR-520). Older stores stay as they are."""

from store_builder.core.database import Database

DATE = {"bsonType": "date"}
DOMAIN = {
    "bsonType": ["object", "null"],
    "required": ["address", "token", "state"],
    "properties": {
        "address": {"bsonType": "string", "minLength": 4, "maxLength": 253},
        "token": {"bsonType": "string", "minLength": 20, "maxLength": 80},
        "state": {"enum": ["waiting", "works", "lost"]},
        "problem": {"enum": ["no_proof", "leads_elsewhere", "leads_nowhere", "taken"]},
        "proven_at": DATE,
        "looked_at": DATE,
        "wrong_since": DATE,
    },
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    validator = (await database["stores"].options())["validator"]
    validator["$jsonSchema"]["properties"]["domain"] = DOMAIN
    await database.command("collMod", "stores", validator=validator)
    # A proven address belongs to one store only.
    await database["stores"].create_index(
        "domain.address",
        name="one_store_for_an_address",
        unique=True,
        partialFilterExpression={"domain.state": "works"},
    )
