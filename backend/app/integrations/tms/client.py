import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

import httpx
from dotenv import load_dotenv
from pydantic import TypeAdapter
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential
)
from backend.app.integrations.tms.rate_limiter import RateLimiterRegistry
from backend.app.integrations.tms.idempotency import (
    IdempotencyJournal,
    OperationState,
)
from backend.app.integrations.tms.schemas import (
    AddressRequest,
    JsonValue,
    NdrPageResponse,
    NdrQuery,
    OptOutRequest,
    PaymentModeRequest,
    PincodeResponse,
    ReattemptRequest,
    RtoRequest,
    SandboxNdrRequest,
    ShipmentResponse,
    TenantRequest,
    WebhookRegistrationRequest,
)
load_dotenv()
BASE_URL = os.getenv("TMS_BASE_URL")
API_KEY = os.getenv("TMS_API_KEY")
RATE_LIMIT = int(os.getenv("TMS_RATE_LIMIT", "30"))
TIMEOUT = 30.0
MAX_ATTEMPTS = int(os.getenv("TMS_MAX_RETRIES", "5"))
rate_limiter_registry = RateLimiterRegistry(RATE_LIMIT)
rate_limiter = None
_journal = None
_json_adapter = TypeAdapter(JsonValue)
http_client = None
_managed_http_client = None
_http_client_config = None


class TMSConfigurationError(ValueError):
    """TMS runtime configuration is missing or invalid."""


def _normalize_base_url(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TMSConfigurationError("Missing required environment variable: TMS_BASE_URL")
    candidate = value.strip()
    try:
        parsed = urlsplit(candidate)
        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or any(character.isspace() for character in candidate)
        ):
            raise ValueError
        parsed.port
    except ValueError as error:
        raise TMSConfigurationError(
            "TMS_BASE_URL must be an absolute http(s) URL with a valid host and port"
        ) from error
    normalized = parsed.geturl().rstrip("/")
    return normalized + "/" if parsed.path else normalized


def _runtime_timeout() -> float:
    value = os.getenv("TMS_TIMEOUT_SECONDS", "30").strip()
    try:
        timeout = float(value)
    except ValueError as error:
        raise TMSConfigurationError("TMS_TIMEOUT_SECONDS must be a positive number") from error
    if not math.isfinite(timeout) or timeout <= 0:
        raise TMSConfigurationError("TMS_TIMEOUT_SECONDS must be a positive number")
    return timeout


def _ensure_tms_config():
    global BASE_URL, API_KEY, TIMEOUT, rate_limiter, http_client
    global _managed_http_client, _http_client_config
    BASE_URL = _normalize_base_url(os.getenv("TMS_BASE_URL", ""))
    API_KEY = os.getenv("TMS_API_KEY", "").strip()
    if not API_KEY:
        raise TMSConfigurationError("Missing required environment variable: TMS_API_KEY")
    timeout = _runtime_timeout()
    TIMEOUT = timeout
    config = (BASE_URL, API_KEY, timeout)
    rate_limiter = rate_limiter_registry.get(API_KEY)
    if _http_client_config != config:
        if http_client is _managed_http_client and _managed_http_client is not None:
            _managed_http_client.close()
        http_client = httpx.Client(
            base_url=BASE_URL,
            headers={"Authorization": f"Bearer {API_KEY}"},
            timeout=timeout,
        )
        _managed_http_client = http_client
        _http_client_config = config


def _endpoint_path(path: str, base_url: str) -> str:
    return path.lstrip("/") if urlsplit(base_url).path else path


def is_retryable_error(error):
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in (
            429, 500, 502, 503, 504
        )
    return isinstance(error, httpx.TransportError)
backoff = wait_random_exponential(
    multiplier=1,
    min=2.1,
    max=30
)
def get_retry_after(response):
    value = response.headers.get("Retry-After")
    if not value:
        return 0.0
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        retry_date = parsedate_to_datetime(value)
        if retry_date.tzinfo is None:
            retry_date = retry_date.replace(
                tzinfo=timezone.utc
            )
        return max(
            0.0,
            (
                retry_date -
                datetime.now(timezone.utc)
            ).total_seconds()
        )
    except (ValueError, TypeError, OverflowError):
        return 0.0
def retry_wait(retry_state):
    delay = backoff(retry_state)
    error = retry_state.outcome.exception()
    if isinstance(error, httpx.HTTPStatusError):
        delay = max(
            delay,
            get_retry_after(error.response)
        )
    return delay
def log_retry(retry_state):
    error = retry_state.outcome.exception()
    if isinstance(error, httpx.HTTPStatusError):
        reason = f"HTTP {error.response.status_code}"
    else:
        reason = type(error).__name__
    print(
        f"Temporary failure: {reason}. "
        f"Retrying in "
        f"{retry_state.next_action.sleep:.2f} seconds."
    )
