# Feature Specification: Workspace Redesign

**Feature Branch**: `002-workspace-redesign`

**Created**: 2026-12-25

**Status**: Approved by the project owner on 2026-12-25, with the four choices under "Assumptions"

**Input**: User description: "Redesign the owner workspace of Store Builder in the look described in HOW-IT-FITS.md and shown
in design-preview.html (based on the Thinkery UI kit, CC BY 4.0): new colors, fonts, buttons and cards, a side menu that
shows every step of a store, a phone version of it, and light and dark mode. Behavior, words, safety, and the shoppers'
stores stay as they are."

## In Short

The pages where owners work get a new look and one menu that shows every step of a store. What the pages do stays the same.

| Source | What it decides |
|--------|-----------------|
| [design-preview.html](../../design-preview.html) | How each page looks, on a computer and on a phone, in light and dark |
| [HOW-IT-FITS.md](../../HOW-IT-FITS.md) | The exact colors, sizes, and spaces, and where the design kit is changed |
| Today's website and [the first specification](../001-store-builder-mvp/spec.md) | What every page does and says |

**If the preview and today's website behave differently, today's website wins.** The known differences are:

| In the preview | In the real website, as today |
|----------------|-------------------------------|
| The brief has three steps with "Continue" | The brief is one page that saves by itself |
| A question about the country has four answer cards | Questions are written by the AI, and are answered with text |
| A product can be removed with one click | The owner confirms it first |
| "Free to try. No card needed." and other new sentences | Today's sentences |

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Work in the new look (Priority: P1)

An owner opens any page of the workspace and sees the new colors, fonts, buttons, fields, cards, and messages. Every page looks
like part of one product, and all of them work as before.

**Why this priority**: It is the base for everything else, and it shows early whether the owner of this project likes the
design in real use.

**Independent Test**: Go through the complete journey, from an account to a published store, and compare each page's colors,
fonts, buttons, and cards with the preview.

**Acceptance Scenarios**:

1. **Given** any owner page, **When** it opens, **Then** its page color, text, buttons, fields, cards, and messages are those of
   the new design, and nothing of the old design is left.
2. **Given** the complete journey from an account to a test order, **When** it is done in the new look, **Then** every step
   works as before.
3. **Given** a person who uses only a keyboard, **When** they move through a page, **Then** they always see where they are.

---

### User Story 2 - See every step of a store in one menu (Priority: P2)

Inside a store, the owner always sees a menu with all steps: Brief, Plan, Brand, Products, Pictures, Your store, Change the
look, Publish, and Test orders. It shows what is done, what waits for them, and what is not possible yet. One click opens a
step.

**Why this priority**: Today no page shows the whole path, so owners have to remember where a page was. This is the largest
improvement for people who use the product, not only for its looks.

**Independent Test**: Open a store at each stage, and confirm that the menu shows the right state for each step and opens
each possible page.

**Acceptance Scenarios**:

1. **Given** a store whose brand is approved but whose products are not, **When** the owner opens any of its pages, **Then**
   Brief, Plan, and Brand are marked as done, Products is open, and Publish is shown as not possible yet.
2. **Given** a step that is not possible yet, **When** the owner chooses it, **Then** they learn what has to be done first.
3. **Given** a phone, **When** the owner presses "Menu", **Then** the same steps appear, and choosing one closes the menu.
4. **Given** an owner with several stores, **When** they open the menu, **Then** they can go to another store.
5. **Given** a product that needs an answer, **When** the menu is shown, **Then** Products says how many answers are missing.

---

### User Story 3 - Use the pages that gain most (Priority: P3)

The pages with a very close match in the design kit are arranged like the preview: accounts, your stores, the AI at work,
products, asking for a change, reviewing a change, and test orders.

**Why this priority**: These pages are used most, and their new arrangement is easier to understand, not only nicer.

**Independent Test**: Open each of these pages with a store that has content, and compare its arrangement with the preview.

**Acceptance Scenarios**:

1. **Given** the AI is working, **When** the owner looks at the page, **Then** they see a list of steps in which finished steps are
   marked, the current one says that it is running, and the work can be cancelled as before.
