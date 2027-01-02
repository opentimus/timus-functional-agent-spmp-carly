---
name: manage-customer-project
description: Maintain customer relations and contracted projects, signing several projects in a row for one customer.

---

`python3 -S runtime/open.py customer`

A new customer must pick an existing channel (channels are maintained in Channel). Customer detail adds contracted projects; channel and delivery unit are written as IDs; auto-numbered saves are read back; only changed fields are submitted. Neither customers nor projects have a delete entry.

Signing a project is one form in four steps — Basic Information → Pricing Standard → Receivables → Payables — that writes only once at the last step: confirming creates the project and reads back its ID, then writes pricing rows one by one (billing item from `init.billing_item` of the resolved semantic pack; sub-item required, unit price > 0), then writes receivables/payables matched by pricing sub-item ID (type receivable/payable, due date as DateTime). A mid-way failure reports the step already saved: verify on the Pricing / Receivable pages and complete it there, never write automatically.

Use `apaas_add_record` only for a single record without a page, explicitly asked and authorized.