@retry(
    retry=retry_if_exception(is_retryable_error),
    stop=stop_after_attempt(MAX_ATTEMPTS),
    wait=retry_wait,
    before_sleep=log_retry,
    reraise=True
)
def request(method, path, **kwargs):
    _ensure_tms_config()
    if method.upper() != "GET":
        raise ValueError(
            "Only GET requests are currently supported"
        )
    rate_limiter.acquire()
    response = http_client.request(
        method,
        _endpoint_path(path, BASE_URL),
        **kwargs
    )
    response.raise_for_status()
    return response.json()


@retry(
    retry=retry_if_exception(is_retryable_error),
    stop=stop_after_attempt(MAX_ATTEMPTS),
    wait=retry_wait,
    before_sleep=log_retry,
    reraise=True,
)
def _send_write(path, payload, idempotency_key):
    _ensure_tms_config()
    rate_limiter.acquire()
    response = http_client.request(
        "POST",
        _endpoint_path(path, BASE_URL),
        json=payload,
        headers={"Idempotency-Key": idempotency_key},
    )
    response.raise_for_status()
    if not response.content:
        return None
    return _json_adapter.validate_python(response.json())


class WriteOutcomeUncertain(RuntimeError):
    """A write may have reached TMS; caller must escalate/reconcile it."""

    def __init__(self, idempotency_key, shipment_snapshot=None, cause=None):
        super().__init__("TMS write outcome is uncertain; manual reconciliation is required")
        self.idempotency_key = idempotency_key
        self.shipment_snapshot = shipment_snapshot
        self.cause = cause
        self.escalation_required = True


@dataclass(frozen=True)
class TMSWriteResult:
    state: OperationState
    response: JsonValue | None
    shipment_snapshot: JsonValue | None = None


