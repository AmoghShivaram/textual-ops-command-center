"""Textual dashboard: one row per service, refreshed on a timer."""

from __future__ import annotations

import asyncio

from textual import work
from textual.app import App, ComposeResult
from textual.widgets import DataTable, Footer, Header

from .core import Service, check_service, health_state

HISTORY_LENGTH = 20
STATE_LABELS = {
    "unknown": "... unknown",
    "ok": "OK",
    "degraded": "DEGRADED",
    "incident": "INCIDENT",
}


class OpsApp(App):
    TITLE = "Ops command center"
    BINDINGS = [("r", "refresh", "Refresh"), ("q", "quit", "Quit")]

    def __init__(self, services: list[Service], timeout: float = 2.0, interval: float = 10.0):
        super().__init__()
        self.services = services
        self.timeout = timeout
        self.interval = interval
        self.history: dict[str, list[bool]] = {s.name: [] for s in services}

    def compose(self) -> ComposeResult:
        yield Header()
        yield DataTable(id="services", cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Service", key="service")
        table.add_column("State", key="state")
        table.add_column("Latency ms", key="latency")
        table.add_column("Detail", key="detail")
        for service in self.services:
            table.add_row(service.name, STATE_LABELS["unknown"], "", "", key=service.name)
        self.set_interval(self.interval, self.action_refresh)
        self.action_refresh()

    def action_refresh(self) -> None:
        self.poll_services()

    @work(exclusive=True)
    async def poll_services(self) -> None:
        # Checks block on network I/O, so each one runs in a worker thread.
        results = await asyncio.gather(
            *(asyncio.to_thread(check_service, s, self.timeout) for s in self.services)
        )
        table = self.query_one(DataTable)
        for result in results:
            history = self.history[result.name]
            history.append(result.up)
            del history[:-HISTORY_LENGTH]
            state = health_state(history, result.latency_ms)
            table.update_cell(result.name, "state", STATE_LABELS[state])
            table.update_cell(
                result.name,
                "latency",
                "" if result.latency_ms is None else f"{result.latency_ms:.0f}",
            )
            table.update_cell(result.name, "detail", result.detail)
