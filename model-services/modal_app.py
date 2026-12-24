"""Runs the text model and the picture model on Modal. Each one sleeps when nobody needs it.

Modal checks the key before a request gets here (requires_proxy_auth), so strangers are refused.
"""

import base64
import io
import json

import modal

CODER = ("Qwen/Qwen2.5-Coder-3B-Instruct", "488639f1ff808d1d3d0ba301aef8c11461451ec5")
PAINTER = ("black-forest-labs/FLUX.2-klein-4B", "e7b7dc27f91deacad38e78976d1f2b499d76a294")
FOLDER = "/model"
LONGEST_ANSWER = 90  # seconds. Modal gives up on a request after 150, and waking up takes some.


def download(name, version):
    from huggingface_hub import snapshot_download

    # The second pattern is another copy of the picture model, in a form that is not used.
    snapshot_download(
        name, revision=version, local_dir=FOLDER, ignore_patterns=["*.md", "flux-2-*.safetensors"]
    )


def image(model):
    """The model is stored with its programs, so waking up downloads nothing from elsewhere."""
    return (
        modal.Image.debian_slim(python_version="3.13")
        .pip_install(
            "accelerate==1.16.0",
            "diffusers==0.43.0",
            "fastapi==0.168.4",
            "huggingface-hub==2.8.0",
            "pillow==13.0.0",
            "torch==2.16.0",
            "transformers==5.27.1",
        )
        .run_function(download, args=model, timeout=3600)
        .env({"HF_HUB_OFFLINE": "1"})
        .add_local_python_source("model_web")
    )


app = modal.App("store-builder-models")
# One of each at most, and sleeping after five quiet minutes, so that costs stay small.
LIMITS = {
    "gpu": "L4",
    "cpu": 2.0,
    "max_containers": 1,
    "scaledown_window": 300,
    "startup_timeout": 900,
    "timeout": 300,
}


@app.cls(image=image(CODER), memory=8 * 1024, **LIMITS)
class TextModel:
    @modal.enter()
    def load(self):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(FOLDER)
        self.model = AutoModelForCausalLM.from_pretrained(
            FOLDER, dtype=torch.bfloat16, device_map="cuda"
        )

    @modal.asgi_app(label="store-builder-text", requires_proxy_auth=True)
    def web(self):
        from model_web import create_web  # not there yet while the model is downloaded

        return create_web("text", {"/generate": self.generate})

    def generate(self, body):
        import torch

        limit = min(max(int(body["max_tokens"]), 1), 4000)
        inputs = self.tokenizer.apply_chat_template(
            body["messages"], add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to("cuda")
        asked = inputs["input_ids"].shape[1]
        if asked > 24_000:
            raise ValueError("too long")
        with torch.inference_mode():
            out = self.model.generate(
                **inputs,
                max_new_tokens=limit,
                max_time=LONGEST_ANSWER,
                do_sample=True,
                temperature=0.3,
                top_p=0.9,
            )
        new = out[0][asked:]
        answer = {
            "text": self.tokenizer.decode(new, skip_special_tokens=True),
            "input_tokens": asked,
            "output_tokens": len(new),
        }
        return "application/json", json.dumps(answer).encode()


@app.cls(image=image(PAINTER), memory=20 * 1024, **LIMITS)
class PictureModel:
    @modal.enter()
    def load(self):
        import torch
        from diffusers import Flux2KleinPipeline

        self.model = Flux2KleinPipeline.from_pretrained(FOLDER, torch_dtype=torch.bfloat16)
        self.model.to("cuda")

    @modal.asgi_app(label="store-builder-pictures", requires_proxy_auth=True)
    def web(self):
        from model_web import create_web

        return create_web("pictures", {"/create": self.create, "/edit": self.edit})

    def create(self, body):
        size = {"width": int(body["width"]), "height": int(body["height"])}
        return self.draw(body["seed"], prompt=str(body["prompt"]), **size)

    def edit(self, body):
        from PIL import Image

        old = Image.open(io.BytesIO(base64.b64decode(body["image"], validate=True)))
        old = old.convert("RGB")
        size = {"width": old.width, "height": old.height}
        return self.draw(body["seed"], prompt=str(body["instruction"]), image=old, **size)

    def draw(self, seed, **request):
        import torch

        sides = (request["width"], request["height"])
        if not all(256 <= side <= 1536 and side % 16 == 0 for side in sides):
            raise ValueError("size")
        picture = self.model(
            guidance_scale=1.0,
            num_inference_steps=4,
            generator=torch.Generator("cpu").manual_seed(int(seed)),
            **request,
        ).images[0]
        out = io.BytesIO()
        picture.save(out, "PNG")
        return "image/png", out.getvalue()