class TMSClient:
    """Isolated TMS client with caller-provided credentials and persistent write fencing."""

    def __init__(self, base_url: str, api_key: str, *, journal=None, http_client=None):
        base_url = _normalize_base_url(base_url)
        if not isinstance(api_key, str) or not api_key.strip():
            raise ValueError("TMS API key is required")
        self.base_url = base_url
        self.api_key = api_key.strip()
        self.http_client = http_client or httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=_runtime_timeout(),
        )
        self.rate_limiter = rate_limiter_registry.get(self.api_key)
        if journal is not None:
            self.journal = journal
        else:
            path = os.getenv("TMS_IDEMPOTENCY_DB_PATH", "./tms_idempotency.sqlite3")
            self.journal = IdempotencyJournal(Path(path))

    def _request(self, method: str, path: str, **kwargs):
        last_error = None
        for attempt in range(MAX_ATTEMPTS):
            self.rate_limiter.acquire()
            try:
                response = self.http_client.request(
                    method, _endpoint_path(path, self.base_url), **kwargs
                )
                response.raise_for_status()
                return response.json()
            except httpx.TransportError as error:
                last_error = error
                if attempt + 1 < MAX_ATTEMPTS:
                    time.sleep(min(30.0, (2 ** attempt) * 0.1))
            except httpx.HTTPStatusError as error:
                last_error = error
                if error.response.status_code not in (429, 500, 502, 503, 504):
                    raise
                if attempt + 1 < MAX_ATTEMPTS:
                    time.sleep(min(30.0, (2 ** attempt) * 0.1))
        raise last_error

    def get_shipment(self, awb: str) -> dict:
        path = f"/v1/shipments/{quote(awb, safe='')}"
        return ShipmentResponse.model_validate(self._request("GET", path)).model_dump()

    def get_ndr_events(self, *, awb: str) -> dict:
        return NdrPageResponse.model_validate(
            self._request("GET", "/v1/ndr", params={"status": "open", "awb": awb})
        ).model_dump(exclude_unset=True)

    def validate_pincode(self, pincode: str) -> dict:
        return PincodeResponse.model_validate(
            self._request("GET", f"/v1/pincodes/{quote(pincode, safe='')}")
        ).model_dump()

    @staticmethod
    def _shipment_matches(action: str, payload: dict, shipment: dict) -> bool:
        if not isinstance(shipment, dict):
            return False
        serialized = str(shipment).casefold()
        if action == "schedule_reattempt":
            date = payload.get("date")
            return bool(date and date.casefold() in serialized)
        if action == "correct_address":
            return all(str(payload.get(key, "")).casefold() in serialized for key in ("line1", "city", "pincode"))
        if action == "convert_prepaid":
            return "prepaid" in serialized
        if action == "rto":
            return "rto" in serialized
        if action == "opt_out":
            return "opt" in serialized and "out" in serialized
        return False

    def _reconcile(self, action: str, awb: str, payload: dict) -> bool:
        try:
            shipment = self.get_shipment(awb)
        except Exception:
            return False
        return self._shipment_matches(action, payload, shipment)

    def _write(self, action: str, awb: str, path: str, payload: dict, idempotency_key: str) -> TMSWriteResult:
        request_fingerprint = {"method": "POST", "path": path, "body": payload}
        reservation = self.journal.reserve(idempotency_key, request_fingerprint)
        if not reservation.created:
            if reservation.state is OperationState.SUCCEEDED:
                return TMSWriteResult(OperationState.SUCCEEDED, None)
            if self._reconcile(action, awb, payload):
                self.journal.mark_succeeded(idempotency_key, reservation.fingerprint)
                return TMSWriteResult(OperationState.SUCCEEDED, None)
            raise WriteOutcomeUncertain(idempotency_key)

        try:
            last_error = None
            for attempt in range(MAX_ATTEMPTS):
                self.rate_limiter.acquire()
                try:
                    response = self.http_client.request(
                        "POST",
                        _endpoint_path(path, self.base_url),
                        json=payload,
                        headers={"Idempotency-Key": idempotency_key},
                    )
                    response.raise_for_status()
                    data = _json_adapter.validate_python(response.json()) if response.content else None
                    break
                except httpx.TransportError:
                    raise
                except httpx.HTTPStatusError as error:
                    last_error = error
                    if error.response.status_code not in (429, 500, 502, 503, 504):
                        raise
                    if attempt + 1 < MAX_ATTEMPTS:
                        time.sleep(min(30.0, (2 ** attempt) * 0.1))
            else:
                raise last_error
            self.journal.mark_succeeded(idempotency_key, reservation.fingerprint)
            return TMSWriteResult(OperationState.SUCCEEDED, data)
        except Exception as error:
            self.journal.mark_uncertain(idempotency_key, reservation.fingerprint)
            if self._reconcile(action, awb, payload):
                self.journal.mark_succeeded(idempotency_key, reservation.fingerprint)
                return TMSWriteResult(OperationState.SUCCEEDED, None)
            raise WriteOutcomeUncertain(idempotency_key, cause=error) from error

    def schedule_reattempt(self, awb: str, body: dict, *, idempotency_key: str):
        typed = ReattemptRequest.model_validate(body)
        payload = typed.model_dump(mode="json")
        return self._write("schedule_reattempt", awb, f"/v1/shipments/{quote(awb, safe='')}/reattempt", payload, idempotency_key)

    def correct_address(self, awb: str, body: dict, *, idempotency_key: str):
        typed = AddressRequest.model_validate(body)
        serviceability = self.validate_pincode(typed.pincode)
        if serviceability["pincode"] != typed.pincode or serviceability["valid"] is not True or serviceability["serviceable"] is not True:
            raise ValueError("TMS reports the pincode as invalid or not serviceable")
        payload = typed.model_dump(mode="json")
        return self._write("correct_address", awb, f"/v1/shipments/{quote(awb, safe='')}/address", payload, idempotency_key)

    def convert_to_prepaid(self, awb: str, *, idempotency_key: str):
        payload = PaymentModeRequest().model_dump(mode="json")
        return self._write("convert_prepaid", awb, f"/v1/shipments/{quote(awb, safe='')}/payment-mode", payload, idempotency_key)

    def mark_rto(self, awb: str, reason: str, *, idempotency_key: str):
        payload = RtoRequest(reason=reason).model_dump(mode="json")
        return self._write("rto", awb, f"/v1/shipments/{quote(awb, safe='')}/rto", payload, idempotency_key)

    def opt_out(self, awb: str, *, idempotency_key: str):
        payload = OptOutRequest().model_dump(mode="json")
        return self._write("opt_out", awb, f"/v1/shipments/{quote(awb, safe='')}/opt-out", payload, idempotency_key)


def get_idempotency_journal():
    global _journal
    if _journal is None:
        path = os.getenv("TMS_IDEMPOTENCY_DB_PATH", "./tms_idempotency.sqlite3")
        _journal = IdempotencyJournal(Path(path))
    return _journal


def _shipment_snapshot(awb):
    if awb is None:
        return None
    try:
        return get_shipment(awb)
    except Exception:
        return None


