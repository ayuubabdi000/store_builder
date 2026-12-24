"""Joins the files beside it into one notebook. Run: python model-services/make_notebook.py"""

import json
from pathlib import Path

HERE = Path(__file__).parent
INTRO = """# Store Builder: AI models

1. In **Settings**, choose **Accelerator > GPU T4 x2** and turn **Internet** on.
2. Click **Run All**. Loading the models takes several minutes.
3. Copy the six lines that the last cell prints to the end of your `.env` file.
4. Restart the Store Builder API and worker.

Keep this notebook **private**. Each run makes new addresses and tokens, so copy them again each time."""
INSTALL = (
    '!pip install -q -U "transformers>=4.57" "diffusers>=0.36" accelerate bitsandbytes'
    " 2>&1 | tail -3"
)


def build():
    code = [
        INSTALL,
        *((HERE / f"{n}.py").read_text("utf-8") for n in ("service", "models", "start")),
    ]
    cells = [{"cell_type": "markdown", "id": "intro", "metadata": {}, "source": INTRO}]
    for number, source in enumerate(code):
        cells.append(
            {
                "cell_type": "code",
                "id": f"cell-{number}",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": source.strip(),
            }
        )
    kaggle = {"accelerator": "nvidiaTeslaT4", "isGpuEnabled": True, "isInternetEnabled": True}
    kernel = {"display_name": "Python 3", "language": "python", "name": "python3"}
    metadata = {"kernelspec": kernel, "kaggle": kaggle}
    return {"cells": cells, "metadata": metadata, "nbformat": 4, "nbformat_minor": 5}


if __name__ == "__main__":
    text = json.dumps(build(), indent=1) + "\n"
    (HERE / "store_builder_models.ipynb").write_text(text, "utf-8", newline="\n")
