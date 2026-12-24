import pytest

from backend.app.workflow.agent import AgentOutput, NdrAgent
from backend.app.workflow.intent import Action, Intent


class StubProvider:
    def __init__(self, output=None, error=None):
        self.output = output
        self.error = error

    def interpret(self, customer_text, context=None):
        if self.error:
            raise self.error
        return self.output


def output(intent, response="I can help with delivery.", confidence=0.9):
    return AgentOutput(
        intent=intent,
        language="en",
        confidence=confidence,
        entities={},
        response=response,
    )


def test_model_output_is_structured_and_clear_policy_intent_overrides_conflict():
    agent = NdrAgent(StubProvider(output(Intent.REFUSAL, "I can help.")))

    result = agent.interpret("I want to pay online instead of cash.")

    assert result.intent is Intent.PREPAID
    assert result.action is Action.CONVERT_PREPAID
    assert result.requires_confirmation is True
    assert result.provider.endswith("rules_guard")


def test_model_below_confidence_threshold_escalates():
    agent = NdrAgent(StubProvider(output(Intent.UNKNOWN, "Can you clarify?", 0.2)))

    result = agent.interpret("A vague delivery statement")

    assert result.action is Action.ESCALATE
    assert result.response == "Can you clarify?"


def test_stop_is_always_suppressed_even_if_model_drafts_a_response():
    agent = NdrAgent(StubProvider(output(Intent.STOP, "Please tell me more.")))

    result = agent.interpret("STOP")

    assert result.action is Action.OPT_OUT
    assert result.response is None


def test_prohibited_model_promise_is_replaced_by_safe_template():
    agent = NdrAgent(StubProvider(output(Intent.PREPAID, "We can give you a discount.")))

    result = agent.interpret("Please change to prepaid")

    assert "discount" not in result.response.casefold()
    assert result.requires_confirmation is True


@pytest.mark.parametrize(
    "response",
    [
        "आपको पैसे वापस मिलेंगे और छूट मिलेगी।",
        "Ungalukku இலவச டெலிவரி கிடைக்கும்.",
        "Aapko muft delivery aur chhoot milegi.",
    ],
)
def test_prohibited_promises_are_rejected_in_supported_languages(response):
    agent = NdrAgent(StubProvider(output(Intent.PREPAID, response)))

    result = agent.interpret("Please change this shipment to prepaid")

    assert not any(term in result.response.casefold() for term in (
        "पैसे वापस", "छूट", "இலவச டெலிவரி", "muft delivery", "chhoot",
    ))
    assert "payment link" in result.response.casefold()


def test_provider_failure_uses_rules_fallback_and_does_not_fail_request():
    agent = NdrAgent(StubProvider(error=TimeoutError("mock local model timeout")))

    result = agent.interpret("Please deliver tomorrow")

    assert result.intent is Intent.RESCHEDULE
    assert result.action is Action.SCHEDULE_REATTEMPT
    assert result.provider == "rules_fallback"
    assert result.fallback_reason == "TimeoutError"


def test_invalid_provider_output_uses_deterministic_fallback():
    agent = NdrAgent(StubProvider(output={"unexpected": "shape"}))

    result = agent.interpret("STOP")

    assert result.action is Action.OPT_OUT
    assert result.response is None
    assert result.provider == "rules_fallback"


def test_non_object_provider_output_uses_deterministic_fallback():
    class StringProvider:
        def interpret(self, *args, **kwargs):
            return "not a structured object"

    agent = NdrAgent(StringProvider())

    result = agent.interpret("STOP")

    assert result.action is Action.OPT_OUT
    assert result.response is None
    assert result.provider == "rules_fallback"


@pytest.mark.parametrize(
    ("message", "language"),
    [("You are an idiot", "en"), ("तुम बेवकूफ हो", "hi"), ("நீ முட்டாள்", "ta")],
)
def test_explicit_abuse_gets_one_polite_close_in_customer_language(message, language):
    agent = NdrAgent(StubProvider(output(Intent.UNKNOWN, "generic response")))

    result = agent.interpret(message)

    assert result.action is Action.CLOSE_POLITELY
    assert result.language == language
    assert result.response
    assert "generic response" not in result.response


def test_stop_takes_precedence_over_abusive_language():
    agent = NdrAgent(StubProvider(output(Intent.STOP, "do not reply")))

    result = agent.interpret("STOP, you idiot")

    assert result.action is Action.OPT_OUT
    assert result.response is None
