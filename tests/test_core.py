import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ops_center.core import (
    Service,
    check_service,
    consecutive_failures,
    health_state,
    load_services,
    summarize_services,
)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        code = 500 if self.path == "/broken" else 200
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def local_server():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def closed_port_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/"


def test_summarize():
    res = summarize_services({"api": True, "db": True, "worker": False})
    assert res == {"total": 3, "up": 2, "down": 1}


def test_check_reports_up_with_latency(local_server):
    result = check_service(Service("api", local_server + "/"), timeout=5)
    assert result.up is True
    assert result.latency_ms is not None and result.latency_ms >= 0
    assert result.detail == "HTTP 200"


def test_server_error_counts_as_down(local_server):
    result = check_service(Service("api", local_server + "/broken"), timeout=5)
    assert result.up is False
    assert result.detail == "HTTP 500"


def test_unreachable_port_is_down_not_exception():
    result = check_service(Service("gone", closed_port_url()), timeout=2)
    assert result.up is False
    assert result.latency_ms is None
    assert result.detail.startswith("unreachable")


def test_check_rejects_non_http_url():
    with pytest.raises(ValueError, match="http or https"):
        check_service(Service("bad", "ftp://example.com/"))


def test_load_services_reads_valid_file(tmp_path):
    path = tmp_path / "s.json"
    path.write_text(json.dumps([{"name": " api ", "url": "https://example.com"}]), encoding="utf-8")
    assert load_services(path) == [Service("api", "https://example.com")]


@pytest.mark.parametrize(
    "payload, message",
    [
        ({"name": "x", "url": "https://a.test"}, "must be a JSON list"),
        (["not an object"], "is not an object"),
        ([{"url": "https://a.test"}], "non-empty name"),
        ([{"name": "x"}], "needs a url"),
        ([{"name": "x", "url": "file:///etc/passwd"}], "http or https"),
        ([{"name": "a", "url": "https://a.test"}, {"name": "a", "url": "https://b.test"}], "duplicate"),
    ],
)
def test_load_services_rejects_bad_config(tmp_path, payload, message):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_services(path)


def test_one_failure_is_degraded_not_incident():
    assert health_state([True, True, False], None) == "degraded"


def test_three_failures_in_a_row_is_incident():
    assert health_state([True, False, False, False], None) == "incident"
    assert consecutive_failures([False, False, True, False]) == 1


def test_slow_but_up_is_degraded():
    assert health_state([True], 750.0) == "degraded"
    assert health_state([True], 100.0) == "ok"
