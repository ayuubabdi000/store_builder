# Product

<!-- impeccable:product-schema 1 -->

Taken from the repository on 2026-12-30. What is marked **(inferred)** was read between the lines, and is not confirmed by the owner yet.

## Platform

web

## Users

- **Store owners**: people without technical knowledge who want an online store. Most of them sell already, in a shop or on WhatsApp, Instagram, or Facebook, and have no website. They come first in every page and text. People with only an idea come second. The first market is Somalia, which is the default country, with mobile money, WhatsApp, and Somali as a second language. Most of them probably work on a phone **(inferred)**.
- **Helpers**: up to 5 people whom an owner invites, for orders or for products.
- **Shoppers**: they visit a published store, order, and pay its owner directly.
- **The operator**: one person who runs Upstoro, allows real orders, checks payments for plans, and decides about reports.

## Product Purpose

An owner describes a business idea. AI suggests a plan, a brand, and products. The owner changes and approves each of them, sees a private preview, and publishes a store at its own address. Afterwards the owner runs it: orders, stock, discounts, receipts, reviews, and customers.

Success means that somebody without help gets from an idea to an open store, and receives orders.

## Positioning

Nothing goes ahead before the owner has approved it. Each store runs on Upstoro's own backend, and shoppers pay its owner directly.

## Operating Context

- An AI job can take several minutes. It goes on when the page is closed.
- Making a store has eight steps. After publishing, the menu for running the store takes over.
- Texts are saved by themselves, or with a named button.

## Capabilities and Constraints

- Upstoro never receives, holds, or sends money, and never asks for a card number, a PIN, or a code.
- A new store takes only test orders. Real ones need the operator's yes.
- AI may change only a store's own look. It never changes the backend, orders, or prices.
- What nobody knows is shown as "not known", and never as zero or as a guess.
- The pages of a store's workspace are only in English. Account, legal, and shopper pages exist in Somali too, switched off until the operator turns them on.
- No package may be added without a need. The interface uses Next.js 16, React 19, and plain CSS, without a component library.
- **Not decided**: prices of plans, the email service, and the way for owners who already sell (`specs/012-already-selling`).

## Brand Commitments

- **Name**: Upstoro
- **Voice**: plain, short, and honest sentences. Buttons say what happens. Errors say what happened, what to do, and that the work is saved.
- The look is based on "Thinkery, AI Research Workspace UI Kit" by Mansi Oza (CC BY 4.0, must be named). Icons are from Lucide.
- The stores of owners have designs of their own, and do not look like the workspace.

## Evidence on Hand

- `docs/measurements.md`, `docs/acceptance.md`
- No customers, no quotes, and no success stories exist. None may be invented.

## Product Principles

1. The owner decides, and the AI suggests.
2. Never invent facts, numbers, or proof.
3. Nothing is typed twice.
4. One clear next step on every page.
5. Whatever takes something away asks first.

## Accessibility & Inclusion

WCAG 2.2 AA. An automatic check looks at the pages in light and dark, at 360, 768, and 1440 pixels. Everything works with only a keyboard. Controls are at least 44 pixels high, and normal text is 16 pixels.
