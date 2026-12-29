# Implementation Guide: Less Typing

For whoever builds it. [plan.md](plan.md) says what and why, [tasks.md](tasks.md) in which order. This says **how**, where it is easy to get wrong. **One text is built.**

## One Text (T787 to T791)

- `find_problems` in `briefs.py` keeps only the rule for the description. Old briefs with all fields stay valid.
- The country goes to the AI as "the country, unless the text names another one". Never put "Somalia" into the text itself.
- The one question comes from the AI only when `categories` would be empty. Everything else goes into `assumptions`.
- The name in the plan is a suggestion. If the owner typed one, `given_name` wins, as today.
- Many tests and helpers send all fields. They must stay green without a change, because that way still exists.

**How it was built**

- What the owner has changed is in `briefs.kept`, with its values, and not in the plan itself. So it stays when the plan is made anew.
- It is let go in two cases: the owner asks for something else **in words**, or writes **another description**.
- The name in the confirmed plan counts for the first brand. For "another brand", only a name from the business idea does.
- The button "Create my business plan" is on the page with the idea. It saves, sends, and begins the work.

## Nothing Twice (T792 to T794)

- The server sends suggestions apart from saved values, so that a page can say "suggested". Nothing is saved by reading.
- The name for receiving money is a person's name. Copy it only from another way to pay, and never from the brand.

**How it was built**

- `commerce/known.py` reads what the owner has said, in this store and in the owner's other stores. It only reads.
- A bank's account number is never offered as a phone, or as a number for mobile money.
- A phone is offered for the contact only if it begins with the number of a country. That number is never guessed.
- A new store of the same owner begins with the same country and currency.
- Helpers cannot open these pages, so they see none of it.

## Publishing (T795 to T797)

- Ask `credits.begins()`, and nothing else, whether the confirmation is still needed.
- Write the contact in the same request as `approve_and_queue`, before the job. If the job cannot begin, a contact does no harm.
- The account's email address becomes public through this. **The page must say so before the button is pressed.**
- `contact_due` of old stores stays as it is.

**How it was built**

- `ContactView.automatic` is exactly what publishing will write: the name of the brand, and an email address. The page shows this, so both are always the same.
- If the owner chose an email address for shoppers in another store, that one is used, and not the account's.
- A phone is never made public by itself. It is only suggested in the form.
- Until the day of credits, the address must still be confirmed. The form is gone from now on.
- A name of one letter cannot be a contact. Only then the owner is asked.

## Pictures (T798 to T801)

- Agree on the number when the button is pressed, and write it into the job. Count again when it runs, and make at most so many.
- Each picture is saved by itself, and its ID comes from the job and its place. So a restart goes on where it stopped.
- They are `kept` and `current` at once. A place that got a picture meanwhile is left alone.
- **Giving a part back**: made pictures are counted from what was saved, and not from tries. One `back` with the key `back:<job>`, as before, only with a smaller amount. If the whole store fails, everything comes back.
- `job_costs` gets what was really charged.

**How it was built**

- `jobs.input` has `pictures` (at most so many) and `each` (the price of one when the owner agreed).
- The pictures are made **before** the pages are arranged, so that the first version has them.
- A failed step "Making the pictures" does not stop the work. If the service itself is off, no other picture is tried.
- A place with a draft is left alone, because the owner has not decided about it yet.
- Before the day of credits, a store gets as many pictures as are left in the month.

## The Whole Brand (T802 to T805)

- `READS["product"]` gets `brand.id`. Work that waits for the owner during an update has no products yet, so it simply goes the new way. A test must prove it.
- `create_products` alone has no brand step. It reads the newest brand of the store, or none.
- The PDF is made when somebody asks, and not kept. Texts of owners are printed as text and never as commands.
- The built-in letters of a PDF cover English and Somali. Other scripts need a font file: name what is missing on the page, and do not print boxes.

**How it was built**

- `for_agents` in `agents/brand.py` is what every later AI gets. A new part of the brand is added there once.
- The words to avoid are only told to the AI. The program does not refuse a text with one, because a listing may need it.
- The longest possible brand has two pages.

## Better Agents (T814 to T821)

- `usage.agents` of a job has the numbers of each agent. `job_costs.agents` keeps them, without an account or a store.
- The step `search` returns the categories that need no other search. A category whose search failed is tried again by the Product Agent.
- A word that the brand avoids is told to the AI **once**. After that it may stay, because a listing may need it, and the owner reads a note.
- The review asks about texts only the first time in each job. A picky model could otherwise go on until both returns are used up.
- The form of an answer is never sent for Design and Code. They were scored without it, and their answers are whole files.
- `CODING_MODEL_FORMAT=off` turns the form off without a new version.
- **Nothing here is proven to make texts better.** Only T821 can show that.
