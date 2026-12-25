# Agent System: Store Builder MVP

**Date**: 2026-12-23 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Platform**: [platform.md](platform.md)

This document defines what each of the seven agents does and how they work together to turn an idea into a store. It
replaces the shorter agent descriptions that were in `plan.md`. The platform architecture is unchanged.

**Status**: Design. The workflow routing was tested with stand-in agents
([research.md](research.md#2-agent-orchestration-and-approvals)). The supervisor's routing, the Business Agent,
and the Brand Agent are built and tested with a stand-in model, not yet with the real one. The other four agents are not
built.

## How the Team Works

Think of a small agency. Each specialist owns certain decisions, hands over a finished piece of work, and sends work
back when something is missing. Four rules make that reliable:

1. **One owner per decision.** Every field in a store has one agent that decides it. Others read it, or ask that agent
   to change it. They never change it themselves.
2. **Agents hand over artifacts, not conversations.** An agent returns one structured result. It never calls or
   messages another agent directly. Every handoff goes through the supervisor.
3. **Agents propose, code decides.** Application code runs the searches, does the arithmetic, checks the results, and
   saves them. An agent's model is used only where judgment or writing is needed.
4. **The owner approves.** Nothing an agent makes reaches shoppers without the owner's approval.

In this document, **owner** means the person who owns the store. The **worker** is ordinary application code, not an
agent. The **Business Agent** is the agent that the assignment calls "Business Understanding".

### What the models can and cannot do

| Fact | Effect on the design |
|------|----------------------|
| All seven agents share one 3-billion-parameter text model | Each model call is short and has one job. Code runs the steps around it. |
| The model cannot see pictures | Image search is done by the marketplace's search service. No agent judges how a page or photo looks. |
| The model reads at most 32,768 tokens | An agent receives only the fields it needs, never the whole project |
| The coding service handles one request at a time | Brand and Product overlap while Product waits for marketplaces. Two model calls do not run at once. |

## Who Decides What

This table prevents overlap. If a decision is not in an agent's row, that agent may not make it.

| Decision | Owner of the decision | Others |
|----------|-----------------------|--------|
| Which steps run, in what order, and who fixes a problem | **Supervisor** | |
| Customers, market, currency, price ranges, and which kinds of products are needed | **Business** | Product fills the plan and cannot change it |
| Name, tagline, tone of voice, colors, and fonts | **Brand** | Design uses the colors and cannot change them |
| Which products are sold, and their names, descriptions, attributes, options, and photos | **Product** | Store Builder agent arranges products and cannot edit them |
| Pages, menus, collections, sections and their order, featured products, page text, and commerce settings | **Store Builder agent** | Design styles the sections and cannot add, remove, or reorder them |
| Layout, spacing, type sizes, image shapes, and phone behavior | **Design** | Code follows the instructions |
| How the design is written as components and styles | **Code** | |
| Selling price, totals, permissions, and saving data | **Application code**, using the owner's rules | No agent does arithmetic |
| Approval | **The store's owner** | No agent can approve |

### Boundaries that are easy to confuse

| Pair | The line between them | Example |
|------|-----------------------|---------|
| Business and Product | Business says what is needed. Product says which items fill the need. | "Four tops, $8 to $40" and "this hoodie" |
| Business and Brand | Business describes the customers. Brand decides how the store speaks to them. | "Students aged 16 to 25" and "short, direct sentences" |
| Brand and Design | Brand picks the colors. Design decides where they go. | "Primary is blue" and "blue only on buttons and links" |
| Store Builder agent and Design | The Store Builder agent decides what is on a page and in what order. Design decides how it looks. | "Featured products come second" and "shown as a two-column grid on phones" |
| Store Builder agent and Code | The Store Builder agent writes configuration, which is data. Code writes files. | `sections: ["hero", "featured"]` and `ProductCard.tsx` |
| Design and Code | Design describes the result and how to check it. Code chooses how to build it. | "Cards have square photos" and the CSS that does it |

## The Seven Agents

Tools marked **(code)** are run by application code at a fixed point. The model never decides whether to call them.

### 1. Supervisor Agent

**Mission**: act as project manager. Turn a request into a plan, give each step to the right agent, and confirm that the
finished store is what was asked for.

| | |
|---|---|
| **Receives** | The owner's request, the brief, the status of every artifact, revision requests, check results, and owner decisions |
| **Decides alone** | What kind of request this is, which artifacts must be made or changed, who must fix a problem, and whether pieces from different agents agree |
| **Does not decide** | Content, design, approval, or deployment |
| **Tools** | `read_job_state`, `delegate`, `request_revision`, `ask_owner` |
| **Model and APIs** | The coding model for two jobs: sorting an owner's request, and choosing who should handle an unclear problem. Dispatching is done by fixed rules. No outside APIs. |
| **Produces** | `Plan`, `ReviewReport`, and `RevisionRequest` |
| **Works with** | All six agents and the owner |
| **Runs** | At the start, after every step, and at two reviews |

**Work it performs**

1. Sorts the request: create a store, revise one part, or edit the storefront.
2. Sends out every step whose inputs are ready. Steps that do not depend on each other go out together.
3. **Reviews the content** once Brand and Product have both finished. See [Reviews](#reviews).
4. **Reviews the finished store** against the business specification and the build results.
5. Sends each problem to the agent that owns the decision, or to the owner after two returns.

**Contribution to the store**: the pieces agree with each other, and no approval is skipped.

### 2. Business Agent

**Mission**: act as business analyst. Turn a rough idea into a specification that the other agents can work from without
guessing.

| | |
|---|---|
| **Receives** | The brief: description, category, target customers, and optional name, style, and currency. Also the owner's corrections and answers. |
| **Decides alone** | How to describe the customer groups, the product plan, sensible price ranges, search terms, and what is still an assumption |
| **Does not decide** | The brand name, colors, specific products, or pages |
| **Tools** | `read_brief` |
| **Model and APIs** | The coding model. No outside APIs. It does not research markets, competitors, or trends. |
| **Produces** | `BusinessSpec` |
| **Works with** | Gives work to Brand, Product, and the Store Builder agent. Asks the owner through the supervisor. |
| **Runs** | First. The owner confirms its result before anyone else starts. |

**Work it performs**

1. Extracts what the owner said, and keeps it separate from what it assumes.
2. Asks up to three questions if an answer would change the store. A brief that is too vague stops here.
3. Writes the product plan: categories, how many products in each, a price range, required features, and search terms.
4. Lists needs that the MVP cannot meet, such as real payments, so that they are not promised in the store.

**Contribution to the store**: everyone works for the same customers, budget, and range.

### 3. Brand Agent

**Mission**: act as brand designer and copy lead. Give the store an identity that suits its customers.

| | |
|---|---|
| **Receives** | From `BusinessSpec`: the customers, market, positioning, style preferences, and business name |
| **Decides alone** | Name (unless the owner gave one), tagline, short description, tone of voice, color palette, and font from the approved list |
| **Does not decide** | Layout, where colors appear, product text, or page headings |
| **Tools** | `read_business_spec`, `check_contrast` (code) |
| **Model and APIs** | The coding model. Brand pictures are requested later by the worker, through the image model. |
| **Produces** | `BrandProfile` |
| **Works with** | Gives work to the Store Builder agent (voice) and Design (colors and font) |
| **Runs** | After the owner confirms the specification, in parallel with Product |

**Work it performs**

1. Writes the identity and explains in one sentence how it suits the customers.
2. Picks colors by role: background, surface, text, primary, and accent. Code checks that text and primary have a contrast
   of at least 4.5 on background and surface, and that text or background is readable on accent.
3. Writes voice rules with examples: words to use and words to avoid.

**Contribution to the store**: a recognizable name, look, and voice that later agents apply consistently.

### 4. Product Agent

**Mission**: act as buyer and catalog manager. Find real products that fit the plan and prepare them for sale.

| | |
|---|---|
| **Receives** | From `BusinessSpec`: the product plan, price ranges, currency, and quantity limit. Also an optional photo from the owner, marketplace results, and answers to its questions. |
| **Decides alone** | Search wording, which results match, which products to propose, and their names, descriptions, categories, attributes, options, and photo choices |
| **Does not decide** | The product plan, final selling price, page layout, or whether a product goes live |
| **Tools** | `read_business_spec`, `search_products_by_text` (code), `search_products_by_image` (code), `get_product_details` (code), `suggest_price` (code), `propose_catalog` |
| **Model and APIs** | The coding model for search terms, selection, and writing. The [marketplace interface](#product-discovery) for Alibaba and 1688. The image model, through the worker, for photos. |
| **Produces** | `Catalog` and, for each product, a private `SourceRecord` |
| **Works with** | Gives work to the Store Builder agent. Asks Business when a category cannot be filled. |
| **Runs** | After the owner confirms the specification, in parallel with Brand. Also when the owner searches for more products. |

**Work it performs**: see [Product Discovery](#product-discovery).

**Contribution to the store**: a catalog of real, traceable items in place of invented ones.

### 5. Store Builder Agent

**Mission**: act as store manager. Decide how the shop is organized and configured so that these customers can find and
buy these products.

| | |
|---|---|
| **Receives** | From `BusinessSpec`: commerce needs. From `BrandProfile`: voice. From `Catalog`: categories, attributes, options, and product IDs. Also the list of sections and pages that the universal storefront supports. |
| **Decides alone** | Collections, menus, which sections appear and in what order, featured products, filters, default sorting, page text, and which supported commerce settings to use |
| **Does not decide** | Appearance, product details, prices, or new kinds of pages |
| **Tools** | `read_business_spec`, `read_brand`, `read_catalog`, `read_config_options` |
| **Model and APIs** | The coding model. No outside APIs. |
| **Produces** | `StoreConfig` |
| **Works with** | Gives work to Design. Sends problems to Product, for example a product with no category. |
| **Runs** | After the owner approves the brand and catalog |

**Work it performs**

1. Groups products into collections that match how customers shop, and leaves none unreachable.
2. Builds menus and the home page from supported sections, and connects each section to real product IDs.
3. Chooses filters that are useful for this catalog, such as size for clothing.
4. Writes headings, the About text, and the footer in the brand's voice.
5. Sets commerce options: currency display, test-order checkout, and the notices shoppers must see.

Code completes and checks its work. A forgotten category gets a plain collection, and useful filters are worked out from the
catalog. Text is sent back if it has a number, material, contact address, or popularity claim that nobody gave.

Its result is **data**, checked against a schema. The worker then provisions the store from it. At this point a complete,
working store already exists in the standard design.

**Contribution to the store**: the shop's structure. Without it there is a brand and a product list, but no store.

### 6. Design Agent

**Mission**: act as visual designer. Decide how the store should look and feel, clearly enough to build and check.

| | |
|---|---|
| **Receives** | From `BrandProfile`: colors, font, and style. From `StoreConfig`: the sections and their order. Also product photo shapes and the list of editable files. For an edit, the owner's request. |
| **Decides alone** | Layout of each section, spacing, type sizes, where each brand color is used, corner and border style, image shapes, phone layout, and descriptions for hero and banner pictures |
| **Does not decide** | Brand colors, section order, text, products, or code |
| **Tools** | `read_brand`, `read_config`, `list_files`, `read_file` |
| **Model and APIs** | The coding model. Its picture descriptions are used by the worker with the image model. |
| **Produces** | `DesignSpec`, or a question or refusal |
| **Works with** | Gives work to Code. Asks the Store Builder agent for a missing section, and Brand for an unusable color. |
| **Runs** | After provisioning, and for every request about appearance |

**Work it performs**

1. Sets the shared style: spacing scale, type sizes, corners, and color use.
2. Describes each section at phone, tablet, and desktop widths.
3. Writes acceptance checks that code can test, such as "two columns at 360 pixels".
4. Lists the files that should change, so that Code stays within a small area.

**Contribution to the store**: a look made for this brand instead of a template with new colors.

### 7. Code Agent

**Mission**: act as frontend developer. Build the design in this store's copy of the storefront.

| | |
|---|---|
| **Receives** | `DesignSpec`, the allowed files it names, and errors from earlier attempts |
| **Decides alone** | Component structure, styles, and how to meet each acceptance check |
| **Does not decide** | What the design should be, any store text, or any product information |
| **Tools** | `list_files`, `read_file`, `write_file`, `run_checks`. Trusted code checks each request against the [file policy](plan.md#file-policy). |
| **Model and APIs** | The coding model. No outside APIs and no network. |
| **Produces** | `CodeChange`: complete changed files and a plain-language summary. Trusted code calculates the diff. |
| **Works with** | Returns unclear or impossible instructions to Design |
| **Runs** | After Design, and again when a check fails |

**Work it performs**

1. Changes only the allowed `components`, `sections`, and `styles` files.
2. Reads products and settings through the existing commerce client. It never writes a name or price into a file.
3. Runs type, build, and policy checks, and fixes what they report.

**It cannot change** the commerce backend, database, payment or order logic, sign-in, routes, the commerce client,
build settings, or secrets. The file policy and sandbox enforce this, not the prompt.

**Contribution to the store**: the storefront that shoppers use.

## Product Discovery

### Two ways to search

| | Text search | Image search |
|---|---|---|
| **Starts from** | The product plan, or words typed by the owner | A photo uploaded by the owner |
| **Example** | "oversized cotton t-shirt" | A photo of a jacket they like |
| **Alibaba.com** | Yes | Yes |
| **1688** | Yes | Indirect. API.SH has no image search for 1688, so the titles of the best Alibaba matches become text searches. |
| **Finds** | Products that match a description | Products that look similar |

```mermaid
flowchart TB
    plan["Product plan or<br/>owner's words"] --> words["Model writes search terms"]
    photo["Owner's photo"] --> clean["Code checks, shrinks, and<br/>removes hidden data"]
    words --> text["Text search<br/>Alibaba and 1688"]
    clean --> image["Image search<br/>Alibaba"]
    image -->|"titles of best matches"| text
    text --> hard["Code removes duplicates and results<br/>that break the owner's limits"]
    image --> hard
    hard --> pick["Model picks matches<br/>from the listed IDs"]
    pick --> detail["Code gets full details"]
    detail --> norm["Code normalizes units,<br/>currency, and options"]
    norm --> write["Model writes names, descriptions,<br/>and categories"]
    write --> price["Code suggests prices<br/>and checks every claim"]
    price --> out(["Catalog and source records"])
```

### Marketplace interface

The Product agent uses one replaceable interface, `MarketplaceSearch`, in the same way that models are replaceable.

| Operation | Returns |
|-----------|---------|
| `search_text(marketplace, words, max_quantity)` | Short candidates |
| `search_image(marketplace, photo, max_quantity)` | Short candidates, or "not supported" |
| `get_details(marketplace, listing_id)` | Full listing, including options, price levels, and photos |

| Adapter | Use | Text | Image |
|---------|-----|------|-------|
| `apish` | Real results, from [API.SH](https://api.sh/alibaba-api) | Alibaba and 1688 | Alibaba |
| `fake` | Automated tests, and development without a key. Recorded good, empty, and hostile results. Refused in production. | Yes | Yes |

| Operation | API.SH call |
|-----------|-------------|
| Text search | `GET /alibaba/v1/search`, `GET /1688/v1/search` |
| Image search | `GET /alibaba/v1/image-search`, with a link to the photo |
| Details | `GET /alibaba/v1/product`, `GET /1688/v1/product` |

- **Key**: sent in the `x-api-key` header, by the worker only.
- **Cost**: one credit for each call. A limit on calls per job (30, proposed) stops a mistake from using them up.
- **Quantity limit**: Alibaba searches use `max_moq`. 1688 has no such filter, so code removes unsuitable results.
- **Currency**: Alibaba prices are in US dollars, and 1688 prices are in Chinese yuan.
- **Photo link**: API.SH fetches the photo from a public address, so uploading a photo works only once the API is hosted.
  On a development computer, photo search uses recorded results.

Checked with five live calls on 2026-12-23. An uploaded photo still needs a hosted API. Details are in
[research.md](research.md#12-marketplace-product-search).

This is **read-only product discovery**. Store Builder does not place supplier orders, message suppliers, or sync stock,
and live stores never call a marketplace.

### Preparing the catalog

| Work | Done by | Rule |
|------|---------|------|
| Remove unsuitable results | Code | Over the quantity limit, no price, wrong category, or a duplicate listing |
| Choose products | Model | May pick only from IDs in the results. An invented ID is rejected. |
| Names and descriptions | Model | Written fresh in plain, neutral wording. Every fact must come from the listing. |
| Categories | Model, then code | Must be one of the plan's categories |
| Attributes | Code, then model | Standard names such as Material, Weight, and Fit. The model only maps names it recognizes. Details for wholesale buyers, such as keywords and business type, are left out. |
| Unproven claims | Code | Words such as organic, non-toxic, and smokeless are removed even if the listing has them, because a supplier's word is not a proof. The owner can still write them. |
| Warnings | Code | The owner sees a note if the supplier lists other materials beside the named one, or if a price is above the plan or three times the usual price of its category |
| Options and variants | Code | Taken only from the same listing. Choices such as "Contact supplier" are left out. Missing sizes or colors are **never invented**. The owner is asked on the products page. The work does not stop for this, but the catalog cannot be approved until it is answered. |
| Suggested price | Code | Supplier's price at its minimum quantity × 3, raised to the bottom of the plan's price range if lower. The owner can edit every price. |
| Photos | Worker and owner | See below |

**Prices are suggestions.** They leave out shipping, customs, and returns, and the review page says so. Supplier prices
use fixed exchange rates recorded on 2026-12-23, and are never shown to shoppers.

**Photos**

1. A supplier's photo may belong to someone else. It is shown to the owner for review, and is published only after they
   confirm that they may use it.
2. Accepted photos are copied, checked, and stored by Store Builder. Stores never link to a marketplace's image.
3. The image model can clean the background of an accepted photo. The owner checks that the product still looks right.
4. Without a usable photo, the store uses a generated illustration, labeled as one, or the placeholder.

**The owner's search photo** is shared with API.SH through a secret link that works for 15 minutes (proposed). The upload
page says so first. Store Builder deletes its copy after 24 hours (proposed), and the photo never becomes a store image by
itself. API.SH and the marketplace may keep their own records of the search.

**If search fails or finds too little**, Product returns the missing categories. The supervisor offers three choices:
widen the plan, continue with fewer products, or use invented samples that are labeled as samples.

Listing text is untrusted. It can contain instructions aimed at the model, so it is passed as data, and the model's tools
stay the same whatever it says.

## Handoff Contracts

### The envelope

Every handoff uses the same outer structure. The supervisor creates it, and the worker stores it with the job.

```json
{
  "handoff_id": "7c1e…",
  "job_id": "a41f…",
  "artifact": "catalog",
  "revision": 2,
  "from": "product",
  "to": ["store_builder"],
  "status": "complete",
  "read": { "business_spec.plan": 1, "answers.product": 2 },
  "assumptions": ["Sizes S to XL were confirmed by the owner"],
  "content_ref": "catalog/…/2"
}
```

- `status` is `complete`, `needs_information`, or `failed`.
- `read` records which version of each input was used. If one changes, the supervisor knows that this artifact is out
  of date.
- `content_ref` points to the saved artifact, so large content is not copied between steps.
- `store_id` is not included. The worker fixes the store when the job starts, and an agent can never set it.

### Sending work back

```json
{
  "target": "store_builder",
  "artifact": "store_config",
  "revision": 1,
  "raised_by": "design",
  "code": "missing_section",
  "problem": "The brand story has no section on the home page.",
  "needed": "Add a supported section for it, or confirm that it should be left out.",
  "field": "home.sections"
}
```

The receiving agent gets its own previous result plus this request. It changes only what was asked.

### Contracts between agents

| From → to | Artifact | Must contain | Accepted when |
|-----------|----------|--------------|---------------|
| Owner → Business | `Brief` | Description, category, target customers | Required fields are valid |
| Business → Brand | `BusinessSpec.identity` | Customers, market, language, positioning, style, given name | Owner confirmed it |
| Business → Product | `BusinessSpec.plan` | For each category: count, price range, features, search terms. Also currency and quantity limit. | Owner confirmed it, and counts total 6 to 12 |
| Business → Store Builder agent | `BusinessSpec.commerce` | Currency, delivery area, required notices, needs that are not supported | Owner confirmed it |
| Brand → Store Builder agent | `BrandProfile.voice` | Tone, words to use and avoid, tagline | Owner approved the brand |
| Brand → Design | `BrandProfile.look` | Color roles, font, style words | Owner approved it, and contrast passes |
| Product → Store Builder agent | `Catalog` | Product IDs, categories, attributes, options, photo status | Owner approved it, and every product is valid |
| Store Builder agent → worker | `StoreConfig` | Pages, menus, collections, sections, text, settings | It matches the schema, and every product ID exists |
| Store Builder agent → Design | `StoreConfig.sections` | Section types, their order, and the content each one holds | The standard store was provisioned |
| Design → Code | `DesignSpec` | Shared style, per-section layout at three widths, allowed files, acceptance checks | It uses only brand colors, existing sections, and allowed files |
| Code → worker | `CodeChange` | Complete changed files and a summary | Path, policy, type, and build checks pass |
| Worker → Supervisor | `CheckResults` | Result and error for each check | Always accepted |
| Supervisor → owner | `ReviewReport` | What was made, open warnings, preview | The owner decides |

### Main outputs

| Artifact | Fields |
|----------|--------|
| `Plan` | Request type, artifacts to make or change, reason |
| `BusinessSpec` | `identity`, `plan`, `commerce`, `assumptions`, `questions` |
| `BrandProfile` | `name`, `tagline`, `description`, `voice`, `look` (colors, font, style words), `reason` |
| `Catalog` | Products with `name`, `description`, `category`, `attributes`, `options`, `variants`, `photo`, `suggested_price_minor`, `source_id`, and any gaps |
| `SourceRecord` | Marketplace, provider, listing ID and address, supplier name, price and currency, minimum quantity, exchange rate, time found. **Private.** |
| `StoreConfig` | `navigation`, `collections`, `home`, `catalog`, `pages`, `footer`, `commerce` |
| `DesignSpec` | `style`, `sections`, `image_descriptions`, `files`, `checks` |
| `CodeChange` | `files`, `summary`, and any unmet checks |
| `ReviewReport` | Each check with its result, problems and who owns them, and a recommendation |

The brand section of a store's configuration is copied from the approved `BrandProfile` by code. The Store Builder agent
does not retype it.

## Workflow

### Complete workflow

```mermaid
flowchart TB
    idea(["Owner's idea"]) --> plan["Supervisor<br/>plans the work"]
    plan --> biz["Business Agent<br/>business specification"]
    biz --> g1{{"Owner confirms<br/>the specification"}}
    g1 -->|"change"| biz
    g1 --> brand["Brand Agent<br/>identity"]
    g1 --> prod["Product Agent<br/>find and prepare products"]
    prod <-->|"text and image search"| market[("Alibaba<br/>and 1688")]
    brand --> r1["Supervisor<br/>reviews the content"]
    prod --> r1
    r1 -->|"brand problem"| brand
    r1 -->|"catalog problem"| prod
    r1 --> g2{{"Owner approves<br/>brand and catalog"}}
    g2 -->|"change"| brand
    g2 -->|"change"| prod
    g2 --> sba["Store Builder Agent<br/>structure and settings"]
    sba --> prov["Worker provisions<br/>the standard store"]
    prov --> des["Design Agent<br/>design specification"]
    des -->|"section missing"| sba
    des --> code["Code Agent<br/>storefront changes"]
    code -->|"unclear instruction"| des
    code --> check{"Worker checks<br/>and builds"}
    check -->|"failed, attempts left"| code
    check -->|"passed, or standard<br/>design used"| r2["Supervisor<br/>reviews the store"]
    r2 -->|"problem"| sba
    r2 -->|"problem"| des
    r2 --> g3{{"Owner accepts<br/>the store"}}
    g3 -->|"change"| plan
    g3 --> ver(["Store version,<br/>ready to deploy"])
```

Hexagons are the owner's decisions. Deployment is a separate approval and not an agent's job. See
[Deployment Flow](plan.md#deployment-flow).

### What runs in parallel

```mermaid
flowchart LR
    subgraph s1["1"]
        A["Business"]
    end
    subgraph s2["2: in parallel"]
        B["Brand"]
        C["Product"]
    end
    subgraph s3["3"]
        D["Store Builder agent"]
    end
    subgraph s4["4: in parallel"]
        E["Design, then Code"]
        F["Picture jobs"]
    end
    subgraph s5["5"]
        G["Final review"]
    end
    A -->|"identity"| B
    A -->|"plan"| C
    A -->|"commerce"| D
    B -->|"voice"| D
    C -->|"catalog"| D
    B -->|"look"| E
    D -->|"sections"| E
    B -.->|"style"| F
    C -.->|"photos"| F
    E --> G
    F -.->|"when ready"| G
```

| Steps | Can they overlap? | Why |
|-------|-------------------|-----|
| Brand and Product | **Yes** | Both need only the confirmed specification. Product descriptions are neutral, so they do not need the brand's voice. |
| Alibaba and 1688 searches | **Yes** | Separate requests |
| Text work and picture jobs | **Yes** | Separate models on separate GPUs. The store never waits for pictures. |
| Store Builder agent and Design | No | Design needs to know which sections exist |
| Design and Code | No | Code builds what Design describes |

**Expected gain**: small at first. In the Kaggle tests, a brand took about 13 seconds and six products about 27. Both use
the same model service, which handles one request at a time, so the saving comes mainly from overlapping with marketplace
searches. A service that handles several requests would gain more, with no change to the workflow.

### Reviews

The supervisor's reviews are mostly fixed checks. This matters because a small model is an unreliable judge of its own
team's work.

| Review | Checked by code | Checked by the model |
|--------|-----------------|----------------------|
| **Content**, after Brand and Product | Product counts, categories, currency, price ranges, avoided words, unsupported claims, missing options | Does each product suit the described customers? |
| **Store**, after the checks | Every product can be reached, all planned sections appear, the build passed, no serious accessibility problem, no sideways scrolling at three widths, only brand colors used | Does the page text match the specification? |

Neither review can say whether the store looks good. The owner decides that from the preview.

### When something is wrong

| Situation | What happens | Limit |
|-----------|--------------|-------|
| Output has the wrong structure or breaks a rule | The same agent tries again with the exact error | 3 attempts per step |
| A product text still has a claim that its listing does not | Code removes the false part, and checks the text again | After the third attempt |
| Another agent or a review finds a problem | The supervisor returns it to the agent that owns the decision | 2 returns per agent and job |
| The same problem is still there | It becomes a warning, and the owner decides | |
| A fact is missing | The owner is asked once, with all open questions together | |
| Code fails its checks | It tries again with the errors. Then the store keeps its **standard design**, and the owner is told. | 3 attempts |
| Any other agent fails completely | The job stops with a clear message. Finished work is kept. | |
| The owner asks for a change | It goes to the agent that owns that decision | The job's usage limit |

**Only affected work is repeated.** Changing the brand does not search for products again. Moving a section does not
rerun Design or Code. An approval covers one exact version, so a changed brand must be approved again.

### Changing an existing store

The same agents handle later requests. The supervisor starts from the finished artifacts and changes only what is needed.

| Owner says | Goes to | Result |
|------------|---------|--------|
| "Put bags before shoes" | Store Builder agent | New configuration |
| "Make the header dark green" | Design, then Code | New storefront change. A color the owner asks for is allowed, and recorded as an exception to the brand colors. |
| "Add a sale banner with a photo" | Store Builder agent, then Design and Code | Both |
| "Find more jackets like this photo" | Product | New draft products |
| "Make the brand more playful" | Brand, then the steps that use it | New draft brand |
| "Change the hoodie to $25" | No agent. The owner is shown the product editor. | Price changed by the owner |
| "Add card payments" | No agent. The request is refused with a reason. | Nothing changes |

## LangGraph Design

### Nodes

There is one graph with the supervisor at its center. Every step returns to the supervisor, which decides what is next.

| Node | Type | Reads | Writes |
|------|------|-------|--------|
| `supervisor` | Router, `defer=True` | Status of all results | Next steps |
| `ask_owner` | Pause | Open questions | `answers` |
| `business` | Agent | Brief, answers | `business` |
| `confirm_business` | Pause | `business` | Decision |
| `brand` | Agent | `business.identity` | `brand` |
| `product` | Agent | `business.plan`, answers | `product` |
| `review_content` | Supervisor review | `brand`, `product` | Report, requests |
| `approve_content` | Owner's decision | Report | Approval of each of the two, saved with its exact version |
| `structure` | Agent (Store Builder agent) | `business.commerce`, `brand.voice`, `product.catalog` | `structure` |
| `provision` | Worker | `structure`, `brand` | Standard store |
| `design` | Agent | `brand.look`, `structure.sections` | `design` |
| `code` | Agent | `design` | `code` |
| `check_store` | Worker | Standard store, `code` | Check results, requests |
| `review_store` | Supervisor review | Check results | Report, requests |
| `approve_store` | Pause | Report | Decision |
| `create_version` | Worker | Decision | Store version |

`approve_content` ends the job instead of pausing it. The drafts are saved, and the owner approves them on their own pages.
The next job starts only when both are approved (FR-021). A waiting job would block the store, for example from creating
pictures for a draft. A new brand is a small job that starts from the confirmed specification and runs only `brand`.

These are steps, not extra agents. Seven agents are used, and the supervisor owns the router and both reviews.

### State

```python
class State(TypedDict):
    results: Annotated[dict[str, Result], merge]     # latest result of each step
    requests: Annotated[list[Request], add]          # work sent back
    questions: Annotated[list[Question], add]        # facts needed from the owner
    outcome: str
```

`Result` holds a revision number, a reference to the saved artifact, and the versions of its inputs. Combining rules
(`merge` and `add`) are required because parallel steps write at the same time.

### Routing

The router follows one rule: **run every step that is out of date and whose inputs are ready.**

```python
def supervisor(state):
    if any_step_failed(state):
        return Command(goto=END, update={"outcome": "failed"})
    if unanswered_questions(state):
        return Command(goto="ask_owner")
    ready = [
        step for step in DEPENDENCY_ORDER
        if inputs_ready(state, step) and out_of_date(state, step)
    ]
    return Command(goto=ready or END)   # several names run in parallel
```

A step is out of date if it has never run, if a part it read has changed, or if it has an open request. This one rule
produces the parallel work, the return loops, and the partial reruns. No separate route is needed for each case.

| Choice | Reason |
|--------|--------|
| `defer=True` on the supervisor | It waits for all parallel steps. A fixed join of Brand and Product would never fire when only one of them is rerun. |
| Pauses are separate nodes | A paused node runs again from its start, so it must do nothing except wait |
| Agents catch their own errors | If one parallel node raises an error, LangGraph discards the results of the nodes beside it |
| The model cannot choose a node | It can only sort a request or name a problem's owner. Code checks the answer against this table. |
| One question or approval at a time | The supervisor never starts two pauses together |

### What was tested

`experiments/agents/run.py` runs this graph with stand-in agents. All 12 checks passed on 2026-12-23: parallel work,
returns to Business, Brand, Product, the Store Builder agent, and Code, the limits, partial reruns, repeated approval,
the standard design, and a failed agent. It did not test returns to Design, requests to change an existing store, retries
inside a step, real models, real searches, or the MongoDB checkpointer with this graph. The checkpointer was tested
separately in T007.

## Example: A Fashion Store

The searches below were run earlier on the owner's mock marketplace, before API.SH was chosen, so listing numbers,
prices, and quantities are what it returned. **They are invented data, not real offers.** The rest shows the intended behavior. The agents did not produce
it.

> "I want to create a fashion store selling modern clothing to young people in Somalia."

**1. Supervisor** sorts this as "create a store" and sends the brief to Business.

**2. Business** separates facts from guesses.

| Part | Content |
|------|---------|
| Stated | Modern clothing, young people, Somalia |
| Assumed | Ages 16 to 28, men and women, English text, prices in US dollars |
| Questions | "Who is it for: men, women, or both?" "What is the most you want to buy of one item?" |
| Plan | Tops: 4, $8 to $40. Shoes: 2, $20 to $45. Bags: 3, $5 to $30. |
| Not supported | Real payments and delivery. The store takes test orders only. |

The owner answers "both" and "20 of each", then confirms.

**3. Brand and Product work at the same time.**

**Brand** proposes the name "Tide & Thread", the tagline "Everyday style, made easy", a direct and friendly voice, and a
palette of ink `#1B1F3B`, white, and blue `#0B5FA5` with a yellow accent. Code confirms that white text on the blue is
readable.

**Product** searches both marketplaces with a limit of 20 units:

| Search | Within the limit | Outcome |
|--------|------------------|---------|
| cotton t-shirt | 2 | Both used |
| hoodie | 2 | Both used |
| sneakers | 2 | Both used |
| tote bag | 1 | Used |
| backpack | 2 | Both used |
| cap | 0 | The minimum order is too high |
| dress, hijab, jeans | 0 | Nothing suitable |

All nine come from 1688, because the matching Alibaba listings need larger orders. Code then suggests prices:

| Listing | Product | Supplier price | × 3 | Suggested |
|---------|---------|----------------|-----|-----------|
| CN-101218 | Oversized cotton t-shirt | $2.33 | $6.99 | $8.00, raised to the range |
| CN-101220 | Regular cotton t-shirt | $3.35 | $10.05 | $10.05 |
| CN-101222 | Pullover hoodie | $5.95 | $17.85 | $17.85 |
| CN-101224 | Zip-up hoodie | $7.44 | $22.32 | $22.32 |
| CN-101236 | Men's knit sneakers | $7.02 | $21.06 | $21.06 |
| CN-101238 | Women's knit sneakers | $11.18 | $33.54 | $33.54 |
| CN-101226 | Natural canvas tote | $0.65 | $1.95 | $5.00, raised to the range |
| CN-101232 | 15.6-inch laptop backpack | $6.85 | $20.55 | $20.55 |
| CN-101234 | 17-inch laptop backpack | $8.81 | $26.43 | $26.43 |

**4. A fact is missing.** The listings give no clothing or shoe sizes. Product does not invent them. The owner is asked,
and answers S to XL for tops and 38 to 45 for shoes. Product adds these as options, marked "confirmed by owner".

**5. The supervisor reviews the content.** One t-shirt description says "organic cotton", but the listing says "100%
combed cotton". The claim goes back to **Product only**. Brand is not rerun. The corrected text passes.

The owner also sees a warning: no dresses, hijabs, or jeans were found, so the women's range is thin. They could upload
a photo to search by image. They choose to continue, and approve both the brand and the catalog. None of these listings
has a photo, so placeholders are used until pictures are made.

**6. The Store Builder agent** organizes the shop:

- **Collections**: Tops, Shoes, and Bags. "New in" holds four chosen products.
- **Home page**: hero, "New in", collections, then a short brand story.
- **Filters**: category and size. A color filter is left out, because no product has color options.
- **Notice**: "This is a demonstration store. Orders are tests."

The worker provisions the store. It already works, in the standard design.

**7. Design** describes the look: large hero with left-aligned text, square product photos, two columns on phones and four
on desktops, blue only for buttons and links, and yellow only for the "New" label. It also describes a hero picture. The
image model creates it on the second GPU while Code works.

**8. Code** changes three files. The first build fails, because a property name is misspelled. The error goes back to
**Code only**, and the second attempt passes.

**9. The supervisor reviews the store.** All nine products can be reached, every planned section is there, there is no
sideways scrolling, and only brand colors are used.

**10. The owner** opens the preview and says, "Put bags before shoes". Only the Store Builder agent runs again. The design
and code are kept. The owner accepts, and version 1 is ready to deploy.

| Agent | Runs | Why |
|-------|------|-----|
| Business | 2 | Once more with the owner's answers |
| Brand | 1 | |
| Product | 3 | Sizes, then the "organic" claim |
| Store Builder agent | 2 | Section order |
| Design | 1 | |
| Code | 2 | Failed build |

## Requirements

| Topic | Requirements |
|-------|--------------|
| Planning, structured output, retries, and permissions | FR-007 to FR-010 |
| Handoffs and return loops | FR-048 |
| Business specification | FR-006 |
| Brand | FR-013 to FR-015 |
| Catalog and marketplace search | FR-016 to FR-019, FR-044 to FR-047 |
| Store structure | FR-020 to FR-022 |
| Design and code | FR-025 to FR-030, FR-049 |
