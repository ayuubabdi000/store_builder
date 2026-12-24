# Model services

The text model and the picture model run on [Modal](https://modal.com). Each one wakes up when Store Builder needs it, and
sleeps after five quiet minutes. The addresses and keys stay the same, so they are copied only once.

## Set it up once

1. Create a Modal account. A graphics card (GPU) there needs a payment card on file. The Starter plan includes $30 of use a month.
2. In Modal, open **Settings > Usage & Billing**, and set the **Workspace budget** to $30. This is meant to stop everything before your
   payment card is charged.
3. Sign in from this computer. A browser page opens:

   ```powershell
   uvx --python 3.13 modal@1.7.1 setup
   ```

4. Put both models online, from the project folder. The first time downloads about 22 GB inside Modal, not to this computer:

   ```powershell
   $env:PYTHONUTF8 = "1"; uvx --python 3.13 modal@1.7.1 deploy model-services/modal_app.py
   ```

   It prints two addresses that end with `.modal.run`.
5. In Modal, open **Settings > Proxy Auth Tokens** and create one token. It has an ID (`wk-…`) and a secret (`ws-…`).
6. Fill in these lines, in `.env` for this computer and in Dokploy's **Environment** for the server. The token is the ID, a
   dot, and the secret, without spaces. It is the same for both models.

   ```text
   CODING_MODEL_PROVIDER=modal
   CODING_MODEL_URL=<the address with store-builder-text>
   CODING_MODEL_TOKEN=<ID>.<secret>
   IMAGE_MODEL_PROVIDER=modal
   IMAGE_MODEL_URL=<the address with store-builder-pictures>
   IMAGE_MODEL_TOKEN=<ID>.<secret>
   ```

Never put the token in a commit or a chat.

## Costs

A model costs about $0.90 an hour while it is awake, and nothing while it sleeps (prices of 2026-12-24). At most one copy of
each runs, so both together cost at most about $1.80 an hour.

## Stop

`uvx --python 3.13 modal@1.7.1 app stop store-builder-models` turns both off. Step 4 turns them on again.
