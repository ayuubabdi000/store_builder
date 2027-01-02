---
name: Upstoro
description: A calm workspace in which people without technical knowledge make and run an online store.
colors:
  canvas: "light-dark(#fff7ed, #16110d)"
  sidebar: "light-dark(#fff1e2, #120e0a)"
  surface: "light-dark(#ffffff, #201913)"
  subtle: "light-dark(#fbf0e4, #2a211a)"
  tint: "light-dark(#ffedd5, #3a2712)"
  line: "light-dark(#eedfcf, #3a2e24)"
  field: "light-dark(#8f7d6c, #7d6b5b)"
  ink: "light-dark(#292018, #fff3e6)"
  second: "light-dark(#463a2f, #e0d1c2)"
  body: "light-dark(#5c4f43, #bfae9e)"
  muted: "light-dark(#6f6053, #a39283)"
  link: "light-dark(#b93c09, #fdba74)"
  bad: "light-dark(#a5123f, #f5a3b5)"
  warn: "light-dark(#735400, #e8cf72)"
  danger: "#a5123f"
  on-accent: "#fff7ed"
  accent: "#f97316"
  on-button: "#292018"
  deep: "#292018"
  deep-b: "#3a2b1d"
  focus: "#ea580c"
typography:
  display:
    fontFamily: "Source Serif 4, system-ui, sans-serif"
    fontSize: "clamp(2.25rem, 7vw, 3.75rem)"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Source Serif 4, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Source Serif 4, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  body:
    fontFamily: "DM Sans, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "DM Sans, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 500
rounded:
  s: "8px"
  m: "10px"
  l: "12px"
  xl: "18px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-button}"
    rounded: "{rounded.m}"
    padding: "0.5rem 1.25rem"
    height: "2.75rem"
  button-quiet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.m}"
    padding: "0.5rem 1.25rem"
    height: "2.75rem"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.m}"
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.l}"
    padding: "clamp(1rem, 4vw, 1.5rem)"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.m}"
    padding: "0.6rem 0.75rem"
    height: "2.75rem"
  tag:
    backgroundColor: "{colors.subtle}"
    textColor: "{colors.second}"
    rounded: "{rounded.s}"
    padding: "0.125rem 0.625rem"
---

# Design System: Upstoro

Read from `apps/workspace/src/app/tokens.css` and `globals.css` on 2027-01-02. It describes the workspace only. Each store in `storefront/` takes its colors and font from its own brand.

## Overview

A light, calm workspace for people who are not experts. Warm white surfaces, thin lines, soft shadows, and one orange for what matters most. Every color has a light and a dark value, and the device decides until somebody chooses.

A named guiding picture ("north star") does not exist in the project, and none was invented here.

**Key Characteristics:**
- Quiet surfaces, and one strong button for the next step
- Large, readable text and controls
- Plain words before icons: every icon has a word beside it, or a name for screen readers
- The same page in light and dark

## Colors

Warm neutrals with one orange family and one dark brown. They are the brand's: `brand/identity/colors.md`.

### Primary
- **Accent** (#f97316): the main button, always with dark words (#292018). White words on it cannot be read well.
- **Deep** (#292018, #3a2b1d): the front page, account pages, the sales box, and the side of the brief, with light words.
- **Link** (light #b93c09, dark #fdba74): links, and what is chosen, together with the tint.

### Neutral
- **Canvas, Sidebar, Surface, Subtle**: page, menu, cards, and quiet fills.
- **Ink, Second, Body, Muted**: headings, labels, normal text, and hints.
- **Line** separates. **Field** is the darker line around what can be typed in.

### Messages
- **Bad** for errors and for buttons that take something away, **Warn** for examples and things to notice, **Tint** for success.

### Named Rules
**The One Place Rule.** Colors stand only in `tokens.css`. `tests/tokens.test.ts` checks them.
**The Readable Rule.** Text has at least 4.5 to 1, in light and in dark.

## Typography

**Display Font:** Source Serif 4. **Body Font:** DM Sans. Both are served from the site itself.

### Hierarchy
- **Display** (600, clamp(2.25rem, 7vw, 3.75rem)): only the front page and the box for an idea.
- **Headline** (600, 1.75rem): the name of a page.
- **Title** (600, 1.25rem): the name of a card or a part.
- **Body** (400, 1rem, 1.5): normal text.
- **Label** (500, 0.9375rem): labels and hints. The smallest text is 0.8125rem (13 pixels).

## Layout

- A menu of 17.5rem at the left from 53.75em, and a "Menu" button below that. The operator's menu changes at 60rem.
- Pages are at most 76rem wide. Pages with only forms and cards are 52rem (`.slim`), and typed fields at most 47rem.
- Distances in use: 0.375, 0.5, 0.75, 1, 1.25, and 1.5rem. There are no tokens for them.
- Lists of cards fill the width by themselves, from 16 or 17rem for each card.

## Elevation & Depth

Flat, with a soft shadow.
- **Low** (`0 2px 8px -1px`): cards and quiet buttons.
- **High** (`0 12px 36px -12px`): the box for an idea, the preview of a store, and questions on the page.
- Two soft lights lie behind every page.

## Shapes

Corners: 8px for labels, 10px for buttons and fields, 12px for cards, 18px for large boxes. Lines are 1px. The box for an idea is a pill with 1.75rem.

## Components

- **Button, main**: orange, dark text, 44 pixels high. One for each part of a page. Hover is a little brighter.
- **Button, quiet**: white with a thin line. For everything beside the main step.
- **Button, danger**: solid red for the last step, and red text on white for opening the question.
- **Disabled button**: dashed line on a quiet fill.
- **Focus**: 3px outline in #2c7be5, 2px away, on everything.
- **Card**: surface, thin line, 12px, low shadow. Its heading is a title.
- **Field**: label above, hint below or beside it, darker line. A mistake turns the line red and says what to do.
- **Tag**: small quiet label for a state. "good" and "warn" have their own colors.
- **Question on the page**: `lib/ask.ts`, a small dialog. Escape means no.
- **Steps of the AI**: a list with "Done", "Working", and "Did not work", and a thin bar.

## Do's and Don'ts

### Do:
- **Do** use the colors of `tokens.css`, and give each new color a light and a dark value.
- **Do** keep controls at least 2.75rem (44px) high.
- **Do** ask before something is taken away, in a sentence that says what stays.

### Don't:
- **Don't** write a color into a component or into `globals.css`.
- **Don't** use color alone to say something. A word always stands beside it.
- **Don't** put a card into a card.
- **Don't** give a store of an owner the look of the workspace.
