import pytest

from backend.app.integrations.tms.rate_limiter import (
    RateLimiter,
    RateLimiterRegistry,
)


def test_rate_limiter_rejects_nonpositive_rate():
    for rate in (0, -1):
        with pytest.raises(ValueError, match="positive"):
            RateLimiter(rate)


def test_rate_limiter_waits_for_next_allowed_time(monkeypatch):
    import backend.app.integrations.tms.rate_limiter as module

    now = [10.0]
    waits = []

    def sleep(duration):
        waits.append(duration)
        now[0] += duration

    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(module.time, "sleep", sleep)
    limiter = RateLimiter(requests_per_minute=60)

    limiter.acquire()
    first_next_allowed = limiter.next_allowed
    limiter.acquire()

    assert waits == pytest.approx([first_next_allowed - 10.0])
    assert limiter.next_allowed == pytest.approx(now[0] + limiter.interval)


def test_registry_reuses_limiter_for_same_key_and_isolates_other_keys():
    registry = RateLimiterRegistry(requests_per_minute=12)

    first = registry.get("brand-a-test-key")
    same_key = registry.get("brand-a-test-key")
    other_key = registry.get("brand-b-test-key")

    assert first is same_key
    assert first is not other_key
    assert first.interval == other_key.interval


@pytest.mark.parametrize("key", [None, "", "   ", 123])
def test_registry_rejects_missing_or_invalid_key(key):
    registry = RateLimiterRegistry()

    with pytest.raises(ValueError, match="API key is required"):
        registry.get(key)
