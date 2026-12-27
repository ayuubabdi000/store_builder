# Contract: The Two Menus of a Store

It extends [the contract of the new design](../../002-workspace-redesign/contracts/menu-ui.md). What is not named here stays.
[admin-preview.html](../../../admin-preview.html) shows the look.

| Part | Pages for making a store | Admin |
|------|--------------------------|-------|
| Entries | `nav` named "Steps" with eight links: Brief, Plan, Brand, Products, Pictures, Your store, Change the look, Publish | `nav` named "Admin" with four links: Dashboard, Orders, Customers, Stock. **None of the steps.** |
| Way to the other | The button "Run your store", at the top, once the store was published | The button "Edit your store", below the four links |
| Counts | As today | Orders: "3 new". Stock: "1 out". |
| Top bar | The page's name and "Step 4 of 8" | The page's name |
| Other stores, new store, sign out, light or dark | As today | The same, at the bottom of the menu or in the top bar |
| Not possible yet | As today. "Run your store" is locked until the store was published once. | Dashboard, Orders, and Customers say what to do first, if somebody opens them earlier |

The heading of each page is its name in the menu.

**Addresses of the admin**

| Entry | Address below `/workspaces/{id}` | Also marks |
|-------|----------------------------------|------------|
| Dashboard | `/overview` | |
| Orders | `/orders` | `/orders/…` |
| Customers | `/customers` | `/customers/…` |
| Stock | `/stock` | |

`/orders` keeps its address, so saved links work. The address decides which of the two menus is shown.
