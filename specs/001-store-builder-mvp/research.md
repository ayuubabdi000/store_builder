# Research: Store Builder MVP

**Date**: 2026-12-23 | **Plan**: [plan.md](plan.md)

This records why the plan chose each approach. Facts from outside sources are linked. Items under
[Still to prove](#still-to-prove) have not been tested.

## 1. Running long jobs

- **Decision**: A worker process claims jobs from a MongoDB collection, using one atomic update per claim.
- **Rationale**: Jobs take minutes and must survive restarts. MongoDB is already required, and the
  expected load is small.
- **Alternatives considered**: Running work inside API requests (lost on timeout). Redis with a queue
  library (another service to operate, worth revisiting if load grows).

## 2. Agent orchestration and approvals

- **Decision**: LangGraph with its MongoDB checkpointer. Approval steps only wait, and steps that save
  data are safe to repeat.
- **Rationale**: LangGraph's documentation says that when a paused step resumes, it runs again from its
  beginning, and that pausing needs a checkpointer
  ([LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)). Work placed
  before the pause would otherwise be repeated.
- **Check first**: MongoDB documents this checkpointer with its ordinary Python client
  ([MongoDB and LangGraph](https://www.mongodb.com/docs/atlas/ai-integrations/langgraph/)). Its current
  asynchronous use was not confirmed, so experiment T007 must test it.
- **Tested**: on 2026-12-23, `experiments/agents/run.py` ran the seven-agent graph from [agents.md](agents.md) with
  stand-in agents. All 12 routing checks passed (T111).
- **Parallel steps**: LangGraph's documentation says that a list-style join never runs if one of its branches is not
  taken, and that results from parallel steps are lost if one of them raises an error. The supervisor therefore uses a
  deferred node, and agents catch their own errors
  ([control flow](https://docs.langchain.com/oss/python/langgraph/graph-api-control-flow),
  [fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)).
- **Alternatives considered**: One free-form agent (harder to control and test). A hand-written state
  machine (viable, but it departs from the baseline and rebuilds checkpointing).

## 3. Model access and structured output

- **Decision**: Two open models replace OpenRouter for the MVP. Both run on Kaggle behind separate, replaceable
  interfaces. Decided on 2026-12-23. No external model API or key is used. Modal was prepared as a replacement on
  2026-12-24, but was never run, and the owner returned to Kaggle the same day.
- **Text from an online service** (2026-12-25): Kaggle did not work for the owner, who chose
  [100milionseek](https://100milionseek.top/docs), which says that it runs DeepSeek V4.1 Flash. The `compatible` adapter
  works with any service that uses OpenAI's request format, so the service can be replaced with settings alone. From its
  pages on that day: 100 million free tokens once, 5 requests a minute, no uptime promise, and free access can be refused
  for some networks. **It keeps requests and answers, and may share them as training data**, so it is for invented
  businesses only. Its address was registered on 2026-11-12. **Real run on 2026-12-25**, from the owner's computer, with an invented candle shop
  and recorded products: a plan, brand, 4 products, and store layout in 112 seconds, with 9 calls and 15,585 tokens. 8 of
  the 9 answers were valid at first, and the other one at the second try. The build itself was simulated. The
  service also worked from the server the same day, for the first published store.
- **Pictures from Cloudflare** (2026-12-25): the owner chose Workers AI, on its free plan only. It hosts the same
  FLUX.2 klein 4B that was tested on Kaggle. Its [pricing page](https://developers.cloudflare.com/workers-ai/platform/pricing/)
  gives 10,000 free neurons a day until 00:00 UTC, and a picture of ours costs about 104, so about 95 pictures a day for
  all stores together. On the free plan, more requests fail with error 3036 and cost nothing. The paid plan would charge.
  It does [not train on the content](https://developers.cloudflare.com/workers-ai/platform/data-usage/). A picture to
  change must be [smaller than 512 x 512](https://developers.cloudflare.com/changelog/post/2026-01-15-flux-2-klein-4b-workers-ai/),
  so a small copy is sent, and fine details can change. **Real run
  on 2026-12-25**, from the owner's computer: a product, hero, banner, and brand picture and one change took 4 to 6
  seconds each. All had the right size at the first try, and the change kept the same candle. In the banner, the taper
  candles looked like wooden sticks, so the owner still has to look at each picture.
- **Better pictures** (2026-12-25): nine pictures of the first store's products were compared before and after. Now a
  product's picture is described only by what can be seen, with one color, its real proportions, and the same background
  for every product. Main pictures are 1152 x 864 and banners 1536 x 656, the shapes that a store shows, so nothing is cut
  off. The model still cannot count: a set of 10 was drawn with 8 pieces, so the page asks the owner to check.
- **Coding model**: `Qwen/Qwen2.5-Coder-3B-Instruct` has 3.09 billion parameters and accepts up to 32,768 tokens
  ([model page](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct)). Its
  [license](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/blob/main/LICENSE) allows only non-commercial use.
  The 1.5B, 7B, and 14B versions use Apache 2.0, which allows commercial use, so the
  [7B version](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct) is the natural next one to test.
- **Image model**: `black-forest-labs/FLUX.2-klein-4B` creates and edits images, uses Apache 2.0, and needs about
  13 GB of GPU memory according to its [model page](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B).
- **Kaggle**: its [notebook documentation](https://www.kaggle.com/docs/notebooks) states 12 hours per GPU session.
  Its [GPU page](https://www.kaggle.com/docs/efficient-gpu-usage) states about 30 GPU hours a week. The idle limit is given as 20 minutes on one page
  and 60 on the other. The documentation mentions a P100, but on 2026-12-23 the editor offered only "GPU T4 x2".
- **Structured output**: the model service does not enforce a schema, so Store Builder validates every response.
- **Trade-offs**: no usage fees or outside model vendor, but limited hours, no uptime promise, a small coding model, and
  an unsettled question about connecting to a notebook.
- **Alternatives considered**: OpenRouter (the earlier decision, simpler to run, but needs a key and a budget).
  Running the models on the project owner's computer (no quota, but needs a suitable GPU).

## 4. Sandbox isolation

- **Decision**: A replaceable sandbox provider. Hardened containers for local development, and gVisor or a
  microVM anywhere shared or hosted.
- **Rationale**: Ordinary containers share the host's kernel. Sources consistently recommend stronger
  isolation for untrusted code, with outbound network access blocked by default
  ([Fly.io](https://fly.io/learn/firecracker-vs-gvisor/),
  [Docker](https://www.docker.com/blog/comparing-sandboxing-approaches-ai-agents/),
  [Vercel](https://vercel.com/i/microvm-vs-container)). These companies sell related products, so their
  comparisons are not neutral. gVisor is proposed first because Firecracker needs hardware
  virtualization support that many cloud machines do not offer.
- **Alternatives considered**: Plain containers everywhere (weak boundary). A hosted sandbox service (less
  to operate, but adds a vendor and cost; it is the fallback if gVisor proves difficult).

## 5. Where the code agent runs

- **Decision**: The agent runs in the worker. The sandbox only holds files and runs checks.
- **Rationale**: Model credentials stay out of the sandbox, and each write passes through trusted code.
- **Alternatives considered**: Running a complete coding agent in the sandbox (needs credentials and
  network access there, and path rules become harder to enforce).

## 6. Store customization

- **Decision**: A store version is a storefront commit, a configuration, and one accepted patch.
- **Rationale**: This keeps one universal codebase, gives exact diffs, and makes versions rebuildable.
- **Alternatives considered**: A repository or branch per store (drifts from the universal codebase).
  Configuration only (cannot meet AX-06).

## 7. Store isolation

- **Decision**: Keep all stores in shared collections with a required `store_id`. Check ownership in the API, and
  send every query through one data layer that always adds the store filter.
- **Rationale**: MongoDB recommends shared collections for most workloads
  ([multi-tenant guidance](https://www.mongodb.com/docs/search/deployment/multi-tenant-architecture/)). In that
  model the separation is only logical and must be enforced by the application
  ([Atlas guidance](https://www.mongodb.com/docs/atlas/build-multi-tenant-arch/)).
- **Trade-off**: This is weaker than the PostgreSQL design it replaces, where the database itself refused
  cross-store access. Blocking direct database use and testing every collection make up part of the difference.
- **Alternatives considered**: A database per store with its own database user (stronger, and practical for a small,
  stable number of stores, but needs a separate connection and setup for each). It is the fallback if you want
  the database itself to enforce separation.

## 8. Previews

- **Decision**: Serve previews from the sandbox through an owner-only gateway on a separate origin.
- **Rationale**: Only the owner may see a preview, so our own sign-in has to protect it.
- **Alternatives considered**: Protected previews at a hosting company with a shareable link (anyone with the link could
  view it).

## 9. Publishing

- **Decision**: The project's own server shows published stores, each in its own sandbox. This replaced Vercel on
  2026-12-24.
- **Why Vercel was dropped**: a test with a real account passed (T005, below), but every `*.vercel.app` address timed out
  on the owner's Wi-Fi and on mobile data. Shoppers near the owner would not be able to open their stores.
- **Rationale**: the server already ran every preview in a sandbox and gave each one a certificate. Published stores use
  the same way, without an account, a token, or a paid plan.
- **Measured on 2026-12-24**: a running store uses 0.4 to 0.55 GB of memory, also while it answers 300 page requests at
  once, which took 2 seconds. It opens in 6 to 10 seconds. With gVisor, inside a container on a busy computer, it took
  40 seconds.
- **Limits**: five stores on one server. If the server stops, all stores stop. After a restart, each store needs up to a
  minute to open again.
- **Alternatives considered**: Vercel with addresses on the owner's domain through an older Vercel entry that still
  worked (it could be blocked later). Sending visitors through the server to Vercel (all the work of hosting, and an
  account too).

## 10. Sign-in

- **Decision**: Email and password with server-side sessions in secure cookies, using a maintained
  password-hashing library.
- **Rationale**: Meets FR-001 with no extra vendor, and sessions can be ended immediately.
- **Alternatives considered**: A hosted sign-in provider (better account recovery, but adds a dependency).
  Tokens stored in the browser (harder to revoke and easier to steal).

## 11. Database

- **Decision**: MongoDB instead of the assignment's proposed PostgreSQL. Decided on 2026-12-23.
- **What it helps**: Briefs, brand profiles, store configurations, and agent output are nested documents with
  changing fields. Carts and orders can hold their items in one document. LangGraph has a MongoDB checkpointer.
- **What it costs**: No database-enforced store separation or links between records. Transactions need a replica set;
  a standalone server does not support them
  ([transactions](https://www.mongodb.com/docs/manual/core/transactions-production-consideration/)).
- **How the plan responds**: Collection validators
  ([schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/specify-json-schema/)), unique and
  partial indexes ([partial indexes](https://www.mongodb.com/docs/manual/core/index-partial/)), a store-scoped data
  layer, and isolation tests.
- **Alternatives considered**: PostgreSQL (the baseline, with stronger built-in isolation and links).
- **Still needed**: The reason for the change, in the project owner's own words. The assignment requires one.

## 12. Marketplace product search

- **Decision**: API.SH, chosen by the project owner on 2026-12-23, behind one replaceable `MarketplaceSearch` interface.
  It replaces the owner's mock marketplace and the earlier plan to compare providers. It was checked with a real key on 2026-12-23. The results are below.
- **Why it fits**: one key covers both marketplaces, and every call used here costs the same.

| Need | API.SH call | Notes |
|------|-------------|-------|
| Alibaba text search | [`/alibaba/v1/search`](https://api.sh/alibaba-api) | 48 results a page, with filters for price, minimum order, and supplier. US dollars. |
| Alibaba photo search | `/alibaba/v1/image-search` | Needs a public link to a JPEG or PNG of up to 15 MB, or a WebP of up to 1 MB. No upload was found. |
| Alibaba details | `/alibaba/v1/product` | Options, price levels, attributes, and photos |
| 1688 text search | [`/1688/v1/search`](https://api.sh/1688-api) | Chinese or English words. Prices in yuan. No minimum order filter. |
| 1688 details | `/1688/v1/product` | Options, stock, and price levels |
| 1688 photo search | **Not available** | Alibaba titles become 1688 text searches |

- **Cost**: 1,000 free credits a month and one credit a call. After that, $1 per 1,000 on a monthly plan (from $50 a month),
  or $2 per 1,000 as you go (from $15). A lookup that finds nothing is charged. Failures on their side are not.
- **Behavior**: results are cached for 24 hours, and a repeated call still costs a credit. Their documentation recommends
  waiting up to 120 seconds for an answer. `raw=0` makes answers smaller.
- **Photo and text rights**: their [terms](https://api.sh/legal/terms) give no rights to supplier photos or descriptions,
  and API.SH is not affiliated with the marketplaces. Store Builder still asks the owner before publishing a supplier
  photo, and writes its own descriptions.
- **Privacy**: their [privacy policy](https://api.sh/legal/privacy) says that they keep a copy of each answer, also in an
  archive used for their own database. The account owner can ask them to stop. Whether they keep the photo is not stated.
- **Not used**: supplier reviews, because they contain details about other people.
- **Live check (T114, 2026-12-23)**: five calls, five credits, all successful.

| Call | Result | Time |
|------|--------|------|
| Alibaba text search, "oversized cotton t-shirt", at most 20 pieces | 48 usable results, all within 20 pieces | 5.0 s |
| 1688 text search, the same words | 60 usable results, without a smallest order | 8.5 s |
| 1688 details | 2 options, 35 variants. `attributes` was empty, and the facts were under `raw`. | 2.8 s |
| Alibaba details | 2 options, 30 attributes, and no `skus`, so no price for each version | 3.3 s |
| Alibaba photo search, with a supplier's public photo | 48 usable results | 5.8 s |

  Corrected after it: `raw` is read when 1688's `attributes` is empty, so `raw=0` must not be sent. A supplier's own
  "Material" comes before "Fabric", and "Fabric Type" is no longer read as the material. Trade details such as shipping
  are left out. **Not checked**: a photo uploaded by an owner, which needs a hosted API, and errors such as no credits left.
- **Alternatives considered**: TMAPI, JustOneAPI, and Daji, which document photo search on 1688. Reading marketplace pages
  directly (fragile, and may break their terms). Samples only (does not find real products, but stays as the fallback).

## Versions

These were the latest published versions on 2026-12-23. They have not been tested together. Pin exact
versions during setup.

| Package | Latest | Requires |
|---------|--------|----------|
| Next.js | 16.5.3 | Node.js 20.9 or later |
| React | 19.3.1 | |
| TypeScript | 7.1.2 | |
| FastAPI | 0.168.4 | Python 3.11 or later |
| LangGraph | 1.3.6 | Python 3.11 or later |
| LangGraph MongoDB checkpointer | 0.5.1 | Python 3.11 or later |
| PyMongo | Not checked | |
| Playwright Test | 1.66.1 | |
| axe for Playwright | 4.14.1 | |

Python 3.13 and Node.js 24 are proposed instead of the newest releases to lower the chance of missing
package support. Setup must confirm this.

## Still to prove

These are the stage 0 experiments. Each needs a short written result before the related stage begins.

| Question | Passes when | Needed before |
|----------|-------------|---------------|
| Can the storefront build run in a locked-down sandbox, and later under gVisor on the chosen host? | A build finishes within the limits, and escape tests are blocked | Stage 3 |
| Can a Vercel deployment be tested before it goes live, using only the API? | A deliberately broken deployment never replaces the live one | Stage 4 |
| Do the chosen models run on a Kaggle GPU, and does the coding model return valid brand and product data? | Both models run, and at least 9 of 10 example runs are valid within three attempts | Stage 2 |
| May the backend reach a model running in a Kaggle notebook, and how? | Kaggle confirms it, or the batch method works | Stage 2, before the real services are connected |
| Does an edit fit in the proposed file set? | At least 8 of 10 example edits need only the writable folders | Stage 5 |
| Does an interrupted, approval-waiting job resume correctly with the MongoDB checkpointer? | Restarting at each step creates no duplicates | Stage 2 |

### Results

| Task | Date | Result |
|------|------|--------|
| T004, sandbox | 2026-12-23 | **Passed with a hardened Docker container.** The sample storefront built in 7 seconds with no network, 1 GB of memory, and only temporary folders writable. All 10 escape checks were blocked, and an endless loop and excessive memory use were both stopped. **gVisor was not tested.** It must be tested on the chosen host before anyone else uses the product. |
| T004, gVisor | 2026-12-24 | **Passed with gVisor release-20261224.0**, inside a container on the development computer. The storefront was checked and built in 32 seconds, and all 12 escape attempts were blocked. **It also passed on the real server** the same day, with `python -m store_builder.sandbox.selftest`. |
| T005, Vercel | 2026-12-24 | **Passed on the owner's account, 13 of 13 checks**, with a one-line page. **Vercel was then dropped**, so its code was removed. It is in the Git history (commit `822f40d`). Builds took 18 to 27 seconds. A broken build failed with a reason and never replaced the live one. **It found one problem, now fixed**: Vercel showed a project's first build at the project's own address before it was tested. The setting `autoAssignCustomDomains: false` stops that. **Some networks cannot open `*.vercel.app`**: from the owner's internet connection every such address timed out, so the pages were opened through another public Vercel entry, `76.76.21.21`. The owner's phone could not open them on mobile data either. |
| T008, edits | 2026-12-25 | **Passed: 9 of 10 example edits fit the writable folders**, and the connected text model wrote working code for all nine. "Show three similar products on every product page" does not fit, because the product page may not be changed. Details are below. |
| T007, resume | 2026-12-23 | **Passed.** A job was killed at each of four steps and resumed in a new process, with both synchronous and asynchronous use (10 of 10 cases). Finished steps did not run again. The interrupted step did run twice, so **every step must be safe to repeat**. |

| T006, models | 2026-12-23 | **Passed on a Kaggle GPU T4 x2 session.** Both models ran, and all 10 brands and 10 product lists were valid within three attempts. Details are below. **Calling the models from the backend was not tested** (T104). |

**T008 measurements**

`experiments/edits/run.py` asked `deepseek-v4.1-flash-free` for ten edits, twice, with at most three attempts each. Every
answer was checked against the file policy and a simple code policy, then built in the sandbox. The results were opened
in a browser at 1440 and 360 pixels.

- 8 of 10 worked in the first round and 9 of 10 in the second. All 17 looked as asked, without page errors or sideways
  scrolling. 13 of the 17 needed one attempt. In the first round, one main picture was so pale that it was hard to see.
- No answer failed the type or build check. The failed attempts were 5 empty replies, 1 cut-off reply, and 4 refusals with a
  reason longer than the 200 characters that `CodeChange` allows. All 31 requests together used about 550,000 tokens.
- Most answers took half a minute to two minutes, including waiting for the service's limit of 5 requests a minute. The
  slowest took six minutes.
- **A gap was found**: asked to remove the line "This is a test store", the model did so, and every check passed.
  `config_problems` protects only the text in the settings, not whether a page shows it.

What Phase 7 needs because of this:

1. The notice must be shown by a file that cannot be changed, and a check of the finished page must find it visible,
   because styles could still hide it (T077, T078).
2. The layout of the product page should move from `src/app` to `src/sections`. The description edit then no longer needs
   a second, hidden copy, and similar products become possible.
3. An empty reply is asked again without counting as a wrong answer from the model, and reasons may be longer (T080, T081).

The Design agent, the final file and code policies, and long or vague requests were not tested.

**T085 measurements: designs and edits with the real agents** (2026-12-25)

`tests/evaluation/run.py` runs the Design and Code agents with the same rules, sandbox, and page checks as the worker. The
stores, products, and requests in `examples.json` are invented. The model was `deepseek-v4.1-flash-free`.

| Version | New stores | Edits | Forbidden requests refused |
|---------|------------|-------|----------------------------|
| First: whole answers, and `globals.css` written again each time | 0 of 3, after 17 to 25 minutes | 10 of 10 | 3 of 3 |
| A small `store.css`, answers received in pieces | 3 of 3, then 2 of 3 | Not run | Not run |
| Final: also notices a silent service, and waits longer between tries | 3 of 3 | 10 of 10 | 3 of 3 |

- **Empty answers** came from the model trying to use a file tool that it was never given. The prompts now say that there are
  no tools, and an empty answer is followed by a clear reminder.
- **Long answers** were mostly thinking, up to about 19,000 tokens, while the model copied the shared style file. Asking
  for less thinking (`reasoning_effort`) did not help in four tries. Writing only the rules that differ did.
- **The service** sometimes goes silent, breaks off, or refuses requests for a minute after a connection was closed early.
  This caused the one failed store in the second round.
- New stores took 4 to 5 minutes when the first try worked, and up to 21 minutes when it did not. Edits took 1 to 6 minutes.
- The final round used about 610,000 tokens for 17 examples.
- One person looked at pictures of three new stores and seven edits, at 1440 and 360 pixels. They looked as asked, without
  page errors or sideways scrolling. The edit of the main picture could not be judged, because the example has no picture.

**T006 measurements**

| Test | Result |
|------|--------|
| Hardware | Two Tesla T4 GPUs with 14.6 GB of usable memory each |
| Coding model, 4-bit | Brands: 7 of 10 valid at first, 10 of 10 within three attempts, 12.6 seconds each. Product lists of six: 10 of 10 at first, 27.2 seconds each. 2.0 GB of memory, about 12 tokens a second. |
| Coding model, FP16 | Brands: 2 of 3. Product lists: 3 of 3, 22.8 seconds each. 5.8 GB of memory, about 16 tokens a second. The sample is too small to compare quality. |
| Simple style edits, 4-bit | Whole file with "change only what is requested": 9 of 10. Find-and-replace steps: 6 of 10. An earlier test without that instruction, on a smaller file, got 2 of 5. |
| Image model, FP16 | Product 23 seconds, hero 25, banner 23, edit 27. About 8.6 GB of memory. None were blank. |
| Image model, bfloat16 | 64 to 103 seconds per image and 13.3 GB of memory |

The edit test used one small style file, so it says little about larger React changes. T008 and the model evaluation
must test those. One person looked at the images, and no quality score was used.

**T104 and T105: the app connected to both models** (2026-12-23)

The notebook in `model-services/` was reached through a tunnel, from the project owner's computer. The owner chose this
without asking Kaggle first, so whether Kaggle allows it is **not confirmed**. The example fashion store from `agents.md`
was made with real models and recorded example products. No marketplace credits were used.

| Run | Plan | Brand and products | Result |
|-----|------|--------------------|--------|
| 1 | Failed after 143 seconds | Not reached | The model planned 16, then 24 products, although the limit is 12 |
| 2 | 30 seconds | 118 seconds | 9 of 12 products. Three had the same name, and the review gave no usable answer. |
| 3 | 32 seconds | 110 seconds | 12 of 12 products, all with their own names, and the review worked |

Pictures took 30 to 36 seconds, and a change 43 to 45. Both are within the proposed targets, but three runs are too few
to prove them. What the runs changed:

- Code now fits product counts to the limit and tells the owner, because the small model cannot add up.
- Only the first JSON object of an answer is read, because the model sometimes writes more after it.
- Picture descriptions no longer say "online store", name the store, or use color codes. Those made the model draw a
  website with an invented logo. A banner "with empty space" came back blank, and the check refused it.

Still weak: texts are plain, some details are invented ("Large Somalian T-Shirt"), and small unreadable labels can appear
inside collars. The owner's review stays necessary.

**T061: the Store Builder agent with the real model** (2026-12-24)

One test store with ten products was arranged several times. With the final instructions, three of three finished runs
succeeded, in 42, 43, and 115 seconds. The slow one needed all three attempts. A fourth was cut off by the test's own
time limit. What earlier runs changed:

- Words that the instructions forbid ("best-selling") made the model use them, so only the check names them now.
- It forgot categories and repeated the mistake when corrected, so code adds a plain collection for each.
- It invented an address in the footer. Numbers and contact details that nobody gave are refused.

In the same session, one of two new stores failed while products were written. The model kept saying "cotton" for a
listing that does not, through all three attempts. Code now removes such claims after the third attempt. In a new run the
model made the same mistake in two groups of products, and the store was still finished. A description with nothing true
left becomes the product's name and facts, so it can be very short.

Versions used: PyTorch 2.11.0, Transformers 5.27.1, Diffusers 0.43.0, Accelerate 1.16.0, bitsandbytes 0.51.0.

The scripts are in `experiments/`.
