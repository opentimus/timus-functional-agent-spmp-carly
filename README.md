<p align="center">
  <img src="avatars/expert.png" width="150" alt="Carly">
</p>

<h1 align="center">Timus Carly: The OPC's Personal Agent</h1>

<p align="center"><b>Project management software, broken into skills that run inside the agent you already use.</b></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-none-4caf50.svg" alt="No third-party dependencies">
  <img src="https://img.shields.io/badge/data-local%20SQLite-ff9800.svg" alt="Local SQLite">
  <img src="https://img.shields.io/badge/skills-16-8e7cc3.svg" alt="16 skills">
  <a href="https://github.com/opentimus/timus-functional-agent-spmp-carly/actions/workflows/tests.yml"><img src="https://github.com/opentimus/timus-functional-agent-spmp-carly/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
</p>

<p align="center">
  English · <a href="README.zh-CN.md">简体中文</a>
</p>

---

No new app, no subscription, no cloud account.

Carly is **16 skills plus a local page service**. You talk to it inside Claude Code, Codex, WorkBuddy, CodeBuddy or OpenClaw; it follows the contract in each `SKILL.md`, writes to the SQLite database on your machine, and opens the result as a local page for you to check. Connect `timus-runtime` to mirror it to a server, or never connect at all.

![The local pages: task progress, todo board, analytics, quality](docs/demo.gif)

## How it differs from traditional project management software

| | Traditional PM software | Carly |
| --- | --- | --- |
| Shape | A website you sign up for and log into | A set of `SKILL.md` files living in the agent you already have open |
| Entry point | Menus, forms, boards — driven by clicking | Natural language; it hands back a loopback URL |
| Data | The vendor's cloud, exports on request | `data/timus.sqlite` on your machine — one file |
| Deploy | Install a server, provision accounts and roles | `python3 -S runtime/open.py task` |
| AI | An "AI assistant" button bolted on afterwards | The conversation *is* the interface; pages are the result view |
| Offline | Mostly stops working | Reads and writes as usual; remote is only a mirror |
| Extending | File a request, wait for a release | Add a `SKILL.md` and one route line |
| Runtime | Node/Java, a database, a cache tier | Python 3.9+ standard library, zero third-party packages |

## How it runs

```
you ──talk──> Claude Code / Codex / WorkBuddy / CodeBuddy / OpenClaw
                    │ reads AGENTS.md and skills/*/SKILL.md
                    ▼
          python3 -S runtime/open.py <route>     prints one loopback URL
                    ▼
             local service runtime/server.py     pages, cache, identity, credentials
                    ▼
        data/timus.sqlite  ←→  timus-runtime connector (optional)  ←→  remote
```

1. **Talking is the operation.** Creating, editing and moving records all happen in conversation; the skill decides which page to open and which table to write.
2. **The page is the receipt.** Every action opens a loopback page showing the cards, lanes or ledger it touched, so you confirm with your eyes, not with trust.
3. **The data stays local.** All reads and writes land in SQLite. Remote sync is optional — the whole SPMP loop runs without it.

## Run it in 60 seconds

```sh
git clone https://github.com/opentimus/timus-functional-agent-spmp-carly.git
cd timus-functional-agent-spmp-carly

python3 -S runtime/open.py --list          # what pages exist
python3 -S runtime/open.py task            # task progress, prints a loopback URL
python3 -S runtime/open.py task --project TPJ-053
```

No `pip install`, no Docker, no database server. Open the printed URL in your built-in browser and reuse the same tab.

## 16 skills across the SPMP loop

| Stage | Skills | What you see |
| --- | --- | --- |
| Channels & customers | `manage-channel` `manage-customer-project` | Partner channels and customer relations; signed projects added from the customer detail |
| Signing & pricing | `manage-project` `manage-project-pricing` | Contracted projects, billing items and sub-item unit prices, baseline quote |
| Requirement breakdown | `decompose-requirement` | Requirement → business domain → subcontract → module → step item → work package |
| Planning & scheduling | `manage-project-plan` | Milestones, roles, points, start/end days; only "Not issued" plans import into progress |
| Delivery & quality | `manage-task-progress` `manage-defect` `manage-todo` | Product → Design → Development → Test → Release, defects linked to tasks, swimlane board |
| Finance & operations | `manage-receivable-payable` `manage-cash-flow` `analyze-business` | Receivables/payables, cash in/out with reconciliation and reversal, collection rate, aging, overdue, forecast |
| Foundation | `timus-app-data` `manage-organization` `manage-organization-member` `send-feishu-message` | Global config and semantic pack, organizations and members, Feishu messages |

