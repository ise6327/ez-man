"""Short retries for temporary Gemini errors, such as 503 "high demand"."""

import logging
from collections.abc import Callable

from google.genai import errors

logger = logging.getLogger("ezman.retry")

# Server-side and temporary. 429 is not here: a used-up quota needs a minute or a day,
# far longer than a person asking a question (or API Gateway's 30 s limit) will wait.
TRANSIENT = frozenset({500, 502, 503, 504})
BACKOFF_SECONDS = (1.0, 2.0)


def retry_transient[T](call: Callable[[], T], sleep: Callable[[float], None]) -> T:
    for wait in BACKOFF_SECONDS:
        try:
            return call()
        except errors.APIError as exc:
            if exc.code not in TRANSIENT:
                raise
            logger.warning("Gemini returned %s, retrying in %.0fs", exc.code, wait)
            sleep(wait)
    return call()
