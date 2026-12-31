# What Is Missing Before Real Customers

**Checked**: 2026-12-26, in the code, the server's setup, and on the real website. Part C was updated on 2026-12-28, after the customer journey was built.

**In one sentence**: Store Builder is a finished and well-tested demonstration for you and people you invite. It is not ready for
strangers. Real orders are built, with money that goes directly to the owner, but they are switched off.

| Who uses it | Ready? |
|-------------|--------|
| You | **Yes** |
| About 5 people that you invite, with invented businesses | **Yes** |
| Real owners with real business ideas | **No.** Do all of part A first. |
| Everybody can sign up | **No.** Parts A and B. |
| Shoppers pay with real money | **No.** Parts A, B, and C. |

## A. Must be solved before the first real customer

| # | Missing | Why it matters | Who |
|---|---------|----------------|-----|
| A1 | **A private AI text service.** The free one may learn from what people write. | Owners' business ideas are private | You choose and pay, I connect it |
| ~~A2~~ | ~~Forgotten passwords~~ | **Built on 2026-12-26.** Until A3 is decided, you hand over the link yourself. | Done |
| A3 | **Connecting Lettr**, the email service that you chose. Sending is built. | Without one you make each link on the server | You do the steps "Emails with Lettr" in `infra/server/README.md` |
| ~~A4~~ | ~~Checking that an email address is real~~ | **Built on 2026-12-26.** Without a confirmed address nobody can publish. | Done |
| ~~A5~~ | ~~Taking a store offline, and deleting a store or an account~~ | **Built on 2026-12-26**, together with downloading one's own data | Done |
| A6 | **Legal texts, approved by a lawyer.** Pages, drafts in two languages, a contact page for each store, and reports are built. | Nobody outside sees the drafts until you approve them | You, with a lawyer. The gaps are in [brackets]. |
| A7 | **Copies of the database in another place.** They are made and tested every night, but lie on the same server. | If the server is lost, everything is lost | You turn on Hostinger's backups or Dokploy's "Volume Backups" |
| A8 | **Switching the alarm on.** It is built: a status address, and a watcher that can run on GitHub. | Until then nobody is told when something stops | You agree to the timer, or choose a service that watches addresses |
| A9 | **Proof with people**: five testers, and one complete run on the real server | No stranger has used it yet | You |

## B. Must be solved before everybody can sign up

| # | Missing | Why it matters | Who |
|---|---------|----------------|-----|
| B1 | **More room for online stores.** At most 6 can be online at once. | The seventh owner cannot publish | A bigger server, or stores that share one program. I plan it with you. |
| B2 | **A faster AI service.** Today it allows 5 requests a minute for everybody together. | Two owners at once already wait for each other | Comes with A1 |
| ~~B3~~ | ~~Limits for each owner~~ | **Built on 2026-12-27.** You can change the numbers in your overview. | Done |
| B4 | **Paying for Store Builder** | You pay for AI, searches, and the server | You decide the prices, I build it |
| ~~B5~~ | ~~An overview for you, and a way to block somebody~~ | **Built on 2026-12-27** | Done |
| B6 | **Rules about what may be sold.** Reporting and blocking are built. | Forbidden goods, fraud, and copied brands would be at your address | You write the rules, with the lawyer |
| B7 | **Security test by somebody else** | I tested my own work. A second person finds other things. | You hire somebody |
| B8 | **A second server**, or a tested plan for moving within an hour | One server means that everything stops together | We plan it |
| B9 | **Trying updates first.** Today a new version goes straight to the real website. | A mistake reaches everybody at once | I set up a copy for testing |

## C. Must be solved before shoppers can really buy