Route keys and their pages are listed in [AGENTS.md](AGENTS.md); the `config` page is a visual editor for the resolved semantic pack (`data/timus-team.yaml` on an install; the public tree only ships the anonymised `skills/timus-app-data/references/demo-team.yaml`).

## Your data stays yours

- One file, `data/timus.sqlite`. `data/` is git-ignored, so it never lands in a commit by accident.
- Remote access is configured on the `config` page (base URL + token) and stored in `data/connection.json` with mode 600 — never in the semantic pack, never returned to a page.
- Resolution order: environment (`API_BASE_URL` / `CLIENT_TOKEN`) → that file → an installed Timus connector (read-only fallback). With none of them the service still starts, every page works, and nothing is queued for push.
- Pages bind to loopback only. Open tabs ping every 4 minutes and the service exits after a day without requests.

## Plug it into your agent

| Host | How |
| --- | --- |
| Claude Code | Open a session in the repository; it reads `AGENTS.md` |
| Codex | Same — use the repository as the workspace |
| WorkBuddy | Install as the `carly-expert` plugin; skills and avatar ship in the package |
| CodeBuddy | Same; `.codebuddy-plugin/plugin.json` already declares all 16 skills |
| OpenClaw | Reads the same `AGENTS.md` and `skills/` tree |

The only requirement is that the host can read a `SKILL.md` and run local commands. Switch hosts without migrating data or rewriting skills.

## Add a skill of your own

```sh
# 1. add a route to config/routes.yaml and refresh AGENTS.md
python3 runtime/router.py --write
# 2. create skills/<name>/ whose directory name matches the name in SKILL.md
# 3. register it in .codebuddy-plugin/plugin.json
# 4. run every check
python3 tests/gate.py
```

<details>
<summary>Implementation notes (cache, identity, exports, packaging)</summary>

- Queries are cached per table for 5–300 seconds and invalidated on write; `--refresh` clears them up front, so save drafts first.
- Identity is split from the platform: `local_tables` keeps each component's own platform table id, `local_ids` is the single global `L-000001` sequence, and `remote_map` maps a local id to the platform record id and business number once the row is pushed. Until the platform assigns one, a new row uses its local id as the business key.
- `python3 runtime/doctor.py` checks registration, page builds, connection config, caches and timings without querying records.
- A page is `assets/index.html.tpl` with `style.css` and `app.js` inlined; reopen it after touching assets. Python and connection changes apply at the next service start.
- A standalone export needs `--cred` and a directory outside the repository; the plan and progress exports write credentials there — never commit or share them.
- `python3 tests/gate.py --install-hook` installs the pre-commit hook. Individual suites: `python3 -m unittest discover -s tests`, `node --test tests/*.test.js tests/*.test.cjs`, `python3 -S skills/timus-app-data/scripts/i18n_lint.py --strict`.
- Package with `zip -r carly-expert.zip LICENSE NOTICE AGENTS.md README.md README.zh-CN.md .codebuddy-plugin agents avatars config runtime skills -x '*.DS_Store' '*/__pycache__/*' '*/timus-cred.js'`.

</details>

## License

Apache License 2.0 (SPDX: `Apache-2.0`). Full text in [LICENSE](LICENSE); copyright and attribution in [NOTICE](NOTICE).

- **Copyright** 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
- Use, modification and redistribution — including commercially — are permitted provided you ship the licence, keep the copyright and attribution notices, mark changed files, and carry the [NOTICE](NOTICE) with any redistribution.
- Provided "AS IS", without warranties of any kind. Patent licences granted under Section 3 terminate if you sue over the Work.
- The names "Carly" and "Timus", the avatar and the logos are **not** licensed (Section 6). Refer to the project by name when describing its origin.
- Contributions are accepted under the same licence (DCO sign-off, no CLA) — see [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities per [SECURITY.md](SECURITY.md).
