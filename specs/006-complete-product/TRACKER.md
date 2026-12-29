# Tracker: The Complete Product

**Updated**: 2026-12-28. Changed after every finished part. The details are in [tasks.md](tasks.md), the wishes in [spec.md](spec.md).

✅ done and tested · 🔨 in work · ⬜ not begun · 🙋 needs you · 📝 planned

## Release 1: Safe and fast

| Part | State | On GitHub | What it means |
|------|-------|-----------|---------------|
| Fast photos | ✅ | Yes | The big photo after 3.6 seconds instead of 13.4, and after 5.6 in stores from before |
| Forbidden businesses | ✅ | Yes | Clear words are refused, unclear ones wait for you |
| Second step when signing in | ✅ | Yes | A code from the phone, spare codes, list of devices |
| List of forbidden goods | 🙋 | - | A lawyer checks it before the first real owner |

## Release 2: Selling better

| Part | State | On GitHub | What it means |
|------|-------|-----------|---------------|
| One place for all sums | ✅ | No | Cart, order, and receipt always say the same |
| Lowered prices | ✅ | No | For a time, with the honest price beside them |
| Codes, such as "EID10" | ✅ | No | With an end, a smallest sum, a number of uses, and once for each phone number |
| Receipts with tax | ✅ | No | One for each paid real order, numbered without gaps, and a month as one file |
| How long receipts must be kept | 🙋 | - | Ask an accountant before the first real order |

## Release 3: Easier work

**Built on 2026-12-28, not tested yet.** Before it goes to a server, all tests run once.

| Part | State | On GitHub | What it means |
|------|-------|-----------|---------------|
| Products from a table | 🔨 built, not tested | No | Up to 100 products from a CSV file, with every mistake shown before saving |
| Visitor numbers | 🔨 built, not tested | No | How many came, looked, filled a cart, and ordered. Nobody is followed. |
| Helpers | 🔨 built, not tested | No | Up to 5 people with an own account, and only what is on a list |
| Own web address | 🔨 built, switched off | No | Such as `honeywick.com`. Old links go on working. |
| Trial of an own web address on your server | 🙋 | - | Together with you, after a backup. The steps are in the [server guide](../../infra/server/README.md). |

## Release 4: Trust

**Built on 2026-12-28, not tested yet.**

| Part | State | On GitHub | What it means |
|------|-------|-----------|---------------|
| Photos when something is damaged | 🔨 built, not tested | No | Up to 3, without the place where they were taken. Only the owner sees them. |
| Remembered details | 🔨 built, not tested | No | Only after a tick, only on the device, for 180 days |
| Public reviews | 🔨 built, not tested | No | Only after a delivered real order. Owners can answer and report, and not remove. |
| One sentence about reviews in the terms | 🙋 | - | A lawyer reads it, before the first public review |

## Release 5: Growing

| Part | State | On GitHub | What it means |
|------|-------|-----------|---------------|
| Owners pay you | 🔨 built, not tested | No | You write plans and prices, owners pay you directly, and only your yes counts. Without a plan of yours, nothing changes. |
| More stores online | ⏸ stopped by you | - | Waking takes 2 seconds without gVisor. With gVisor, as on your server, it is not measured. Six stores stay the limit. |
| Test copy, and going back | 🔨 built, not tested | No | A mistake reaches the copy, not real people. Off until you follow the steps in the server guide. |
| GitHub variable, Hostinger entries, Dokploy | 🙋 | - | The steps are in `infra/server/README.md`, under "New versions". Only after all tests are green. |
| Your prices, and whom to pay | 🙋 | - | You type them in under "Plans", in your own overview |
| Lawyer or accountant for what you sell | 🙋 | - | Before the first owner pays |

## The later releases

Each gets its own plan when it is its turn, and you approve it before I build.

| Release | What it brings | State | Needs you |
|---------|----------------|-------|-----------|
| Later | Automatic payment | ⬜ | A payment company that accepts owners in Somalia |

## Waiting for you, from everything before

| What | Why it matters |
|------|----------------|
| 🙋 A second place for backups | Today they lie on the server that they protect |
| 🙋 Lawyer: terms, privacy text, forbidden goods, receipts | Before the first real owner and the first real order |
| 🙋 A private AI service, and an email service | Before the first real owner |
| 🙋 Yes to the alarm | Otherwise nobody hears that the website has stopped |
| 🙋 Deploy, and one complete order on the real server with a real phone | Everything since `23ff2ac` is not on your server yet |
