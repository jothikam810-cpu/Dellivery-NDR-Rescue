"""Typed request/response contracts supported by the saved TMS documentation."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal, TypeAlias
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, RootModel, field_validator


type JsonValue = None | bool | int | float | str | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NdrQuery(StrictRequest):
    status: Literal["open", "closed"] = "open"
    page: int = Field(default=1, ge=1)
    per_page: int = Field(default=50, ge=1)
    awb: str | None = Field(default=None, min_length=1)


class ReattemptRequest(StrictRequest):
    date: date
    slot: Literal["morning", "afternoon", "evening"]
    note: str

    @field_validator("date")
    @classmethod
    def date_must_be_valid_in_ist_window(cls, value: date) -> date:
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        if not today <= value <= today + timedelta(days=3):
            raise ValueError("Re-attempt date must be today through three days ahead in IST")
        if value.weekday() == 6:
            raise ValueError("Re-attempts cannot be scheduled on Sunday")
        return value


class AddressRequest(StrictRequest):
    line1: str = Field(min_length=1)
    landmark: str = Field(min_length=1)
    city: str = Field(min_length=1)
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")

    @field_validator("line1")
    @classmethod
    def line1_must_include_house_or_flat_number(cls, value: str) -> str:
        import re

        indicators = (
            r"\b(?:flat|apt|apartment|house|home|h\s*[.#]?\s*no|door|plot)\b"
            r"|(?:^|\s)[#]?\d+[a-z]?(?:[/\-]\d+[a-z]?)?(?:\s|,|$)"
            r"|(?:^|\s)[A-Za-z][/-]\d+(?:[/\-][A-Za-z0-9]+)?(?:\s|,|$)"
            r"|(?:\b(?:no|number)\b\s*\.?\s*\d+)"
            r"|(?:मकान|घर|फ्लैट|नम्बर|नंबर)\s*(?:नं\.?|नं|#)?\s*\d+"
            r"|(?:வீடு|பிளாட்|எண்)\s*(?:எண்)?\s*\d+"
        )
        if not re.search(indicators, value, flags=re.I):
            raise ValueError("House/flat number is required in line1")
        return value


class PaymentModeRequest(StrictRequest):
    mode: Literal["prepaid"] = "prepaid"


class RtoRequest(StrictRequest):
    reason: str = Field(min_length=1)


class OptOutRequest(StrictRequest):
    """The documented opt-out operation accepts an empty JSON object."""


class TenantRequest(StrictRequest):
    name: str = Field(min_length=1)


class WebhookRegistrationRequest(StrictRequest):
    url: HttpUrl


class SandboxNdrRequest(StrictRequest):
    reason_code: str = Field(min_length=1)
    language: str = Field(min_length=1)
    customer_name: str = Field(min_length=1)


class NdrCustomer(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str | None = None
    phone: str | None = None
    preferred_language: str | None = None


class NdrAddress(BaseModel):
    model_config = ConfigDict(extra="allow")
    line1: str | None = None
    city: str | None = None
    pincode: str | None = None


class NdrItem(BaseModel):
    model_config = ConfigDict(extra="allow")
    sku: str | None = None
    name: str | None = None
    qty: int | None = None


class NdrEvent(BaseModel):
    """Observed event fields; extra fields remain allowed for forward compatibility."""

    model_config = ConfigDict(extra="allow")
    ndr_id: str
    awb: str
    brand: str | None = None
    reason_code: str | None = None
    courier_remark: str | None = None
    attempt_no: int | None = None
    attempted_at: str | None = None
    payment_mode: str | None = None
    cod_amount: int | None = None
    customer: NdrCustomer | None = None
    address: NdrAddress | None = None
    items: list[NdrItem] | None = None


class NdrPageResponse(BaseModel):
    """Page envelope and observed NDR fields from the read-only sandbox sample."""

    model_config = ConfigDict(extra="allow")
    data: list[NdrEvent]
    next_page: int | None
    page: int | None = None
    per_page: int | None = None
    total: int | None = None


class ShipmentResponse(BaseModel):
    """Verified shipment summary fields; other shipment data stays opaque."""

    model_config = ConfigDict(extra="allow")
    status: str
    timeline: list["ShipmentTimelineEntry"]


class ShipmentTimelineEntry(BaseModel):
    model_config = ConfigDict(extra="allow")
    at: str
    event: str
    detail: str


class PincodeResponse(BaseModel):
    """Verified fields returned by the read-only sandbox pincode query."""

    model_config = ConfigDict(extra="allow")
    pincode: str
    valid: bool
    serviceable: bool
