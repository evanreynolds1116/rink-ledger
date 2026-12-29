import httpx
import pytest

from rink.client import ApiError, NhlClient

URL = "https://example.test/thing"


class FakeTime:
    """A clock that only moves when something sleeps."""

    def __init__(self):
        self.now = 100.0
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

    def clock(self) -> float:
        return self.now


def make_client(replies: list, **kwargs) -> tuple[NhlClient, FakeTime]:
    """`replies` are returned in order; exceptions are raised."""
    queue = iter(replies)

    def handler(request: httpx.Request) -> httpx.Response:
        reply = next(queue)
        if isinstance(reply, Exception):
            raise reply
        return reply

    time = FakeTime()
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return NhlClient(http, sleep=time.sleep, clock=time.clock, **kwargs), time


def test_returns_the_exact_body():
    client, _ = make_client([httpx.Response(200, content=b'{"a": 1}')])
    response = client.get(URL)
    assert (response.status, response.body, response.attempts) == (200, b'{"a": 1}', 1)


def test_requests_are_spaced_out():
    client, time = make_client([httpx.Response(200)] * 3)
    for _ in range(3):
        client.get(URL)
    assert time.sleeps == [1.0, 1.0]


def test_retries_server_errors_and_dropped_connections_with_backoff():
    client, time = make_client(
        [httpx.Response(503), httpx.ConnectError("dropped"), httpx.Response(200)]
    )
    assert client.get(URL).attempts == 3
    assert time.sleeps == [2.0, 4.0]


@pytest.mark.parametrize(("header", "waited"), [("30", 30.0), ("9999", 60.0), ("soon", 2.0)])
def test_retry_after_is_respected_up_to_a_limit(header, waited):
    client, time = make_client(
        [httpx.Response(429, headers={"retry-after": header}), httpx.Response(200)]
    )
    client.get(URL)
    assert time.sleeps == [waited]


def test_gives_up_after_max_attempts():
    client, _ = make_client([httpx.Response(500)] * 3, max_attempts=3)
    with pytest.raises(ApiError) as error:
        client.get(URL)
    assert (error.value.status, error.value.attempts) == (500, 3)


def test_not_found_is_not_retried():
    client, time = make_client([httpx.Response(404)])
    with pytest.raises(ApiError) as error:
        client.get(URL)
    assert (error.value.status, error.value.attempts) == (404, 1)
    assert time.sleeps == []
