"""What a weekly look at a supplier's price needs besides 0042 (011). It only adds."""

from store_builder.core.database import Database

TEXT = {"bsonType": "string", "minLength": 1, "maxLength": 300}
COST = {"bsonType": ["int", "long"], "minimum": 1}


async def up(database: Database) -> None:
    sources = database["product_sources"]
    validator = (await sources.options())["validator"]
    validator["$jsonSchema"]["properties"].update(
        {
            "title": TEXT,  # in the marketplace, to notice another product behind the same link
            "asking": {"enum": [True]},  # the owner wants a look now
            "now_variant_costs": {
                "bsonType": "array",
                "maxItems": 50,
                "items": {
                    "bsonType": "object",
                    "required": ["choices", "cost_minor"],
                    "properties": {"choices": {"bsonType": "object"}, "cost_minor": COST},
                    "additionalProperties": False,
                },
            },
        }
    )
    await database.command("collMod", "product_sources", validator=validator)
    await sources.create_index(
        "asking", name="asked_looks", partialFilterExpression={"asking": True}
    )
    await database["source_changes"].create_index(
        "store_id", name="open_changes", partialFilterExpression={"open": True}
    )
