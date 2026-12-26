# textual-ops-command-center

A terminal dashboard and a CLI that check whether a list of web services answers, how long it takes, and whether a service has been failing long enough to count as an incident.

Python 3.12 or newer. Uses [Textual](https://textual.textualize.io/) 1.0.0 for the dashboard.

## Use

List the services in a JSON file (see `examples/services.json`):

```json
[
  {"name": "example-site", "url": "https://example.com/"},
  {"name": "local-missing", "url": "http://127.0.0.1:9/"}
]
```

Check once from the command line (three rounds by default):

```
pip install -r requirements.txt
python -m ops_center check examples/services.json
```

Open the dashboard. Press `r` to refresh and `q` to quit:

```
python -m ops_center tui examples/services.json --interval 10
```

## Example

Output of `python -m ops_center check examples/services.json` (from the CI run):

```
SERVICE              STATE        LATENCY  DETAIL
example-site         OK             20 ms  HTTP 200
local-missing        INCIDENT           -  unreachable: [Errno 111] Connection refused

2 services: 1 up, 1 down
```

## States

- `OK`: the last check passed and latency is at most 500 ms.
- `DEGRADED`: the last check failed (one failure so far), or the service is slow.
- `INCIDENT`: three checks in a row failed.

A service returning HTTP 5xx counts as down. Other status codes, including 4xx, count as up.

The `check` command exits `0` when every service is `OK` and `1` otherwise, so it can gate a script or a scheduled job. It exits `2` for bad input.

## Limits

- It only sees what it can reach with a plain GET request. It does not check ports other than HTTP and HTTPS, login flows, or response content.
- Incident state lives in memory. The dashboard forgets it when it closes, and `check` only sees the rounds it runs in one call.
- There is no alerting, no storage and no history beyond the last 20 checks in the dashboard.
- Latency is measured on this machine, from this network, so it is not a benchmark of the service.

## Tests

```
pip install -r requirements.txt
pytest -v
```

The tests start a small local HTTP server and use closed local ports, so they do not need the internet.

[DEFENSE_NOTES.md](DEFENSE_NOTES.md) explains how it works and why.
