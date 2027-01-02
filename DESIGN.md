---
name: Upstoro
description: A calm workspace in which people without technical knowledge make and run an online store.
colors:
  canvas: "light-dark(#ffffff, #211e1b)"
  sidebar: "light-dark(#f9f8f7, #191715)"
  surface: "light-dark(#ffffff, #2b2825)"
  subtle: "light-dark(#f4f2f0, #322f2b)"
  chosen: "light-dark(#ebe8e5, #3d3934)"
  tint: "light-dark(#ffedd5, #3a2712)"
  line: "light-dark(#e7e3df, #413d38)"
  field: "light-dark(#8f867d, #8a8178)"
  ink: "light-dark(#292018, #fff3e6)"
  second: "light-dark(#443c35, #ddd6cf)"
  body: "light-dark(#524a43, #c4bcb4)"
  muted: "light-dark(#6b635c, #aba29a)"
  link: "light-dark(#292018, #fff3e6)"
  bad: "light-dark(#a5123f, #f5a3b5)"
  warn: "light-dark(#735400, #e8cf72)"
  danger: "#a5123f"
  on-accent: "#fff7ed"
  accent: "#f97316"
  on-button: "#292018"
  focus: "#ea580c"
typography:
  display:
    fontFamily: "DM Sans, system-ui, sans-serif"
    fontSize: "clamp(1.875rem, 5vw, 2.5rem)"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "DM Sans, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  title:
    fontFamily: "DM Sans, system-ui, sans-serif"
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
  m: "12px"
  l: "16px"
  xl: "20px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-button}"
    rounded: "1.125rem"
    padding: "0.25rem 0.875rem"
    height: "2.75rem, of which 2.25rem can be seen"
  button-quiet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "1.125rem"
    padding: "0.25rem 0.875rem"
    height: "2.75rem, of which 2.25rem can be seen"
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

A light, calm workspace for people who are not experts. The parts follow a chat kit that the owner chose: near-neutral surfaces, thin lines, round buttons, a light menu, and orange only for the one button that matters most. Every color has a light and a dark value, and the device decides until somebody chooses.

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
- **Link** is the color of the ink. A link is known by its line, so that it never competes with the main button.

### Neutral
- **Canvas, Sidebar, Surface, Subtle, Chosen**: page, menu, cards, quiet fills, and what is open or chosen.
- **Online** (#2b7d4c, dark #6fcf97): only the dot beside the word "Online".
- **Ink, Second, Body, Muted**: headings, labels, normal text, and hints.
- **Line** separates. **Field** is the darker line around what can be typed in.

### Messages
- **Bad** for errors and for buttons that take something away, **Warn** for things to notice. Good news stands on a quiet fill.

### Named Rules
**The One Place Rule.** Colors stand only in `tokens.css`. `tests/tokens.test.ts` checks them.
**The Readable Rule.** Text has at least 4.5 to 1, in light and in dark.

## Typography

**Font:** DM Sans for everything, served from the site itself. Source Serif 4 is only in the logo, which is a drawing.

### Hierarchy
- **Display** (600, clamp(1.875rem, 5vw, 2.5rem)): only the front page and the box for an idea.
- **Headline** (600, 1.75rem): the name of a page.
- **Title** (600, 1.25rem): the name of a card or a part.
- **Body** (400, 1rem, 1.5): normal text.
- **Label** (500, 0.9375rem): labels and hints. The smallest text is 0.8125rem (13 pixels).

## Layout

- A menu of 17.5rem at the left from 53.75em, and a "Menu" button below that. The operator's menu changes at 60rem.
- The page of a running store, in this order: its name and whether it is online, one box to change its look, three numbers, "What needs you" as quiet rows, and then sales, orders, and visitors. The menu shows the pages for every day, and "More" has the others.
- Making a store is one talk. What the owner said stands at the right in a tinted bubble, what is decided is one line with a check, and the AI answers without a box. Every detail is behind "Change the details". The box to write in is at the bottom, and the store stands beside the talk: first a sketch in the owner's colors, then the real one.
- Parts of a page are divided by one thin line, not by boxes. Only what is one of many (a product, a store, a plan), or what floats or asks, has a box.
- Every page is 60rem wide. Pages with a grid of products or pictures are 76rem, the talk with the store is 90rem, and texts to read are 47rem.
- Pages without a menu, such as signing in, have the logo and the switches above, and their form in the middle.
- Typed fields are at most 47rem wide.
- Distances in use: 0.375, 0.5, 0.75, 1, 1.25, and 1.5rem. There are no tokens for them.
- Lists of cards fill the width by themselves, from 16 or 17rem for each card.

## Elevation & Depth

Flat, with a soft shadow.
- **Low** (`0 2px 8px -1px`): cards and quiet buttons.
- **High** (`0 12px 36px -12px`): the box for an idea, the preview of a store, and questions on the page.

## Shapes

Corners: labels and buttons are round, 12px for fields and menu entries, 16px for cards and messages, 20px for large boxes. Lines are 1px. The box for an idea is a pill with 1.75rem.

## Components

- **Button, main**: orange, dark text. 44 pixels can be pressed, and 36 are seen: the rest is a clear border (`background-clip`). One for each part of a page. Hover is a little brighter.
- **Button, quiet**: white with a thin line. For everything beside the main step.
- **Button, danger**: solid red for the last step, and red text on white for opening the question.
- **Disabled button**: muted words on a quiet fill.
- **Choice** (`.choice`): words without a line. Only the chosen one has a fill.
- **Switch**: a quiet round track, and the chosen side is white.
- **Box to tick, circle, list, and file field**: our own, except with forced colors.
- **What folds open**: a small arrow after its words.
- **Focus**: 2px outline in orange, 2px away, on everything.
- **Part of a page** (`.card`): one thin line above it and no box. A product, a store, a plan, and a question before something important have a box: surface, thin line, 12px, low shadow.
- **Field**: label above, hint below or beside it, darker line. A mistake turns the line red and says what to do.
- **Tag**: small quiet label for a state. "good" has a check, and "warn" has its own color.
- **Question on the page**: `lib/ask.ts`, a small dialog. Escape means no.
- **Steps of the AI**: lines without a box. A dark dot breathes beside the present one, and a check stands beside what is done.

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
