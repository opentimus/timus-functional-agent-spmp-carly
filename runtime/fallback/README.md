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

The overlay also owns the two commercial config views: `capabilities.py` declares what the
build may show, and `panels/` holds the tab buttons, the panel markup and the panel script
(`config-panels.js`, inlined next to `app.js` so both share one scope). `ext.asset()` returns
an empty string when the build has none of them.

Rules for both sides of the boundary:

- Keep the signatures and return shapes identical to the commercial modules of the same
  name. The runtime imports them as flat modules and does not branch on which build it is.
- Never raise from a status or settings call. Unavailability is reported as data
  (`enabled: false`, `remote: false`), and only an actual attempt raises.
- Add a module here only together with the overlay implementation that replaces it;
  otherwise the public tree silently drifts from the commercial one.
