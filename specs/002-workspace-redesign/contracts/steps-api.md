# Contract: The Steps of a Store

`GET /api/v1/workspaces/{workspace_id}/steps`

Read-only. It needs a signed-in owner of this workspace, like every other route below it.

```json
{
  "name": "Amber & Wick",
  "steps": [
    { "id": "brief", "state": "done", "count": null },
    { "id": "plan", "state": "done", "count": null },
    { "id": "brand", "state": "done", "count": null },
    { "id": "products", "state": "waiting", "count": 1 },
    { "id": "pictures", "state": "open", "count": null },
    { "id": "store", "state": "locked", "count": null },
    { "id": "change", "state": "locked", "count": null },
    { "id": "publish", "state": "locked", "count": null },
    { "id": "orders", "state": "locked", "count": null }
  ]
}
```

- `name` is the brand's name, or the name of the workspace while there is no brand.
- There are always nine steps, in this order. The rules are in [data-model.md](../data-model.md).
- Signed out: 401. Another owner's or an unknown workspace: 404, as everywhere.
- It never contains a text of a product, a shopper, or a supplier.
