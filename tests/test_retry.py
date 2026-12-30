import pytest
from google.genai import errors

from app.rag.retry import retry_transient


def api_error(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"message": "nope", "code": code}})


class Flaky:
    def __init__(self, code: int, failures: int) -> None:
        self.code, self.failures, self.calls = code, failures, 0

    def __call__(self) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise api_error(self.code)
        return "ok"


def test_503_is_retried_with_short_waits() -> None:
    slept: list[float] = []
    assert retry_transient(Flaky(503, 2), slept.append) == "ok"
    assert slept == [1.0, 2.0]


def test_gives_up_after_three_calls() -> None:
    call = Flaky(503, 99)
    with pytest.raises(errors.APIError):
        retry_transient(call, lambda _: None)
    assert call.calls == 3


@pytest.mark.parametrize("code", [400, 429])
def test_other_errors_are_not_retried(code: int) -> None:
    call = Flaky(code, 1)
    with pytest.raises(errors.APIError):
        retry_transient(call, lambda _: None)
    assert call.calls == 1
