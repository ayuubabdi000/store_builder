"""Loads both models, and turns requests into answers."""

import base64
import io
import json

import torch
from diffusers import Flux2KleinPipeline
from PIL import Image
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

if torch.cuda.device_count() == 0:
    raise SystemExit("No GPU. Choose Settings > Accelerator > GPU T4 x2, then run all cells again.")
TEXT_GPU, IMAGE_GPU = 0, torch.cuda.device_count() - 1
LONGEST_ANSWER = 90  # seconds. The tunnel gives up after 100.

print("Loading the text model...")
CODER = "Qwen/Qwen2.5-Coder-3B-Instruct"
tokenizer = AutoTokenizer.from_pretrained(CODER)
coder = AutoModelForCausalLM.from_pretrained(
    CODER,
    dtype=torch.float16,
    device_map={"": TEXT_GPU},
    quantization_config=BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    ),
)
print("Loading the picture model...")
flux = Flux2KleinPipeline.from_pretrained(
    "black-forest-labs/FLUX.2-klein-4B", torch_dtype=torch.float16
)
flux.enable_model_cpu_offload(gpu_id=IMAGE_GPU)


def generate(body):
    limit = min(max(int(body["max_tokens"]), 1), 4000)
    inputs = tokenizer.apply_chat_template(
        body["messages"], add_generation_prompt=True, return_tensors="pt", return_dict=True
    ).to(TEXT_GPU)
    asked = inputs["input_ids"].shape[1]
    if asked > 24_000:
        raise BadRequest("too long")
    with torch.inference_mode():
        out = coder.generate(
            **inputs,
            max_new_tokens=limit,
            max_time=LONGEST_ANSWER,
            do_sample=True,
            temperature=0.3,
            top_p=0.9,
        )
    new = out[0][asked:]
    answer = {
        "text": tokenizer.decode(new, skip_special_tokens=True),
        "input_tokens": asked,
        "output_tokens": len(new),
    }
    return "application/json", json.dumps(answer).encode()


def draw(seed, **request):
    width, height = request["width"], request["height"]
    if not all(256 <= side <= 1536 and side % 16 == 0 for side in (width, height)):
        raise BadRequest("size")
    picture = flux(
        guidance_scale=1.0,
        num_inference_steps=4,
        generator=torch.Generator("cpu").manual_seed(int(seed)),
        **request,
    ).images[0]
    out = io.BytesIO()
    picture.save(out, "PNG")
    return "image/png", out.getvalue()


def create(body):
    size = {"width": int(body["width"]), "height": int(body["height"])}
    return draw(body["seed"], prompt=str(body["prompt"]), **size)


def edit(body):
    old = Image.open(io.BytesIO(base64.b64decode(body["image"], validate=True))).convert("RGB")
    size = {"width": old.width, "height": old.height}
    return draw(body["seed"], prompt=str(body["instruction"]), image=old, **size)


print("Both models are ready.")