| # | Missing | Who |
|---|---------|-----|
| ~~C1~~ | ~~Real payments~~. **Built on 2026-12-27**: shoppers pay the owner directly, by mobile money, bank, or cash, and the owner confirms it. Money back is noted, not sent. Automatic payment with a company is not built. | Switched off until the lawyer has agreed |
| ~~C2~~ | ~~Shipping: areas, costs, and steps such as "on the way"~~ | **Built on 2026-12-27** |
| C3 | Taxes for each country. **Receipts with one tax rate for each store were built on 2026-12-28.** Open: which rate is right, what must be on a receipt, and how long they must be kept. | You, with an accountant |
| ~~C4~~ | ~~Stock, so that nobody buys what does not exist~~ | **Built on 2026-12-27** |
| C5 | Emails to shoppers about their order. **Built on 2026-12-27**, one for each step. | Needs A3 |
| C5b | **The lawyer's answer to three questions**: Store Builder's part in a sale, the text about returns, and whether showing payment details needs a permission in Somalia | You, with the lawyer |
| C5c | **One complete order on the real server with a real phone**, before the first real shopper | You, with [quickstart.md](../specs/005-customer-journey/quickstart.md) |
| C6 | Each owner's own web address, such as `honeywick.com`. Built on 2026-12-28, **switched off, and not tried on a real server.** | One trial, together with you |
| ~~C7~~ | ~~Stores in Google.~~ Test stores ask search engines to stay away. The owner of a store with real orders can let them in. | **Built on 2026-12-28** |
| C7b | **Smaller pictures for phones.** Built on 2026-12-28: the big photo of a product comes after 3.6 seconds instead of 13.4, and after 5.6 in stores from before. | Nothing |
| C8 | Permission for suppliers' photos and texts. The owner confirms photos, but nobody checks it. | Each owner |
| C9 | A real supplier behind each product. A found product is only a lead: nobody has ordered or tested it. | Each owner |

## Limits today

These are not mistakes. They are how it is built now.

### For all together

| What | Limit | Set by |
|------|-------|--------|
| Stores online at once | 6 | Memory of the server |
| Open previews at once | 2, each for 30 minutes | Memory |
| Stores being built or checked at once | 4, together with previews | Memory |
| AI jobs at once | 2 | A setting |
| AI requests | 5 a minute | The free text service |
| New web addresses with a certificate | 50 a week | Let's Encrypt |
| Pictures | A daily amount, then none until the next day | Cloudflare's free plan |
| Servers | 1, with 4 cores and 16 GB | |

### For one store

| What | Limit |
|------|-------|
| Products | 100, with up to 50 versions each |
| Pictures | 200 |
| One product in a cart | 20 pieces |
| New orders | 30 a minute, and 10 from one visitor |
| Orders that the owner can see | All, in pages of 25 |
| Names of shoppers | Deleted after 30 days, and up to 2 weeks later from the nightly copies |
| Currency | One, which cannot change after products are approved |
| Language | The workspace is in English. A store's buttons are in English, or in Somali once a Somali speaker has approved the words. |
| People who can manage it | 1 |

### For one AI job

| What | Limit |
|------|-------|
| Text that the AI reads and writes | 47,000 units for a new store's texts, 60,000 for others, or 250,000 for a store's design |
| Marketplace searches | 30, because each one costs money |
| Tries when an answer is wrong | 3 |
| Files that one change of the look may touch | 20 |

### Time, as measured

| What | How long |
|------|----------|
| Brand and products | Up to 2 minutes for 9 of 10 |
| A small change of the look | 1 to 5 minutes |
| A new store with its own design | 4 to 21 minutes. About 1 of 12 designs fails and keeps the standard design. |
| Account and legal pages on a slow phone connection | Up to 2.4 seconds until the text can be read |
| Public pages | Up to 2 seconds for 95 of 100, before the new design. Not measured again yet. |

## Smaller risks to know

- **One known security problem** in the program that opens photos (Pillow, CVE-2026-137940). No details and no corrected version were public on
  2026-12-27. Only JPEG, PNG, and WebP are opened. The packages of the website and of the stores have no known problem.
- **New versions of packages** are proposed by GitHub every week (Dependabot). Somebody has to look at the proposals. Warnings about known
  security problems need a switch that only you can turn on: on GitHub, **Settings**, **Advanced Security**, **Dependabot alerts**.
- **The AI can be wrong.** Texts, prices, and pictures need the owner's eye. A design is not checked for readable colors.
- **Accessibility** was only checked automatically. Nobody with a screen reader has tried it.
- **You are the only person** who has the passwords and knows how it runs.

## What is already strong

- Every owner's data is kept apart, and about 790 server tests and 24 browser tests run before each version goes to GitHub.
- Code that an AI writes is built in a sealed box without secrets, checked, shown to the owner, and only then used.
- A failed publication leaves the earlier version online.
- Copies of the database are made every night, and each one is tested by restoring it.
- Sign-ups are closed. Only people that you invite, or on your list, can make an account. You can open it in your overview, but it
  needs an email service first.

## The order I suggest

1. **Now, free**: A7 (backups elsewhere) and A9 (five testers).
2. **Done on 2026-12-27**: a limit for each visitor of a store, two extra locks for the workspace, and Dependabot.
3. **Then**: A1, A3, A2, A4, A8, and A6. After these, real owners can be invited.
4. **Later, and only if people want it**: part B, then part C.

The store admin is useful in step 3 or 4. It is not needed for inviting the first people.
