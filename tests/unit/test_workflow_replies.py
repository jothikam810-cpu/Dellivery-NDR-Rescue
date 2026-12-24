import pytest

from backend.app.workflow.intent import classify_intent
from backend.app.workflow.replies import draft_reply


@pytest.mark.parametrize(
    ("message", "language"),
    [
        ("Please deliver tomorrow", "en"),
        ("कल डिलीवरी करें", "hi"),
        ("Kal deliver karo", "hinglish"),
        ("நாளை அனுப்புங்கள்", "ta"),
    ],
)
def test_reply_drafts_use_supported_language_and_request_confirmation(message, language):
    draft = draft_reply(classify_intent(message))

    assert draft.text
    assert classify_intent(message).language == language
    assert draft.requires_confirmation is True
    assert draft.outbound_suppressed is False


def test_stop_produces_no_reply_draft():
    draft = draft_reply(classify_intent("STOP"))

    assert draft.text is None
    assert draft.outbound_suppressed is True


def test_prepaid_draft_makes_no_discount_or_refund_promise():
    draft = draft_reply(classify_intent("I want to pay online"))

    assert "payment link" in draft.text
    assert "discount" not in draft.text.casefold()
    assert "refund" not in draft.text.casefold()


def test_frustrated_customer_gets_human_assistance_draft():
    draft = draft_reply(classify_intent("This is terrible"))

    assert "operations team member" in draft.text
