import pytest

from backend.app.config.brands import BrandConfig, get_brand_config, load_brand_configs
from backend.app.workflow.intent import Intent, IntentResult
from backend.app.workflow.replies import draft_reply


def test_default_brand_preserves_single_brand_behavior():
    config = get_brand_config(None)
    assert config.display_name == "Delivery Support"
    assert config.support_contact is None
    assert config.tone == "neutral"
    assert config.max_reschedules == 3


def test_brand_config_overrides_and_lookup_are_normalized():
    configs = load_brand_configs({
        "Acme": {
            "display_name": "Acme Care",
            "support_contact": "help@acme.example",
            "tone": "formal",
            "policy_overrides": {"return_policy": "seller approval"},
            "max_reschedules": 2,
        }
    })
    assert get_brand_config("  ACME ", configs).display_name == "Acme Care"
    acme = get_brand_config("acme", configs)
    assert acme.support_contact == "help@acme.example"
    assert acme.tone == "formal"
    assert acme.policy_overrides == {"return_policy": "seller approval"}
    assert acme.max_reschedules == 2


@pytest.mark.parametrize(
    "raw",
    ["not-json", "[]", '{"Acme":{"tone":"unsafe","max_reschedules":99}}'],
)
def test_malformed_or_invalid_brand_config_falls_back_safely(raw):
    configs = load_brand_configs(raw)
    config = get_brand_config("Acme", configs)
    assert isinstance(config, BrandConfig)
    assert config.tone == "neutral"
    assert config.max_reschedules == 3


def test_brand_config_applies_in_live_reply_draft(monkeypatch):
    monkeypatch.setenv("BRAND_CONFIG_JSON", '{"Acme":{"display_name":"Acme Care","support_contact":"help@acme.example","tone":"formal","policy_overrides":{"policy":"Follow Acme policy."}}}')
    reply = draft_reply(IntentResult(Intent.UNKNOWN, "en", 1.0, False), "Acme")
    assert "Acme Care:" in reply.text
    assert "help@acme.example" in reply.text
    assert "Follow Acme policy." in reply.text
