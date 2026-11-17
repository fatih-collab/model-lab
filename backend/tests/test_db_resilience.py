"""Koneksi Neon: coba ulang saat gagal sementara + ping berkala agar compute tidak tidur."""
import threading

import pytest

from app.db import Database, connect_with_retry


class TransientError(Exception):
    pass


def test_connect_retries_transient_failures_then_succeeds():
    calls, sleeps = [], []

    def connect():
        calls.append(1)
        if len(calls) < 3:
            raise TransientError("failed to resolve host: Temporary failure in name resolution")
        return "koneksi"

    assert connect_with_retry(connect, TransientError, attempts=3, backoff=1.5, sleep=sleeps.append) == "koneksi"
    assert len(calls) == 3 and sleeps == [1.5, 3.0]


def test_connect_gives_up_after_last_attempt_and_ignores_other_errors():
    def always_fail():
        raise TransientError("network is unreachable")

    with pytest.raises(TransientError):
        connect_with_retry(always_fail, TransientError, attempts=2, sleep=lambda s: None)

    calls = []

    def bug():
        calls.append(1)
        raise ValueError("bukan masalah jaringan")

    with pytest.raises(ValueError):
        connect_with_retry(bug, TransientError, sleep=lambda s: None)
    assert len(calls) == 1                                     # error lain tidak diulang


def test_keepalive_pings_until_disposed():
    db = Database("sqlite+pysqlite:///:memory:", create_schema=True)
    pinged = threading.Event()
    count = []

    def fake_check():
        count.append(1)
        if len(count) >= 2:
            pinged.set()
        return True

    db.check_connection = fake_check
    db.start_keepalive(0.02)
    assert pinged.wait(2), "keepalive tidak melakukan ping"
    thread = db._keepalive[1]
    db.dispose()
    assert not thread.is_alive() and db._keepalive is None


def test_keepalive_disabled_with_zero_interval():
    db = Database("sqlite+pysqlite:///:memory:")
    db.start_keepalive(0)
    assert db._keepalive is None
    db.dispose()


def test_read_retried_once_after_disconnect():
    from sqlalchemy.exc import OperationalError

    from app.db import retry_on_disconnect

    class Fake:
        calls = 0

        @retry_on_disconnect
        def get_history(self):
            Fake.calls += 1
            if Fake.calls == 1:
                raise OperationalError("SELECT", {}, Exception("server closed the connection unexpectedly"))
            return ["riwayat"]

    assert Fake().get_history() == ["riwayat"] and Fake.calls == 2


def test_history_endpoints_still_work_with_retry(tmp_path):
    db = Database("sqlite+pysqlite:///:memory:", create_schema=True)
    token, sid = db.resolve_session(None)
    assert db.resolve_session(token) == (token, sid)
    assert db.get_history(session_id=sid) == [] and db.get_saved_results(sid) == []
    assert db.get_profile(sid)["name"]
    db.dispose()


def test_api_starts_even_if_database_unreachable_at_startup():
    """WiFi putus saat container start: API tetap hidup (health 200), tidak crash-loop."""
    from fastapi.testclient import TestClient

    from app.main import create_app

    db = Database("sqlite+pysqlite:///:memory:", create_schema=True)

    def offline():
        raise ConnectionError("failed to resolve host: Temporary failure in name resolution")

    db.check_connection = offline
    with TestClient(create_app(database=db)) as client:
        assert client.get("/api/health").status_code == 200
