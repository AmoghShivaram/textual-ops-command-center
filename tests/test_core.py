from ops_center.core import summarize_services

def test_summarize():
    res = summarize_services({"api": True, "db": True, "worker": False})
    assert res == {"total": 3, "up": 2, "down": 1}
