# Contract: The Menu with Two Groups

It extends [the contract of the new design](../../002-workspace-redesign/contracts/menu-ui.md). What is not named here stays.

| Part | Rule |
|------|------|
| First group | `nav` named "Steps", with the heading "Make your store" and eight links: Brief, Plan, Brand, Products, Pictures, Your store, Change the look, Publish |
| Second group | `nav` named "Run", with the heading "Run your store" and four links: Dashboard, Orders, Customers, Stock |
| Order of the groups | Before the first publication, the steps are first. After it, "Run your store" is first. |
| Not possible yet | Dashboard, Orders, and Customers until the store was published once. Stock until products are approved. They can be opened, and say what to do first. |
| Counts | Orders: "3 new". Stock: "1 sold out". |
| Top bar | "Step 4 of 8" on the pages of the first group. Only the page's name on the pages of the second. |
| Page names | The heading of each page is its name in the menu |

**Addresses**

| Entry | Address below `/workspaces/{id}` | Also marks |
|-------|----------------------------------|------------|
| Dashboard | `/overview` | |
| Orders | `/orders` | `/orders/…` |
| Customers | `/customers` | `/customers/…` |
| Stock | `/stock` | |

`/orders` keeps its address, so saved links work.
