import json
import socket

from ops_center.__main__ import EXIT_ERROR, EXIT_NOT_OK, main


def closed_port_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}/"


def write_config(tmp_path, entries):
    path = tmp_path / "services.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    return str(path)


def test_check_exits_not_ok_when_a_service_is_incident(tmp_path, capsys):
    config = write_config(tmp_path, [{"name": "gone", "url": closed_port_url()}])
    code = main(["check", config, "--rounds", "3", "--timeout", "1"])
    out = capsys.readouterr().out
    assert code == EXIT_NOT_OK
    assert "INCIDENT" in out
    assert "1 services: 0 up, 1 down" in out


def test_check_rejects_zero_rounds(tmp_path, capsys):
    config = write_config(tmp_path, [{"name": "a", "url": "http://127.0.0.1:9/"}])
    assert main(["check", config, "--rounds", "0"]) == EXIT_ERROR
    assert "at least 1" in capsys.readouterr().err


def test_bad_config_is_an_error_not_a_crash(tmp_path, capsys):
    config = write_config(tmp_path, [{"name": "a", "url": "ftp://x"}])
    assert main(["check", config]) == EXIT_ERROR
    assert "http or https" in capsys.readouterr().err


def test_missing_config_file_is_an_error(tmp_path, capsys):
    assert main(["check", str(tmp_path / "none.json")]) == EXIT_ERROR
    assert "error:" in capsys.readouterr().err
