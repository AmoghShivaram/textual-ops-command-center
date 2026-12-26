"""Service checks, config loading and health rules. No terminal UI here."""

from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

DEGRADED_LATENCY_MS = 500.0
INCIDENT_AFTER_FAILURES = 3


@dataclass(frozen=True)
class Service:
    name: str
    url: str


@dataclass(frozen=True)
class CheckResult:
    name: str
    up: bool
    latency_ms: float | None
    detail: str


def check_url(url: str) -> None:
    """Accept only absolute http or https URLs with a host."""
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"url must be http or https with a host: {url!r}")


def load_services(path: str | Path) -> list[Service]:
    """Read a JSON list of {"name": ..., "url": ...} objects."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("config must be a JSON list")

    services: list[Service] = []
    seen: set[str] = set()
    for index, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(f"entry {index} is not an object")
        name = entry.get("name")
        url = entry.get("url")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"entry {index} needs a non-empty name")
        if not isinstance(url, str):
            raise ValueError(f"entry {index} needs a url")
        check_url(url)
        clean = name.strip()
        if clean in seen:
            raise ValueError(f"duplicate service name {clean!r}")
        seen.add(clean)
        services.append(Service(clean, url))
    return services


def check_service(service: Service, timeout: float = 2.0) -> CheckResult:
    """Make one GET request and time it. Never raises for a failing service."""
    check_url(service.url)
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(service.url, timeout=timeout) as response:
            code = response.status
    except urllib.error.HTTPError as exc:
        code = exc.code
    except (urllib.error.URLError, http.client.HTTPException, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return CheckResult(service.name, False, None, f"unreachable: {reason}")

    latency = (time.perf_counter() - start) * 1000.0
    if code >= 500:
        return CheckResult(service.name, False, latency, f"HTTP {code}")
    return CheckResult(service.name, True, latency, f"HTTP {code}")


def consecutive_failures(history: list[bool]) -> int:
    """Count failed checks at the end of the history (True means up)."""
    count = 0
    for up in reversed(history):
        if up:
            break
        count += 1
    return count


def health_state(history: list[bool], latency_ms: float | None) -> str:
    """Return one of: unknown, ok, degraded, incident."""
    if not history:
        return "unknown"
    failures = consecutive_failures(history)
    if failures >= INCIDENT_AFTER_FAILURES:
        return "incident"
    if failures > 0:
        return "degraded"
    if latency_ms is not None and latency_ms > DEGRADED_LATENCY_MS:
        return "degraded"
    return "ok"


def summarize_services(statuses: dict[str, bool]) -> dict:
    up = sum(1 for v in statuses.values() if v)
    return {"total": len(statuses), "up": up, "down": len(statuses) - up}
