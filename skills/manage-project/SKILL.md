---
name: manage-project
description: Contracted projects — sign, edit and maintain a project's pricing standard details.

---

`python3 -S runtime/open.py project`

Signing needs a customer, a delivery unit, a project name and a status; the generated project ID is read back. A card opens the detail with its pricing details.

Pricing rows always carry the billing item from `init.billing_item` of the resolved semantic pack plus the current project ID; sub-items are unique per project and the unit price > 0. Existing rows only allow changing sub-item and unit price. Only changed fields are submitted; there is no delete entry. On a partial or unknown result, refresh and verify first — never write again automatically.
