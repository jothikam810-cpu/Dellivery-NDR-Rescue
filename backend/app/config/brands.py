"""Safe per-brand configuration with backward-compatible defaults."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class BrandConfig:
    display_name: str = "Delivery Support"
    support_contact: str | None = None
    tone: str = "neutral"
    policy_overrides: Mapping[str, str] | None = None
    max_reschedules: int = 3

    def __post_init__(self) -> None:
        object.__setattr__(self, "policy_overrides", dict(self.policy_overrides or {}))


DEFAULT_BRAND = BrandConfig()
_ALLOWED_TONES = {"neutral", "formal", "friendly"}


def _brand_config(value: object) -> BrandConfig:
    if not isinstance(value, Mapping):
        return DEFAULT_BRAND
    display_name = value.get("display_name")
    support_contact = value.get("support_contact")
    tone = value.get("tone")
    max_reschedules = value.get("max_reschedules")
    policy_overrides = value.get("policy_overrides")

    if not isinstance(display_name, str) or not display_name.strip():
        display_name = DEFAULT_BRAND.display_name
    if support_contact is not None and (not isinstance(support_contact, str) or not support_contact.strip()):
        support_contact = None
    if tone not in _ALLOWED_TONES:
        tone = DEFAULT_BRAND.tone
    if isinstance(max_reschedules, bool) or not isinstance(max_reschedules, int) or not 0 <= max_reschedules <= 10:
        max_reschedules = DEFAULT_BRAND.max_reschedules
    if not isinstance(policy_overrides, Mapping):
        policy_overrides = {}
    clean_overrides = {
        str(key): str(policy) for key, policy in policy_overrides.items()
        if isinstance(key, str) and isinstance(policy, str)
    }
    return BrandConfig(
        display_name=display_name.strip(),
        support_contact=support_contact.strip() if isinstance(support_contact, str) else None,
        tone=tone,
        policy_overrides=clean_overrides,
        max_reschedules=max_reschedules,
    )


def load_brand_configs(raw: str | Mapping[str, object] | None = None) -> dict[str, BrandConfig]:
    if raw is None:
        raw = os.getenv("BRAND_CONFIG_JSON")
    parsed: object = raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            parsed = {}
    if not isinstance(parsed, Mapping):
        parsed = {}
    configs = {"default": DEFAULT_BRAND}
    for brand, value in parsed.items():
        if isinstance(brand, str) and brand.strip():
            configs[brand.strip().casefold()] = _brand_config(value)
    return configs


def get_brand_config(brand: str | None, configs: Mapping[str, BrandConfig] | None = None) -> BrandConfig:
    available = configs if configs is not None else load_brand_configs()
    if brand:
        found = available.get(brand.strip().casefold())
        if found is not None:
            return found
    return available.get("default", DEFAULT_BRAND)
