"""Phone numbers as they are saved."""

import re


def phone_number(value: str) -> str:
    """With the country's number, because shoppers can be anywhere."""
    plain = re.sub(r"[\s()./-]", "", value)
    if plain and not re.fullmatch(r"\+[1-9]\d{6,14}", plain):
        raise ValueError("Begin with + and the number of your country, like +252 61 2345678.")
    return plain
