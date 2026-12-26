import asyncio
import socket

from textual.widgets import DataTable

from ops_center.app import OpsApp
from ops_center.core import Service


def closed_port_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/"


def test_dashboard_shows_one_row_per_service_and_quits():
    services = [Service("api", closed_port_url()), Service("db", closed_port_url())]

    async def scenario():
        app = OpsApp(services, timeout=0.5, interval=3600)
        async with app.run_test() as pilot:
            await app.workers.wait_for_complete()
            await pilot.pause()
            table = app.query_one(DataTable)
            assert table.row_count == 2
            # One failed check so far is DEGRADED, not INCIDENT.
            assert table.get_cell("api", "state") == "DEGRADED"
            await pilot.press("q")

    asyncio.run(scenario())