def _write(path, payload, idempotency_key, *, awb=None, journal=None):
    _ensure_tms_config()
    operation_journal = journal or get_idempotency_journal()
    request_fingerprint = {"method": "POST", "path": path, "body": payload}
    reservation = operation_journal.reserve(idempotency_key, request_fingerprint)

    if not reservation.created:
        if reservation.state is OperationState.SUCCEEDED:
            return TMSWriteResult(OperationState.SUCCEEDED, None)
        # An existing PENDING reservation may belong to a live worker. Do not change it.
        snapshot = _shipment_snapshot(awb)
        raise WriteOutcomeUncertain(idempotency_key, snapshot)

    try:
        result = _send_write(path, payload, idempotency_key)
        operation_journal.mark_succeeded(idempotency_key, reservation.fingerprint)
        return TMSWriteResult(OperationState.SUCCEEDED, result)
    except Exception as error:
        operation_journal.mark_uncertain(idempotency_key, reservation.fingerprint)
        snapshot = _shipment_snapshot(awb)
        raise WriteOutcomeUncertain(idempotency_key, snapshot, error) from error


def get_ndr_events(
    page: int = 1,
    per_page: int = 50,
    *,
    status: str = "open",
    awb: str | None = None,
) -> dict:
    query = NdrQuery(status=status, page=page, per_page=per_page, awb=awb)
    result = request(
        "GET",
        "/v1/ndr",
        params=query.model_dump(exclude_none=True),
    )
    return NdrPageResponse.model_validate(result).model_dump(exclude_unset=True)


def get_shipment(awb: str) -> dict:
    path = f"/v1/shipments/{quote(awb, safe='')}"
    return ShipmentResponse.model_validate(
        request("GET", path)
    ).model_dump()


def validate_pincode(pincode: str) -> dict:
    value = request(
        "GET",
        f"/v1/pincodes/{quote(pincode, safe='')}",
    )
    return PincodeResponse.model_validate(value).model_dump()


def schedule_reattempt(
    awb: str,
    body: ReattemptRequest | dict,
    *,
    idempotency_key: str,
) -> TMSWriteResult:
    typed = ReattemptRequest.model_validate(body)
    return _write(
        f"/v1/shipments/{quote(awb, safe='')}/reattempt",
        typed.model_dump(mode="json"),
        idempotency_key,
        awb=awb,
    )


def correct_address(
    awb: str,
    body: AddressRequest | dict,
    *,
    idempotency_key: str,
) -> TMSWriteResult:
    typed = AddressRequest.model_validate(body)
    serviceability = validate_pincode(typed.pincode)
    if serviceability["pincode"] != typed.pincode:
        raise ValueError("TMS pincode response does not match the requested pincode")
    if serviceability["valid"] is not True or serviceability["serviceable"] is not True:
        raise ValueError("TMS reports the pincode as not serviceable")
    return _write(
        f"/v1/shipments/{quote(awb, safe='')}/address",
        typed.model_dump(mode="json"),
        idempotency_key,
        awb=awb,
    )


def convert_to_prepaid(awb: str, *, idempotency_key: str) -> TMSWriteResult:
    typed = PaymentModeRequest()
    return _write(
        f"/v1/shipments/{quote(awb, safe='')}/payment-mode",
        typed.model_dump(mode="json"),
        idempotency_key,
        awb=awb,
    )


def mark_rto(awb: str, reason: str, *, idempotency_key: str) -> TMSWriteResult:
    typed = RtoRequest(reason=reason)
    return _write(
        f"/v1/shipments/{quote(awb, safe='')}/rto",
        typed.model_dump(mode="json"),
        idempotency_key,
        awb=awb,
    )


def opt_out(awb: str, *, idempotency_key: str) -> TMSWriteResult:
    typed = OptOutRequest()
    return _write(
        f"/v1/shipments/{quote(awb, safe='')}/opt-out",
        typed.model_dump(mode="json"),
        idempotency_key,
        awb=awb,
    )


def create_tenant(name: str, *, idempotency_key: str) -> TMSWriteResult:
    typed = TenantRequest(name=name)
    return _write(
        "/v1/sandbox/tenants",
        typed.model_dump(mode="json"),
        idempotency_key,
    )


def register_webhook(url: str, *, idempotency_key: str) -> TMSWriteResult:
    typed = WebhookRegistrationRequest(url=url)
    return _write(
        "/v1/webhooks",
        typed.model_dump(mode="json"),
        idempotency_key,
    )


def create_sandbox_ndr(
    reason_code: str,
    language: str,
    customer_name: str,
    *,
    idempotency_key: str,
) -> TMSWriteResult:
    typed = SandboxNdrRequest(
        reason_code=reason_code,
        language=language,
        customer_name=customer_name,
    )
    return _write(
        "/v1/sandbox/ndr",
        typed.model_dump(mode="json"),
        idempotency_key,
    )
if __name__ == "__main__":
    try:
        result = get_ndr_events()
        print("Connection successful")
        print("Total NDR events:", result["total"])
        print("Records received:", len(result["data"]))
    finally:
        http_client.close()