2. **Given** products of several groups, **When** the owner chooses a group, **Then** only its products are shown.
3. **Given** the page for changing the look, **When** the owner chooses an example, **Then** its text appears in the box, and can be
   edited before it is sent.
4. **Given** a change that is ready, **When** the owner reviews it, **Then** new lines are green with a plus, removed lines are red
   with a minus, and the checks, the preview, and both decisions are visible as before.
5. **Given** test orders, **When** the owner opens them on a computer, **Then** they are in a table, and on a phone each order is a
   block without sideways scrolling.

---

### User Story 4 - Find the same design on all other pages (Priority: P4)

Home, brief, plan, brand, product editor, search, pictures, preview, publishing, and the error pages are arranged like the
preview.

**Why this priority**: They already look right after Story 1. This completes them.

**Independent Test**: Open each page, and compare its arrangement with the preview.

**Acceptance Scenarios**:

1. **Given** the brand page, **When** the owner changes the name or a color, **Then** the sample beside it changes at once, and says
   whether the text is easy to read.
2. **Given** the preview of a store, **When** the owner chooses phone, tablet, or computer, **Then** the store is shown in that width.
3. **Given** a page that does not exist or fails, **When** it opens, **Then** it is in the new design and says what to do next.

---

### User Story 5 - Work in the dark (Priority: P5)

The owner can switch between light and dark. The choice stays until they change it.

**Why this priority**: It is pleasant, but nobody is stopped without it, and every page has to be checked a second time.

**Independent Test**: Switch to dark, open every page, sign out, and come back.

**Acceptance Scenarios**:

1. **Given** a new visitor whose device is set to dark, **When** they open the website, **Then** it is dark from the first moment,
   without a bright flash.
2. **Given** an owner who chose light, **When** they come back later in the same browser, **Then** it is still light, whatever their
   device says.
3. **Given** dark mode, **When** the owner previews their store or looks at pictures, **Then** the store and the pictures keep their
   real colors.

### Edge Cases

- **Very long store names, product names, or emails**: they wrap or are shortened, and never push other things off the page.
- **An owner with no store, or with many**: the menu stays usable, and its list of stores can be scrolled.
- **The state of the steps cannot be read**: the page itself still opens, and the menu shows the steps without marks.
- **A step becomes possible or is finished while the page is open**: the menu shows it without loading the page again.
- **An unfinished text when a menu step is chosen**: it is kept or asked about, exactly as when leaving the page today.
- **Browsers that keep nothing**: light or dark follows the device, and everything else works.
- **Text enlarged to 200%**: nothing is cut off, and the menu becomes the phone version if there is no room.
- **Motion turned off on the device**: nothing moves or fades.

## Requirements *(mandatory)*

Numbers start at 101, so that they never mix with those of the first specification. The owner of every requirement is the
project owner, `ayuubabdi000`.

### Functional Requirements

