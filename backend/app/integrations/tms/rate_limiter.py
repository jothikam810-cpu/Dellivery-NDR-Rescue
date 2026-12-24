import threading
import time
class RateLimiter:
    def __init__(self, requests_per_minute=30):
        if requests_per_minute <= 0:
            raise ValueError("Rate limit must be positive")
        self.interval = 60.0 / requests_per_minute + 0.1
        self.lock = threading.Lock()
        self.next_allowed = 0.0
    def acquire(self):
        with self.lock:
            now = time.monotonic()
            wait_time = max(
                0.0,
                self.next_allowed - now
            )
            if wait_time > 0:
                time.sleep(wait_time)
            self.next_allowed = (
                time.monotonic() + self.interval
            )
class RateLimiterRegistry:
    def __init__(self, requests_per_minute=30):
        self.requests_per_minute = requests_per_minute
        self.limiters = {}
        self.lock = threading.Lock()
    def get(self, api_key):
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("API key is required")
        with self.lock:
            if api_key not in self.limiters:
                self.limiters[api_key] = RateLimiter(
                    self.requests_per_minute
                )
            return self.limiters[api_key]
