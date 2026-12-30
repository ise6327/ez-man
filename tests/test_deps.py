from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from app.api import deps
from app.config import load_ssm_secrets


class FakeConn:
    def __init__(self) -> None:
        self.dead = False
        self.closed = False

    def execute(self, sql: str) -> None:
        if self.dead:
            raise psycopg.OperationalError("server closed the connection unexpectedly")

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[FakeConn]]:
    conns: list[FakeConn] = []

    def fake_connect(url: str, autocommit: bool) -> FakeConn:
        conns.append(FakeConn())
        return conns[-1]

    monkeypatch.setattr(deps, "connect", fake_connect)
    monkeypatch.setattr(deps, "_conn", None)
    yield conns


def test_connection_is_reused(opened: list[FakeConn]) -> None:
    assert deps.get_conn() is deps.get_conn()
    assert len(opened) == 1


def test_dead_connection_is_replaced(opened: list[FakeConn]) -> None:
    first: Any = deps.get_conn()
    first.dead = True
    assert deps.get_conn() is not first
    assert first.closed
    assert len(opened) == 2


class FakeSSM:
    def __init__(self, missing: list[str]) -> None:
        self.missing = missing

    def get_parameters(self, Names: list[str], WithDecryption: bool) -> dict[str, Any]:
        assert WithDecryption
        found = [n for n in Names if n not in self.missing]
        return {
            "Parameters": [{"Name": n, "Value": f"value of {n}"} for n in found],
            "InvalidParameters": self.missing,
        }


def test_ssm_secrets_map_to_settings_fields() -> None:
    assert load_ssm_secrets("/ez-man/dev", FakeSSM([])) == {
        "google_api_key": "value of /ez-man/dev/GOOGLE_API_KEY",
        "database_url": "value of /ez-man/dev/DATABASE_URL",
    }


def test_missing_ssm_secret_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        load_ssm_secrets("/ez-man/dev", FakeSSM(["/ez-man/dev/DATABASE_URL"]))
