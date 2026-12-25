# Contract: The Menu

What tests and assistive technology can rely on.

| Part | On a computer (from 860 pixels) | On a phone |
|------|----------------------------------|------------|
| Place | On the left, always visible | Behind the button "Menu" in the top bar |
| Steps | `nav` named "Steps", a list with one link for each step | The same, inside a `dialog` |
| Open step | `aria-current="page"` | The same |
| State | A sign, and hidden words: "done", "waiting for you", or "not possible yet" | The same |
| Count | Visible, and in words, for example "1 answer missing" | The same |
| Other stores | `nav` named "Stores", with "New store" and "All stores" | The same |
| Top bar | The store's name and the step's name | The step's name and "Step 4 of 9" |
| Closing | | Choosing a step, Escape, "Close", or pressing outside. The focus goes back to "Menu". |

**Addresses**

| Step | Address below `/workspaces/{id}` | Also marks |
|------|----------------------------------|------------|
| Brief | `/brief` | |
| Plan | `/generate` | |
| Brand | `/brand` | |
| Products | `/products` | `/products/search` |
| Pictures | `/images` | |
| Your store | `/preview` | |
| Change the look | `/edit` | `/changes/…` |
| Publish | `/deploy` | |
| Test orders | `/orders` | |

No address changes, so saved links keep working.

**Light and dark**: two buttons in a group named "Appearance", with `aria-pressed` on the chosen one.
