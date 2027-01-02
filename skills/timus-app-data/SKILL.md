---
name: timus-app-data
description: Timus local data layer and global config — semantic pack, config page, todo validation, point and "day N" conversion.

---

Global config is the single semantic pack `pack_lib.default_pack_path()` resolves (`$CARLY_PACK`, then `private/packs/`, then `data/timus-team.yaml`, then the shipped `references/demo-team.yaml`): `metadata` (app, tables, fields, `i18n`, options, `option_i18n`, roles, members) and `init` (defaults such as the billing item). Read or change it only through `python3 -S runtime/open.py config`; the result is whatever the save returns.

`init.language` (`zh` default / `en`) sets the UI language of every page and applies after saving and reloading. UI copy in source is English: zh pages get `assets/i18n/en-zh.json` (source → Chinese), en pages get `zh-en.json` (platform data and metadata labels → English), injected by `scripts/page_i18n.py`. Business data is never rewritten. New English copy needs an `en-zh.json` entry; check with `python3 -S scripts/i18n_lint.py --strict`.

Run these from `skills/timus-app-data/scripts/` and act on the JSON result; on failure read stderr, never guess parameters or retry.

- `data_tool.py resolve table --app 03.SPMP.TIMUS --table <name>` for table fields; use `field --name <field>` for one field.
- `prep_task.py --input -` to validate todos and build payloads.
- `point_util.py <value>` for points, `date_util.py batch --start-date <date> --task '<task>|start day|end day'` for scheduling.
- `config_page.py` reads and validates the config page; other pages pick up a save when reopened. Its Database tab can re-initialize the local store: the init button wipes every local business row (metadata, table definitions and settings stay), keeps a `*.pre-init-*` backup next to the SQLite file, and rebuilds the rows from the remote — it needs remote sync on and is refused before anything is deleted when the remote cannot be read.
- `import_sqlite.py --file <book.xlsx>` imports sheets into the local SQLite store (one sheet per table, header row = `S.*` platform names); `init.data_source` switches between `timus-runtime` and `sqlite`.

Platform parameters are whatever the scripts resolve; business data is written only through authorized pages or connectors.
