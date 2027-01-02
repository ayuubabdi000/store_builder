# Research: I Already Sell

Read on 2026-12-31 in our own code and on public pages. **No AI was asked, and no call was paid for.** What is only described, and not seen in a real answer, is marked.

## R1. Which AI can see photos

| Service | Can it? | May it get owners' photos? |
|---------|---------|----------------------------|
| [100milionseek](https://100milionseek.top/docs), the text service that was used in our tests | Its page names one text model, and nothing about pictures | **No.** Its [privacy page](https://100milionseek.top/privacy) says that requests are used for training data, and may be shared |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/), which already makes our pictures | Yes: Gemma 4 26B is listed with "Vision" | Yes: [no training, and nothing kept](https://developers.cloudflare.com/workers-ai/platform/data-usage/) |

- **Decision**: Gemma 4 26B at Cloudflare. No new service, account, or key. It isn't on Cloudflare's [list of models](https://developers.cloudflare.com/workers-ai/platform/pricing/) that need a paid plan, so it fits "free plan only".
- **Not known yet**: how well it names goods, and the exact form in which a photo is sent, because the model's page shows only texts. **One real try settles both, and needs the owner's yes** (R9). The program sends the photo as `image_url` in the usual form of OpenAI-like services. Cloudflare's pages did not show this for this model.
- **Refused**: Llama 3.2 Vision (older, and its answers cost more than twice as much), Mistral Small 3.1 (two to three and a half times dearer), and a new service with its own contract.

## R2. What one photo costs

- Price: 9,091 neurons for a million input tokens, and 27,273 for a million output tokens.
- **Estimate, not measured**: about 1,000 tokens in and 500 out for one photo. That is about 23 neurons, or 0.025 US cents if it were paid.
- The free amount is 10,000 neurons a day **for all stores together, and pictures use the same amount** (104 for each). So about 400 photos a day if nobody makes pictures. After that, suggestions stop until 00:00 UTC, and owners type.
- One credit brings 1 cent. Five photos would cost about 0.13 cents, which is 13 percent. SC-1109 allows 30. **So 1 credit for 5 photos holds, unless the real use is more than twice the estimate.**

**Measured on 2026-12-31 (T945)**, with 39 photos of invented goods that an AI had drawn, one look at each:

| Question | Answer |
|----------|--------|
| Does the photo arrive in the form that the program sends? | Yes, at the first try |
| Tokens for one photo | 575 in and 1,120 out on average. It thinks before it answers. |
| Neurons for one photo | 36, and not 23. So about 280 photos a day for all stores, and fewer with pictures. |
| Does 1 credit for 5 photos hold? | Yes: 0.2 cents, which is 20 percent. The limit is 30. |
| Time for one photo | About 13 seconds, so 30 photos take about 7 minutes |
| No usable answer | 2 of 39: it thought until its limit. The program asks again, which this try did not. |
| Something that is not for sale | All 3 were recognized. A wall clock was wrongly called not clear as well. |

The owner judged the names on `docs/scores/photos-2026-12-31/names.html`: 32 or more are good. The 9th look was cut off by a mistake of Claude and asked again, so the 40th photo was left out. Real phone photos were not tried.

## R3. Where drafts live

A product needs a name, a text, and a price above zero, in the program and in the database. Photo drafts have none of these at first.

- **Decision**: an own collection `photo_drafts`. A draft becomes a product only when it is complete, and then goes through **today's approval**, with its rules for forbidden goods.
- A draft gets the number of its later product at the beginning. Its photos carry this number from the first moment, so nothing has to be moved. Shoppers cannot open them, because no such product is on sale.
- **Refused**: loosening the rules for products. Every page, sum, and store relies on them.
- An empty description becomes the name, and an empty category becomes "Products". So without AI, only name and price must be typed.

## R4. Bringing in many photos

- **Decision**: one request for each photo, two at the same time, sent by the page. This gives progress, a reason for each bad photo, and going on after a broken connection, without any new package. The server reads one photo at a time, as it does for shoppers' photos, because a large one needs much memory.
- Each photo has a number from the page. The same number again is answered with what is there already. The same picture again, known by its fingerprint, is refused as "already there".
- Every photo is drawn again by `images/files.py`. That already removes places and other hidden data, and turns photos the right way.
- **Shape**: our stores show products in squares, and cut off what does not fit. A long dress would lose its head and feet. So own photos get white edges, exactly as suppliers' photos do today. Nothing is cut off.
- **At most** 200 pictures for each store, as today, so that the disk and the backups stay small. 100 products with 2 photos each fit. The page says how many places are left.
- At most ***300*** uploads a day for each store, also for the disk.

## R5. Who suggests

- **Decision**: the present Product agent, with one more kind of work. No agent is added.
- It gets one photo, at most 768 pixels wide, and the names of the categories that are there. It does not get the store's name, the owner, or a price.
- Code checks every answer: no number, price, currency, size, material, brand mark, promise, or word about people. A sentence with one of these is left out. If the name has one, there is no suggestion for this photo.
- Words in a photo cannot give orders: the answer can only be a name, a text, and a category, and nothing else is ever done with it.
- At most 8 categories come from the AI, because a store can show at most 12.

## R6. A store without a plan and without AI

Three places ask for a business plan or the AI today: the currency, arranging the shop, and updating it.

- **Decision**: a store knows its way (`own` or `idea`). For `own`, the currency comes from the brief, and **fixed rules arrange the shop**: one collection for each category, the usual menu, one product of each category first, in the owner's order, and plain words. The result goes through the same checks as the AI's.
- Later updates of such a store use the same rules, and so stay free and possible without AI.
- The brand is made by rules: the owner's name and words, their color, and one plain font that fits all looks. The background is always light, and a color that is too light is made darker until words on it are readable.
- "What do you sell?" is kept in today's brief. An owner who wants a plan later finds it there.
- One kind of work, `make_own_store`, makes the first version and every later one. It is free and needs no paid plan. **It still uses the server's processor for some minutes**, one store after the other.
- **Refused**: inventing a plan by code. Later AI work would believe it.

## R7. Logo

- **Decision**: one more kind of store picture. It keeps its own shape and its see-through parts, and is at most 800 by 400 pixels.
- Code compares its brightness with the background of the store, and puts a light or dark plate behind it if it would be hard to see.
- Stores see it in new, optional settings. Settings without a logo or a look stay **exactly** as they are, so stores that must stay on an older storefront still accept them.
- The name stays in the page for screen readers and search engines.

## R8. Three looks

- **Decision**: rules in the shared storefront, chosen by one word in the settings. A design by AI later still wins, because its styles come last.
- Before choosing, the owner sees a small picture of the three on the page, with their own products, drawn by the page itself. After "Make my store", they see the real store in today's preview, and can still change the look for free.

## R9. What must be tried for real

40 photos of invented goods, for SC-1103, SC-1104, and SC-1109: about 900 neurons of the free 10,000 of one day. Making the 40 pictures of invented goods first needs about 4,200 more. **It costs no money on the free plan, but needs the owner's yes and their key in the settings.** The photos are pictures of invented products, without people. A person judges the names, and not Claude alone.
