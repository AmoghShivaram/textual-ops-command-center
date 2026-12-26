# Defense Notes

## How it works

- `ops_center/core.py` holds all the logic and has no UI imports. `check_service` makes one GET request with a timeout and returns a `CheckResult`. It never raises for a failing service. Unreachable services and HTTP 5xx both return `up=False`.
- `health_state` turns a history of up/down results and the last latency into `unknown`, `ok`, `degraded` or `incident`. The rules are in one place and each has a test.
- `ops_center/app.py` is the Textual dashboard. Each refresh runs the checks in threads with `asyncio.to_thread`, so one slow service does not freeze the screen. The table is updated cell by cell.
- `ops_center/__main__.py` is the command line. `check` prints a table and sets the exit code. `tui` opens the dashboard. Textual is imported only for `tui`, so `check` works without it loaded.

## Why these choices

- **Plain `urllib` instead of an HTTP library.** One GET request does not need a dependency. Fewer packages means fewer things to break in CI.
- **Three failures for an incident.** One failed request is often a blip. Three in a row, with a refresh every 10 seconds by default, is about half a minute of failure.
- **Latency over 500 ms is degraded, not down.** A slow service still answers. The threshold is a fixed guess and is written in `DEGRADED_LATENCY_MS`, not measured from the service.
- **Threads for checks inside the Textual app.** Textual runs on one event loop. A blocking network call there would freeze the UI.
- **`check` exits 1 on anything not OK.** A scheduled job can use the exit code without parsing output.
- **Config is strict.** Duplicate names, missing fields and non-http URLs are rejected at load time. A typo should fail before it hides a service.

## Likely questions

**Why not just ping?** Ping only shows the host answers. A web service can answer ping and still return 500 for every request. The check uses HTTP so it sees the status code.

**What does the dashboard test?** `tests/test_app.py` runs the app with Textual's headless test driver, waits for the checks, checks that there is one row per service, and presses `q`.

**How do the tests avoid the internet?** `tests/test_core.py` starts an HTTP server on 127.0.0.1 with a port chosen by the OS. Failure cases use a port that was bound and then closed.

**Is the incident state saved?** No. That is listed in the limits. Saving it would be the next step, and it would need a decision about where to store it.

**Why Textual 1.0.0?** It is the first stable release line, and the app uses only `App`, `DataTable`, `@work`, `set_interval` and `update_cell`.

**What is not tested?** How the table looks in a real terminal, and the `tui` command in a real terminal. The headless test covers the logic and the table contents, not the rendering.
