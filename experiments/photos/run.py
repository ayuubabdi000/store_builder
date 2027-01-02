"""One real try of suggestions from photos (T945 of specs/012-already-selling).

From apps/api: uv run python ../../experiments/photos/run.py <folder> make | look | page

"make" draws 40 photos of invented goods, "look" asks the real AI about each one once, and "page"
writes a page on which a person judges the names. Both real parts use Cloudflare's free daily
amount: about 4,200 and 900 of 10,000. They need the owner's yes each time. What is in the folder
already is not asked for again.
"""

import asyncio
import base64
import html
import io
import json
import sys
from pathlib import Path

from PIL import Image

from store_builder.agents.product_photo import INSTRUCTIONS, read_suggestion
from store_builder.core.config import Settings
from store_builder.models_gateway.coding import ModelRefused, ModelUnavailable
from store_builder.models_gateway.images import LIMITS, CloudflareImageModel
from store_builder.models_gateway.seeing import CloudflareSeeingModel

# What a small shop could sell. Some are hard on purpose, and four are not goods at all.
GOODS = """long red dress on a hanger|dark green abaya on a hanger|sand colored hijab folded on a table
brown shoulder bag with a flap|blue dress for a child on a hanger|gold colored hoop earrings on a cloth
black sandals on a floor|white shirt with buttons on a hanger|patterned headscarf with flowers
striped cotton towel stack|round woven basket|clay cooking pot with a lid|metal tea kettle
set of six tea glasses|wooden spoon and bowl|glass perfume bottle without a label
jar of honey without a label|bag of coffee beans, open|dates in a bowl|folded prayer rug
black backpack|silver colored wrist watch|sunglasses with a brown frame|leather belt rolled up
phone case with a blue pattern|phone charger with a cable|small table lamp|wall clock
green plastic chair|toy car|soft toy camel|notebook with a red cover|incense burner
bar of soap on a dish|baby shoes|scarf worn by a shop dummy
an empty market street|a blurred hand in front of the camera|a wall with peeling paint|a cat"""
WISH = (
    "A phone photo taken by a small shop owner, a bit uneven light, plain room or market stall"
    " behind it: {}. No text, no letters, no labels, and no people."
)
NAMES = [one.strip() for line in GOODS.splitlines() for one in line.split("|")]


async def make(folder: Path, settings: Settings) -> None:
    token = settings.image_model_token.get_secret_value()
    model = CloudflareImageModel(settings.image_model_account, token)
    try:
        for number, name in enumerate(NAMES, start=1):
            place = folder / f"{number:02}.jpg"
            if place.exists():
                continue
            data = await model.create("photos", WISH.format(name), 1024, 1024, number, LIMITS)
            with Image.open(io.BytesIO(data)) as picture:
                small = picture.convert("RGB")
            small.thumbnail((768, 768))
            small.save(place, "JPEG", quality=85)
            print(f"made {number} of {len(NAMES)}")
    except (ModelRefused, ModelUnavailable) as problem:
        print(f"stopped: {problem}")
    finally:
        await model.close()


async def look(folder: Path, settings: Settings) -> None:
    token = settings.image_model_token.get_secret_value()
    model = CloudflareSeeingModel(settings.image_model_account, token)
    place = folder / "answers.json"
    answers = json.loads(place.read_text("utf-8")) if place.exists() else {}
    categories: list[str] = []
    try:
        for number in range(1, len(NAMES) + 1):
            key, photo = f"{number:02}", folder / f"{number:02}.jpg"
            if key in answers or not photo.exists():
                continue
            reply = await model.look(INSTRUCTIONS, photo.read_bytes(), {"categories": categories})
            try:
                words = read_suggestion(reply.text, categories)
                kept = words.model_dump() if words else "not clear"
            except ValueError as problem:
                kept = f"cannot be used: {problem}"
            if isinstance(kept, dict) and kept["category"] not in (None, *categories):
                categories.append(kept["category"])
            answers[key] = {
                "said": reply.text, "kept": kept,
                "input": reply.input_tokens, "output": reply.output_tokens,
            }  # fmt: skip
            place.write_text(json.dumps(answers, indent=1, ensure_ascii=False), "utf-8")
            print(f"looked at {number}: {reply.input_tokens} in, {reply.output_tokens} out")
            if number == 1 and not reply.text:
                print("the first answer is empty, so the others are not asked for")
                break
    except (ModelRefused, ModelUnavailable) as problem:
        print(f"stopped: {problem}")
    finally:
        await model.close()


