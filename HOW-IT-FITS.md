# How the Thinkery Design Fits Store Builder

**Written**: 2026-12-25 | **Status**: a proposal. Nothing in Store Builder or in the Figma file was changed.

**The design**: [Thinkery, AI Research Workspace UI Kit](https://www.figma.com/community/file/1678891730877904639/thinkery-ai-research-workspace-ui-kit-light-dark)
by Mansi Oza, read from your own copy in Figma. It has 54 screens, each in light and dark, 24 components, and 76 saved values
for colors, sizes, and spacing.

## The short answer

**It fits well.** Thinkery and Store Builder work the same way: a person asks, an AI works in visible steps, and the person
checks the result. About half of our screens have a very close match in the kit, and most others have a partly fitting one.

Three things need care:

1. **It has no phone screens.** Store Builder must work on a phone, so we have to design that part ourselves.
2. **Some of its colors are too pale to read.** We need slightly darker ones, listed below.
3. **It is made for chatting. Store Builder is not a chat.** We take the look and the layout, and leave the chat out.

**It changes only the workspace**, where owners work. The stores that shoppers visit keep their own designs, because each
store must look like its own brand.

## What would change

| | Now | With the new design |
|---|-----|---------------------|
| Page | Warm white, `#fcfbf8` | Cool white, `#fbfcfd`, with soft blue and green light in the background |
| Main button | Black pill | Blue to green, with slightly rounded corners |
| Font | Instrument Sans | Geist for headings, Inter for everything else. Both are free. |
| Moving around | A link at the top of each page | A menu on the left, always there |
| Dark mode | None | Light and dark, with a switch |
| Icons | None | Simple line icons (Lucide, free) |
| Cards | Large round corners | Smaller corners (12), a thin border, and a very soft shadow |

## Where each screen comes from

| Our screen | Thinkery screen | Fit | What we take |
|------------|-----------------|-----|--------------|
| Home, before signing in | None | New | The blue and green picture side of the sign-in page |
| Create an account, sign in | `auth / sign-up`, `auth / sign-in` | **Very good** | Colored left half, simple form on the right. We leave out sign-in with Google or Apple, and the invented customer quotes. |
| Your stores | `projects / list` | **Very good** | One card for each store, with its status and a "New store" button |
| Business brief | `onboarding / use-case` | **Very good** | The steps on the left, one question group on the right, "Back" and "Continue" |
| AI is working | `chat / tool-running` | **Very good** | The list of finished steps with a check mark, and "Running" on the current one |
| Questions from the AI | `onboarding / use-case` | Good | Large answer cards, plus a text field |
| Business plan | `projects / detail` | Fair | Cards with headings. The form itself is ours. |
| Brand review | `settings / appearance` | Good | Settings in cards on one side, a sample on the other |
| Products | `prompts / browse` | **Very good** | A grid of cards with filter buttons above it |
| Edit a product | `settings / profile` | Good | Form fields in cards |
| Search the marketplaces | `library / search` | Good | A search field, filters, and results |
| Pictures | `prompts / browse` | Fair | The grid. Comparing two pictures is ours. |
| Preview the store | `kb / document-viewer` | Fair | One large sheet with a small bar above it. The buttons for phone, tablet, and computer are ours. |
| Ask for a change | `chat / empty` | **Very good** | The big text box with example cards. This is the best place for the kit's most famous part. |
| Review a change | `editor / versions` | **Very good** | Green for new, red for removed, and the list of versions on the right |
| Publish | `editor / export` | Good | The question in a small window: "Make this store public?" |
| Test orders | `kb / file-list` | **Very good** | The table with small status labels |

Matches marked "Fair" or "New" need the most design work of our own.

**We do not need**: teams and invitations, billing and plans, invoices, API keys, folders, the audit log, and the document
editor. They would add screens for things that Store Builder does not do.

## The new menu

Thinkery's menu lists chats. Ours would list the steps of one store:

```text
+--------------------------+--------------------------------------------+
|  Store Builder        v  |  Honeywick  /  Products                    |
|  [ + New store ]         +--------------------------------------------+
|                          |                                            |
|  HONEYWICK               |   Your products                 [ Approve ]|
|   ✓ Brief                |   9 products · all approved                |
|   ✓ Plan                 |                                            |
|   ✓ Brand                |   [All] [Tapers] [Gift sets]               |
|   • Products          9  |                                            |
|     Pictures             |   +--------+  +--------+  +--------+       |
|     Preview              |   | photo  |  | photo  |  | photo  |       |
|     Change the look      |   | name   |  | name   |  | name   |       |
|     Publish              |   | $18    |  | $24    |  | $21    |       |
|     Test orders       2  |   +--------+  +--------+  +--------+       |
|                          |                                            |
|  YOUR OTHER STORES       |                                            |
|   Amber & Wick           |                                            |
|                          |                                            |
|  Light / Dark            |                                            |
|  you@example.com         |                                            |
+--------------------------+--------------------------------------------+
```

This solves a real weakness of today's website: there is no single place that shows every step of a store. Steps that are not
possible yet are gray, and say why.

**On a phone**, the menu becomes a "Menu" button at the top, with "Step 4 of 8" beside it. The kit has nothing for this.

## Colors that we have to change

Text must stand out from its background by at least 4.5 to 1. This is a rule for accessible websites, and our automatic test
checks it on every page. Five of the kit's colors do not reach it:

| Where | Kit color | Now | Our color | Then |
|-------|-----------|-----|-----------|------|
| White text on the main button, blue end | `#2c7be5` | 4.1 | `#1f66c7` | 5.6 |
| White text on the main button, middle | `#1e93b8` | 3.6 | `#12758f` | 5.3 |
| White text on the main button, green end | `#17a398` | 3.1 | `#0f7a70` | 5.2 |
| Small gray text, light mode | `#8a929d` | 3.1 | `#66707c` | 5.0 |
| Small gray text, dark mode | `#6e7783` | 4.0 | `#8b95a3` | 5.9 |

The kit's original bright colors stay for the logo, progress bars, and decoration, where nobody has to read text on them.

The lines around text fields are also very pale (1.3 to 1, and 3 to 1 is needed). Ours would be `#7c8794` in light mode and
`#5d6b7d` in dark mode. All other text colors of the kit pass.

## Sizes that we have to change

| | Kit | Ours | Why |
|---|-----|------|-----|
| Normal text | 13 to 14 | 16 | Our users are not experts who read small text all day |
| Smallest text | 11 | 13 | The same reason |
| Buttons and links in menus | 29 to 40 high | 44 high | Easy to press with a finger |
| Page headings | 15 to 16 | 24 to 32 | It must be clear at once which page this is |

## The values to use

For whoever builds it. Names are the kit's own.

| Name | Light | Dark |
|------|-------|------|
| `bg/canvas` (page) | `#fbfcfd` | `#0b0e13` |
| `bg/sidebar` (menu) | `#f6f7f9` | `#0a0d13` |
| `bg/surface` (cards) | `#ffffff` | `#111721` |
| `bg/surface-subtle` | `#f1f4f7` | `#151c26` |
| `bg/accent-tint` (chosen) | `#e9f4f2` | `#102329` |
| `border/default` | `#e3e7ec` | `#232b37` |
| `border/accent` | `#bfe0da` | `#1f4a4c` |
| `text/primary` | `#10151c` | `#e9edf3` |
| `text/secondary` | `#3b4552` | `#c6cdd8` |
| `text/body` | `#4e5865` | `#a6aebb` |
| `text/accent` (links) | `#15748f` | `#63a8d8` |
| Error: text, background | `#b4232b`, `#fdf2f2` | `#f19399`, `#2a1417` |
| Warning: text, background | `#8a5a12`, `#fdf7ec` | `#e8be72`, `#2a2214` |

- **Corners**: 8 for small labels, 10 for buttons and fields, 12 for cards, 18 for the big text box.
- **Spaces**: 4, 8, 12, 16, 20, 24, 28, and 36.
- **Menu**: 280 wide, with a bar of 64 at the top of the page.
- **Shadow of a card**: `0 2px 8px -1px rgb(15 23 41 / 6%)`.

## What stays exactly as it is

- Everything behind the screens: the AI agents, the database, publishing, prices, orders, and safety.
- The words on the pages, and the rule of one main button on each page.
- Keyboard use, visible focus, and screens from 360 to 1440 wide. The new design must pass the same tests as the old one.
- The stores of your users, and the line that says each one is a test store.

## If you want to build it

Each part can be tried and stopped by itself.

1. **Colors, fonts, buttons, and cards.** Every page changes a little, and nothing moves. This shows quickly whether you like it.
2. **The menu on the left**, and its version for phones.
3. **The best matches**: accounts, your stores, working steps, products, asking for a change, reviewing it, and test orders.
4. **The other screens**: plan, brand, pictures, and preview.
5. **Dark mode.** It is last, because every page must be checked a second time.

The best moment is **after** your five testers. Otherwise they test a design that is about to be replaced. If you would rather
have the new design tested, build parts 1 to 3 first, and invite them afterwards.

## Permission to use it

The kit is free under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may use and change it, also for a
business. You must name its maker, for example in `README.md`:

> Design based on "Thinkery, AI Research Workspace UI Kit" by Mansi Oza, CC BY 4.0. Colors, sizes, and screens were changed.

We should not use the Thinkery name, its logo, or the invented people and quotes in it.

## What you need to decide

| Question | My suggestion |
|----------|---------------|
| Before or after the five testers? | After |
| Keep our orange, pink, and blue logo, or recolor it? | Recolor it to blue and green, or it will clash |
| Dark mode? | Yes, but last |
| Bigger text than in the kit? | Yes |