| ID | Requirement | Acceptance criterion | Story |
|----|-------------|----------------------|-------|
| **FR-101** | Every owner page MUST use the colors, fonts, corners, spaces, and shadows listed in HOW-IT-FITS.md, from one shared list. | No page uses a color outside the list, except inside a store's own brand, preview, or pictures. | 1 |
| **FR-102** | Buttons, fields, cards, messages, labels, and links MUST look the same on every page, and like the preview. | A side-by-side check of all pages finds no second style for the same thing. | 1 |
| **FR-103** | Everything that a page can do today MUST still work, with the same rules, limits, and confirmations. | All existing automatic journeys pass. A test is only changed where the way to a page or its arrangement changed, never what it proves. | 1 to 5 |
| **FR-104** | The existing words MUST stay. New words are allowed only for the menu and its states, the light and dark switch, the marks of finished and running steps, the choice of a product group, and the headings of the order table. | A comparison of texts before and after shows only these additions. | 1 to 5 |
| **FR-105** | Every page inside a store MUST show a menu with its nine steps, in the order of the work, and mark the open one. | The menu is on all of these pages, at every width. | 2 |
| **FR-106** | Each step MUST show whether it is done, waiting for the owner, or not possible yet, with a sign and with words, never with color alone. | Checked for a store at each stage, also with a screen reader's view of the page. | 2 |
| **FR-107** | Choosing a step that is not possible yet MUST tell the owner what to do first. | Each locked step leads to a page or message that names the missing step. | 2 |
| **FR-108** | On narrow screens, the menu MUST be behind a button, close after a choice or with Escape, and keep the keyboard inside while it is open. | Checked at 360 pixels with a keyboard. | 2 |
| **FR-109** | The menu MUST lead to all of the owner's stores, to a new store, and to signing out, and MUST show only this owner's stores. | An owner with two stores reaches both, and a second owner sees neither. | 2 |
| **FR-110** | The page MUST say which store and which step is open, also on a phone. | "Step 4 of 9" and the step's name are visible at 360 pixels. | 2 |
| **FR-111** | The pages of Story 3 MUST be arranged like the preview. | Each page passes its scenario. | 3 |
| **FR-112** | Products MUST be able to be narrowed to one group. | Choosing a group hides the others, and approving still covers all products. | 3 |
| **FR-113** | The pages of Story 4 MUST be arranged like the preview. | Each page passes its scenario. | 4 |
| **FR-114** | Owners MUST be able to switch between light and dark on every page. Until they do, their device decides. | Both ways are checked, also before signing in. | 5 |
| **FR-115** | The choice MUST stay in the same browser, and MUST NOT contain or need personal details. | It is still there after signing out and coming back. | 5 |
| **FR-116** | The stores that shoppers see MUST NOT change. | The files of a published store are the same before and after this feature. | All |
| **FR-117** | The maker and license of the design kit MUST be named in the project's documentation, and its name, logo, people, and quotes MUST NOT be used. | The README names Mansi Oza and CC BY 4.0. | 1 |

### Non-Functional Requirements

| ID | Requirement | Acceptance criterion |
|----|-------------|----------------------|
| **NFR-101** | Every page MUST meet WCAG 2.2 level AA, in light and in dark. | The automatic check finds no problem on any page, in both, at 360, 768, and 1440 pixels. |
| **NFR-102** | The complete journey MUST work with only a keyboard. | The existing keyboard journey passes with the new menu. |
| **NFR-103** | No page MUST scroll sideways between 360 and 1440 pixels. | Checked on every page. |
| **NFR-104** | Everything that can be pressed MUST be at least 44 pixels high, except links inside a sentence. | Checked on every page at 360 pixels. |
| **NFR-105** | Text for reading and in fields MUST be at least 16 pixels. Labels, the menu, tables' headings, and notes MUST be at least 13. | Checked on every page. |
| **NFR-106** | Pages MUST stay as fast as today. | 95% of loads within 3 seconds, measured as before (proposed target). |
| **NFR-107** | The browser MUST NOT contact any other website because of the new design. | Fonts and icons come from the workspace's own address. |

## Success Criteria *(mandatory)*

- **SC-101**: All 22 screens and states of the preview that are not part of a shopper's store exist in the real website, and match it in
  a side-by-side check by the project owner.
- **SC-102**: Every automatic test that passed before still passes.
- **SC-103**: No accessibility problem is found on any page, in light and in dark.
- **SC-104**: From any page of a store, its owner reaches any possible step with one choice on a computer, and with two on a phone.
- **SC-105**: At least 4 of 5 testers can say, without help, which step of their store comes next (proposed target).
- **SC-106**: A published store looks exactly the same before and after.

## Out of Scope

- New functions: teams, billing, chat, notifications, or a logo for stores
- Changes to the AI agents, prices, orders, publishing, or safety rules
- A new design for shoppers' stores
- Saving light or dark with the account, so that it follows the owner to another device
- Changing the Figma file

## Assumptions

- The owner accepted these four choices with the approval: larger text than in the kit, a recolored
  logo, dark mode as the last part, and building it after the five testers. Later on the same day, the owner chose to start
  before them.
- On 2026-12-26 the owner chose one name for each page: the name of its step in the menu. The menu also replaced the
  links to the page before, and two buttons that repeated it. Pages below a step still have their link back.
- Each story can be put online by itself, and the product stays complete after each one.
- The number of steps in the menu is nine. Finding products belongs to Products, and reviewing a change belongs to Change the
  look.
- The owner compares pages with the preview by eye. No exact match of pixels is needed.
- The design kit may be used and changed under CC BY 4.0, with credit.
