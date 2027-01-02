# Offline stand-ins

Modules here keep a plain checkout runnable with the cloud features switched off. They are
the lowest priority entries on the module search path (`runtime/ext.py`), so they are only
imported when a module of the same name is absent from both the overlay directory and
`skills/timus-app-data/scripts`.

| module | offline behaviour |
| --- | --- |
| `remote_config` | stores no base URL or token; `available()` and `configured` stay false |
| `build_cred` | reads only the caller's `API_BASE_URL` / `CLIENT_TOKEN`; writing raises |
| `sync_engine` | `enabled()` false; pull and push return the disabled summary; local queue readable |
| `timus_api` | reads the local store only; anything needing the gateway raises; row helpers (`text`, `get_field`) and the proxy-less `OPENER` stay |
| `csp_relay` | forwards nothing; raises `RelayUnavailable` |

The overlay also owns the commercial config views, declared as data rather than code:
`panels/panels.json` lists each extra tab (key, label, capability, panel fragment) plus the
stylesheet and script the build ships with them; `capabilities.py` decides which of them this
build may show. `ext.panels()` reads the declaration and `ext.asset()` loads a fragment —
both return empty when the build has none, and the injected script shares the page scope
with `app.js` because it is inlined into the same `<script>`.

Rules for both sides of the boundary:

- Keep the signatures and return shapes identical to the commercial modules of the same
  name. The runtime imports them as flat modules and does not branch on which build it is.
- Never raise from a status or settings call. Unavailability is reported as data
  (`enabled: false`, `remote: false`), and only an actual attempt raises.
- Add a module here only together with the overlay implementation that replaces it;
  otherwise the public tree silently drifts from the commercial one.