def _inside(folder: Path, key: str) -> str:
    """The picture in the page itself, so that it can be opened from anywhere."""
    out = io.BytesIO()
    with Image.open(folder / f"{key}.jpg") as photo:
        photo.thumbnail((420, 420))
        photo.save(out, "JPEG", quality=80)
    return f"data:image/jpeg;base64,{base64.b64encode(out.getvalue()).decode()}"


def page(folder: Path) -> None:
    answers = json.loads((folder / "answers.json").read_text("utf-8"))
    cards = []
    categories: list[str] = []
    for key, one in answers.items():
        # With the rules of today, so that a better rule needs no new question to the AI.
        try:
            words = read_suggestion(one["said"], categories)
            kept = words.model_dump() if words else "It said that nothing for sale can be seen."
        except ValueError:
            kept = "It gave no answer that can be used."
        if isinstance(kept, dict) and kept["category"] not in (None, *categories):
            categories.append(kept["category"])
        words = (
            f"<h2>{html.escape(kept['name'])}</h2><p>{html.escape(kept['description'] or '')}</p>"
            f"<p><small>{html.escape(kept['category'] or 'no category')}</small></p>"
            if isinstance(kept, dict)
            else f"<h2>No suggestion</h2><p>{html.escape(kept)}</p>"
        )
        choices = "".join(
            f'<label><input type="radio" name="n{key}" value="{value}"> {text}</label>'
            for value, text in (("yes", "Good"), ("word", "One word wrong"), ("no", "Wrong"))
        )
        cards.append(
            f'<li><img src="{_inside(folder, key)}" alt="">{words}<fieldset>{choices}</fieldset></li>'
        )
    tokens = [(one["input"], one["output"]) for one in answers.values()]
    neurons = sum(i * 9_091 + o * 27_273 for i, o in tokens) / 1_000_000
    style = (
        "body{font:16px/1.5 system-ui;margin:2rem auto;max-width:75rem;padding:0 1rem}"
        "ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(16rem,1fr));gap:1.5rem;"
        "list-style:none;padding:0}img{width:100%;border-radius:.5rem}h2{font-size:1.1rem;margin:"
        ".5rem 0 0}p{margin:.25rem 0}fieldset{border:0;padding:0}label{display:block}"
        "#sum{position:sticky;top:0;background:#fff;padding:.75rem 0;font-weight:600}"
    )
    script = (
        "const f=()=>{const c=v=>document.querySelectorAll(`input[value=${v}]:checked`).length;"
        "sum.textContent=`${c('yes')+c('word')} accepted, ${c('no')} wrong. The goal is 32 good ones of 40.`};"
        "document.onchange=f;f()"
    )
    (folder / "names.html").write_text(
        f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Names from photos</title>'
        f"<style>{style}</style><h1>Would you keep these names?</h1><p>All goods are invented. "
        f'"No suggestion" is good where nothing is for sale.</p><p id="sum"></p>'
        f"<ul>{''.join(cards)}</ul><script>{script}</script></html>",
        "utf-8",
    )
    print(f"{len(answers)} photos, about {neurons:.0f} neurons, {neurons / len(answers):.1f} each")


if __name__ == "__main__":
    where, what = Path(sys.argv[1]), sys.argv[2]
    where.mkdir(parents=True, exist_ok=True)
    if what == "page":
        page(where)
    else:
        asyncio.run({"make": make, "look": look}[what](where, Settings()))
