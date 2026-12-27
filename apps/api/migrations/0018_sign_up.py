"""Accounts that wait for their first link, and a sign-up that closes itself (FR-335 to FR-337)."""

from store_builder.core.database import Database


async def up(database: Database) -> None:
    for name, new in (
        # Nobody can use such an account. It goes away when its link is opened, or after 7 days.
        ("users", {"waiting": {"enum": [True]}}),
        ("links", {"kind": {"enum": ["confirm", "password", "new_email", "invite", "join"]}}),
        ("settings", {"flooded_at": {"bsonType": "date"}}),
    ):
        validator = (await database[name].options())["validator"]
        validator["$jsonSchema"]["properties"].update(new)
        await database.command("collMod", name, validator=validator)
    await database["users"].create_index(
        "created_at", name="waiting", partialFilterExpression={"waiting": True}
    )
