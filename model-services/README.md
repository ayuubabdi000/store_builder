# Model services

One Kaggle notebook that runs the text model and the picture model, for development by the project owner only.

## Start

1. In Kaggle, choose **Create > New Notebook**, then **File > Import Notebook**, and upload `store_builder_models.ipynb`.
2. In **Settings**, choose **Accelerator > GPU T4 x2** and turn **Internet** on. Keep the notebook private.
3. Click **Run All**, and wait for the box called "COPY INTO .env".
4. Copy its six lines to the end of `.env`. Delete older copies of the same lines.
5. Restart the API and the worker.

Every run makes new addresses and tokens. Never put them in a commit or a chat.

## Stop

Press the Stop button of the last cell, then turn off the session. The notebook also stops by itself after 45 minutes
without a request, and after 4 hours in any case. To go back to the examples, delete the six lines from `.env` and
restart the API and the worker.

## Change it

Edit `service.py`, `models.py`, or `start.py`, then run `python model-services/make_notebook.py`.
