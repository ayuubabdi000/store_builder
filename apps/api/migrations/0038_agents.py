"""What each AI agent used (009, agents). It only adds, for the version before."""

from store_builder.core.database import Database

WHOLE = {"bsonType": ["int", "long"], "minimum": 0}
NUMBERS = dict.fromkeys(("answers", "again", "input", "output", "tenths"), WHOLE)


async def up(database: Database) -> None:
    validator = (await database["job_costs"].options())["validator"]
    validator["$jsonSchema"]["properties"]["agents"] = {  # missing for work from before
        "bsonType": "array",
        "maxItems": 10,
        "items": {
            "bsonType": "object",
            "required": ["agent", *NUMBERS],
            "properties": {
                "agent": {"bsonType": "string", "minLength": 1, "maxLength": 40},
                **NUMBERS,
            },
            "additionalProperties": False,
        },
    }
    await database.command("collMod", "job_costs", validator=validator)
