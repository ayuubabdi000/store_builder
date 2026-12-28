"""A second step when signing in, and where somebody is signed in (006, FR-507, FR-508)."""

from store_builder.core.database import Database

BYTES = {"bsonType": "binData"}
DATE = {"bsonType": "date"}
SECOND_STEP = {
    "bsonType": "object",
    "required": ["number", "spare", "last_step"],
    "properties": {
        "number": BYTES,  # half of what the app's secret is made of. The other half is a setting.
        "on_since": DATE,  # missing until the first right code
        "spare": {"bsonType": "array", "maxItems": 8, "items": BYTES},  # only fingerprints
        "last_step": {"bsonType": ["int", "long"]},  # so that each code works once
    },
    "additionalProperties": False,
}


async def up(database: Database) -> None:
    for name, new in (
        ("users", {"second_step": SECOND_STEP}),
        (
            "sessions",
            {"about": {"bsonType": "string", "minLength": 1, "maxLength": 60}, "seen_on": DATE},
        ),
    ):
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
