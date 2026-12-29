"""HTTP client for the NHL API: throttled to be polite, retried to be reliable."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx

RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
MAX_WAIT_SECONDS = 60.0


@dataclass(frozen=True)
class ApiResponse:
    url: str
    status: int
    body: bytes
    attempts: int


class ApiError(Exception):
    """A request that failed for good. `status` is None if no response arrived."""

    def __init__(self, url: str, status: int | None, attempts: int, reason: str):
        super().__init__(f"{reason} after {attempts} attempt(s): {url}")
        self.url = url
        self.status = status
        self.attempts = attempts


class NhlClient:
    """`sleep` and `clock` are injectable so tests never actually wait."""

    def __init__(
        self,
        http: httpx.Client,
        min_interval: float = 1.0,
        max_attempts: int = 5,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._http = http
        self._min_interval = min_interval
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None

    def get(self, url: str) -> ApiResponse:
        for attempt in range(1, self._max_attempts + 1):
            self._throttle()
            status: int | None = None
            retry_after = ""
            try:
                response = self._http.get(url)
            except httpx.TransportError as exc:
                reason = type(exc).__name__
            else:
                status = response.status_code
                if response.is_success:
                    return ApiResponse(url, status, response.content, attempt)
                reason = f"HTTP {status}"
                if status not in RETRYABLE_STATUSES:
                    raise ApiError(url, status, attempt, reason)
                retry_after = response.headers.get("retry-after", "")

            if attempt == self._max_attempts:
                raise ApiError(url, status, attempt, reason)
            backoff = float(retry_after) if retry_after.isdigit() else 2.0**attempt
            self._sleep(min(backoff, MAX_WAIT_SECONDS))
        raise AssertionError("unreachable: the loop returns or raises")

    def _throttle(self) -> None:
        if self._last_request is not None:
            wait = self._min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = self._clock()
